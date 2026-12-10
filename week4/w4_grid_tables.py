"""Tables and base-program cluster intervals for the numbering x mask grid.

    python w4_grid_tables.py --data-root results/grid_runs \
      --out docs/layout/Grid_Results.md

Denominators are inferred from the rows, so a 3-base smoke run uses 12 rows and
6 complete twin pairs per cell, while the formal run uses 360 and 180. The
script refuses incomplete pairs and missing cells. JSON includes per-cell
metrics plus base-program bootstrap intervals for near-far and analyzer contrasts.
"""
from __future__ import annotations

import argparse
import csv
import json
import random
from collections import defaultdict
from pathlib import Path

W4 = Path(__file__).resolve().parent
MODES = ["full", "window=64", "local_global=64:first:4",
         "analyzer_fwd=64", "analyzer_back=64",
         "analyzer_fwd_first4=64", "analyzer_back_first4=64"]
GROUPS = ["32", "450", "1646", "4051"]
BATCHES = ["b1", "b2"]
NAMINGS = ["n", "d"]
NUMBERINGS = ["original", "defslot", "permuted"]
B = 2000


def load(path: Path) -> list[dict]:
    return list(csv.DictReader(path.open(encoding="utf-8")))


def pair_counts(rows: list[dict]) -> tuple[int, int, int]:
    by = {}
    for r in rows:
        key = (r["base_program_id"], r["variant"])
        by.setdefault(key, {})[int(r["twin"])] = int(r["correct"])
    complete = [v for v in by.values() if len(v) == 2]
    both = sum(1 for v in complete if v.get(0) and v.get(1))
    return both, len(complete), len(by) - len(complete)


def pct(xs, q):
    ys = sorted(xs)
    return ys[min(len(ys) - 1, max(0, int(q * (len(ys) - 1))))]


def gap_label(rows: list[dict], g: str) -> str:
    vals = sorted({int(float(r["gold_gap"])) for r in rows if r["group"] == g})
    if not vals:
        return g
    if len(vals) == 1:
        return f"{g} ({vals[0]})"
    return f"{g} ({vals[0]}-{vals[-1]})"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-root", type=Path, default=W4 / "results" / "grid_runs")
    ap.add_argument("--out", type=Path, default=W4 / "docs" / "layout" / "Grid_Results.md")
    ap.add_argument("--bootstrap", type=int, default=B)
    a = ap.parse_args()

    lines = ["# Numbering x mask grid results", "",
             "Two independent batches. Denominators and measured gaps are read from the",
             "per-item CSVs, so the same script works for a 3-base smoke run and the formal 90-base run.",
             ""]
    summary = {}
    comparisons = []
    rng = random.Random(20261210)

    for batch in BATCHES:
        lines += [f"# Batch {batch}", ""]
        for naming in NAMINGS:
            for numbering in NUMBERINGS:
                key = f"{batch}/{naming}/{numbering}"
                path = a.data_root / batch / naming / numbering / "per_item.csv"
                if not path.exists():
                    raise SystemExit(f"missing {path}")
                rows = load(path)
                seen = {(r["group"], r["mode"]) for r in rows}
                expected = {(g, m) for g in GROUPS for m in MODES}
                if seen != expected:
                    raise SystemExit(f"{key}: missing/extra cells: {sorted(expected - seen)}")
                cells = {}
                for g in GROUPS:
                    for m in MODES:
                        rs = [r for r in rows if r["group"] == g and r["mode"] == m]
                        if not rs:
                            raise SystemExit(f"{key} {g} {m}: empty")
                        both, complete, bad = pair_counts(rs)
                        if bad or len(rs) != 2 * complete:
                            raise SystemExit(f"{key} {g} {m}: incomplete pairs {bad}, "
                                             f"rows {len(rs)}, complete {complete}")
                        correct = sum(int(r["correct"]) for r in rs)
                        cells[f"{g}|{m}"] = {
                            "n": len(rs), "correct": correct,
                            "accuracy": correct / len(rs),
                            "pairs": complete, "both": both,
                            "pair_accuracy": both / complete if complete else None,
                            "gold_gap": sorted({int(float(r["gold_gap"])) for r in rs}),
                        }
                n_cell = sorted({v["n"] for v in cells.values()})
                n_pairs = sorted({v["pairs"] for v in cells.values()})
                if len(n_cell) != 1 or len(n_pairs) != 1:
                    raise SystemExit(f"{key}: inconsistent cell sizes {n_cell} / pairs {n_pairs}")
                n_cell, n_pairs = n_cell[0], n_pairs[0]
                gaps = {g: gap_label(rows, g) for g in GROUPS}
                lines += [f"## {key}: main (correct / {n_cell})", "",
                          "| method | " + " | ".join(gaps[g] for g in GROUPS) + " |",
                          "|---|" + "---:|" * len(GROUPS)]
                for m in MODES:
                    vals = [f"{cells[f'{g}|{m}']['correct']}/{n_cell}" for g in GROUPS]
                    lines.append(f"| {m} | {' | '.join(vals)} |")
                lines += ["", f"## {key}: twin pairs both correct (pairs / {n_pairs})", "",
                          "| method | " + " | ".join(gaps[g] for g in GROUPS) + " |",
                          "|---|" + "---:|" * len(GROUPS)]
                for m in MODES:
                    vals = [f"{cells[f'{g}|{m}']['both']}/{n_pairs}" for g in GROUPS]
                    lines.append(f"| {m} | {' | '.join(vals)} |")
                by_base = defaultdict(list)
                for r in rows:
                    by_base[r["base_program_id"]].append(r)
                bases = sorted(by_base)
                def agg(sample, g, m, kind):
                    c = n = both = pairs = 0
                    for b in sample:
                        rs = [r for r in by_base[b] if r["group"] == g and r["mode"] == m]
                        if kind == "single":
                            c += sum(int(r["correct"]) for r in rs); n += len(rs)
                        else:
                            bb, pp, bad = pair_counts(rs)
                            if bad:
                                raise AssertionError(f"incomplete in bootstrap {b} {g} {m}")
                            both += bb; pairs += pp
                    return (c / n) if n else None, (both / pairs) if pairs else None
                def diff_groups(sample, ga, gb, m, kind):
                    x = agg(sample, ga, m, kind)[0 if kind == "single" else 1]
                    y = agg(sample, gb, m, kind)[0 if kind == "single" else 1]
                    return None if x is None or y is None else x - y
                def diff_modes(sample, m1, m2, g, kind):
                    x = agg(sample, g, m1, kind)[0 if kind == "single" else 1]
                    y = agg(sample, g, m2, kind)[0 if kind == "single" else 1]
                    return None if x is None or y is None else x - y
                def add_comp(fn, mode, contrast, kind):
                    est = fn(bases)
                    vals = [fn([rng.choice(bases) for _ in bases]) for _ in range(a.bootstrap)]
                    vals = [x for x in vals if x is not None]
                    comparisons.append({"dataset": key, "mode": mode, "contrast": contrast,
                                        "metric": kind, "estimate": est,
                                        "lo": pct(vals, 0.025) if vals else None,
                                        "hi": pct(vals, 0.975) if vals else None})
                comp_start = len(comparisons)
                for m in MODES:
                    for kind in ("single", "twin"):
                        add_comp(lambda s, mm=m, kk=kind: diff_groups(s, "32", "4051", mm, kk),
                                 m, "near-far", kind)
                for m in ("analyzer_fwd=64", "analyzer_back=64",
                          "analyzer_fwd_first4=64", "analyzer_back_first4=64"):
                    for kind in ("single", "twin"):
                        add_comp(lambda s, mm=m, kk=kind: diff_modes(s, mm, "window=64", "4051", kk),
                                 m, "analyzer-window@4051", kind)
                summary[key] = {"rows": len(rows), "bases": len(bases),
                                "cell_n": n_cell, "pairs": n_pairs,
                                "gaps": gaps, "cells": cells}
                lines += ["", "### Base-program cluster intervals (95% CI)", "",
                          "| mode | contrast | metric | estimate | 95% CI |",
                          "|---|---|---|---:|---:|"]
                for c in comparisons[comp_start:]:
                    lo = "-" if c["lo"] is None else f"{c['lo']:+.3f}"
                    hi = "-" if c["hi"] is None else f"{c['hi']:+.3f}"
                    lines.append(f"| {c['mode']} | {c['contrast']} | {c['metric']} | "
                                 f"{c['estimate']:+.3f} | [{lo}, {hi}] |")
                lines.append("")
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.with_suffix(".json").write_text(
        json.dumps({"cells": summary, "comparisons": comparisons}, indent=2) + "\n",
        encoding="utf-8", newline="\n")
    a.out.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print("wrote", a.out, "and", a.out.with_suffix(".json"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
