"""Tables and cluster bootstrap for the four-layout frozen forwards.

    python w4_layout_tables.py --data-root results --out docs/layout/Layout_Test_Results.md

All intervals resample whole base programs (90 clusters), keeping queries, twins
and the four positions of a base together.
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

W4 = Path(__file__).resolve().parent

MODES = ["full", "window=64", "local_global=64:first:4", "analyzer_union=64"]
GROUPS = ["32", "450", "1646", "4051"]
LABELS = {"32": "window", "450": "450", "1646": "1646", "4051": "4051"}
B = 5000


def load(path: Path) -> list[dict]:
    return list(csv.DictReader(path.open(encoding="utf-8")))


def acc(rows: list[dict]) -> tuple[int, int]:
    return sum(int(r["correct"]) for r in rows), len(rows)


def pair_counts(rows: list[dict]) -> tuple[int, int, int]:
    """Return (both correct, complete pairs, incomplete pairs).

    An incomplete pair is never counted as both-correct; callers must also
    distinguish it from a complete pair that happened to be wrong.
    """
    by = defaultdict(dict)
    for r in rows:
        by[(r["base_program_id"], r["variant"])][int(r["twin"])] = int(r["correct"])
    complete = [d for d in by.values() if len(d) == 2]
    both = sum(1 for d in complete if d[0] and d[1])
    return both, len(complete), len(by) - len(complete)


def twin_both(rows: list[dict]) -> tuple[int, int]:
    both, complete, _ = pair_counts(rows)
    return both, complete


def mean_gap(rows: list[dict]) -> float:
    vals = [float(r["gold_gap"]) for r in rows if r["gold_gap"] not in ("", "nan")]
    return sum(vals) / len(vals) if vals else float("nan")


def pct(xs: list[float], q: float) -> float:
    ys = sorted(xs)
    return ys[min(len(ys) - 1, max(0, int(q * (len(ys) - 1))))]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-root", type=Path, default=W4 / "results")
    ap.add_argument("--out", type=Path, default=W4 / "docs" / "layout" / "Layout_Test_Results.md")
    a = ap.parse_args()

    data = {}
    incomplete = {}
    for naming in ("n", "d"):
        data[naming] = load(a.data_root / f"layout_{naming}" / "per_item.csv")
        for g in GROUPS:
            for mode in MODES:
                rs = [r for r in data[naming] if r["group"] == g and r["mode"] == mode]
                if not rs:
                    raise SystemExit(f"missing rows: {naming} {g} {mode}")
                _, complete, bad = pair_counts(rs)
                if bad:
                    incomplete[(naming, g, mode)] = bad
    if incomplete:
        for key, n in sorted(incomplete.items()):
            print(f"INCOMPLETE PAIRS: {key}: {n}", file=sys.stderr)
        raise SystemExit("refusing to build tables with incomplete twin pairs")
    rng = random.Random(20261209)

    # cluster values: base -> (naming, group, mode) -> [(correct, total)] etc.
    by_base = defaultdict(lambda: defaultdict(list))
    twin_by_base = defaultdict(lambda: defaultdict(list))
    for naming, rows in data.items():
        for r in rows:
            key = (naming, r["group"], r["mode"])
            by_base[r["base_program_id"]][key].append((int(r["correct"]), 1))
            twin_by_base[r["base_program_id"]][key].append(r)
    bases = sorted(by_base)

    def cluster_acc(sample_bases, naming, group, mode):
        c = n = 0
        for b in sample_bases:
            for cc, nn in by_base[b][(naming, group, mode)]:
                c += cc; n += nn
        return c / n if n else 0.0

    def cluster_twin(sample_bases, naming, group, mode):
        both = total = 0
        for b in sample_bases:
            # one row set per base is enough; twin_both re-groups
            rs = twin_by_base[b][(naming, group, mode)]
            bb, tt = twin_both(rs)
            both += bb; total += tt
        return both / total if total else 0.0

    # bootstrap samples of bases
    boot = []
    for _ in range(B):
        boot.append([rng.choice(bases) for _ in bases])

    def ci(fn):
        vals = [fn(s) for s in boot]
        return pct(vals, 0.025), pct(vals, 0.975)

    lines = ["# Four-layout frozen model results", "",
             "Model: Qwen2.5-Coder-3B-Instruct, frozen, bf16, sdpa, 36 layers.",
             "Prompt: completion, 4,300 actual tokens; definition actual gaps:",
             "window group target=32, measured=59; 450=449, 1646=1649, 4051=4049.",
             "Inputs: frozen four-layout test set, audit passed; forwards: 2 naming sets x 1,440 rows x 4 modes = 11,520.", ""]
    tables = {}
    for naming in ("n", "d"):
        lines += [f"## {naming} naming: main table (correct / 360)", "",
                  "| method | window (target 32, measured 59) | 450 (449) | 1646 (1649) | 4051 (4049) |",
                  "|---|---:|---:|---:|---:|"]
        table = {}
        for mode in MODES:
            vals = []
            for g in GROUPS:
                rs = [r for r in data[naming] if r["group"] == g and r["mode"] == mode]
                c, n = acc(rs)
                vals.append(f"{c}/{n} ({100*c/n:.1f}%)")
                table[(g, mode)] = (c, n)
            lines.append(f"| {mode} | {' | '.join(vals)} |")
        lines += ["", f"## {naming} naming: twin pairs with both answers correct (pairs / 180)", "",
                  "| method | window (target 32, measured 59) | 450 (449) | 1646 (1649) | 4051 (4049) |",
                  "|---|---:|---:|---:|---:|"]
        for mode in MODES:
            vals = []
            for g in GROUPS:
                rs = [r for r in data[naming] if r["group"] == g and r["mode"] == mode]
                c, n = twin_both(rs)
                vals.append(f"{c}/{n}")
                table[("twin", g, mode)] = (c, n)
            lines.append(f"| {mode} | {' | '.join(vals)} |")
        lines.append("")
        tables[naming] = table

    # key paired comparisons at item level, clustered by base
    comparisons = []
    def add_comp(label, fn):
        est = fn(bases)
        lo, hi = ci(fn)
        comparisons.append((label, est, lo, hi))

    for naming in ("n", "d"):
        # near - far for full and window
        add_comp(f"{naming}: full near-far",
                 lambda s, nm=naming: cluster_acc(s, nm, "32", "full") - cluster_acc(s, nm, "4051", "full"))
        add_comp(f"{naming}: window near-far",
                 lambda s, nm=naming: cluster_acc(s, nm, "32", "window=64") - cluster_acc(s, nm, "4051", "window=64"))
        add_comp(f"{naming}: analyzer_union-window at 4051",
                 lambda s, nm=naming: cluster_acc(s, nm, "4051", "analyzer_union=64") - cluster_acc(s, nm, "4051", "window=64"))
        add_comp(f"{naming}: (window-full) near-far",
                 lambda s, nm=naming: (cluster_acc(s, nm, "32", "window=64") - cluster_acc(s, nm, "4051", "window=64"))
                 - (cluster_acc(s, nm, "32", "full") - cluster_acc(s, nm, "4051", "full")))
    for mode in MODES:
        for g in GROUPS:
            add_comp(f"d-n at {g}, {mode}",
                     lambda s, m=mode, gg=g: cluster_acc(s, "d", gg, m) - cluster_acc(s, "n", gg, m))

    lines += ["## Key paired comparisons (base-program cluster bootstrap, 95% CI)", "",
              "| comparison | estimate | 95% CI |", "|---|---:|---:|"]
    for label, est, lo, hi in comparisons:
        lines.append(f"| {label} | {est:+.3f} | [{lo:+.3f}, {hi:+.3f}] |")
    lines += ["", "## Reading", "",
              "- window loses the far definition for both naming sets; the drop is the main effect.",
              "- full does not show a stable near-to-far pattern for n; d full is much higher at the near position.",
              "- analyzer_union recovers some far cases for n, much less for d.",
              "- twin-pair both-correct counts are the stricter test; a model that guesses one digit cannot pass.",
              "- All intervals resample the 90 base programs, not individual rows."]

    out = {"comparisons": [{"label": l, "estimate": e, "lo": lo, "hi": hi}
                          for l, e, lo, hi in comparisons]}
    a.out.with_suffix(".json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                                          encoding="utf-8", newline="\n")
    a.out.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(lines))
    print("wrote", a.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
