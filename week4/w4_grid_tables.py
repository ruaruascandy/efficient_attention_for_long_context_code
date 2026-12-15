"""Tables and base-program cluster intervals for the numbering x mask grid.

    python w4_grid_tables.py --data-root results/grid_runs \
      --out docs/layout/Grid_Results.md

All 12 data sets are pre-aggregated by (base, group, mode) before bootstrap.
The bootstrap resamples whole base programs and reuses one index array per
base list. Denominators and measured gaps are inferred from the rows, so a
3-base smoke run and the formal 90-base run use the same code.
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict

import numpy as np
from pathlib import Path

W4 = Path(__file__).resolve().parent
MODES = ["full", "window=64", "local_global=64:first:4",
         "analyzer_fwd=64", "analyzer_back=64",
         "analyzer_fwd_first4=64", "analyzer_back_first4=64"]
GROUPS = ["32", "450", "1646", "4051"]
DEFAULT_BATCHES = ["b1", "b2"]
DEFAULT_NAMINGS = ["n", "d"]
DEFAULT_NUMBERINGS = ["original", "defslot", "permuted"]
NUMBERING_MODES = ["full", "window=64", "analyzer_fwd=64", "analyzer_back=64",
                    "analyzer_fwd_first4=64", "analyzer_back_first4=64"]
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


def fmt(est, lo, hi):
    if est is None:
        return "-"
    c = "-" if lo is None else f"{lo:+.3f}"
    d = "-" if hi is None else f"{hi:+.3f}"
    return f"{est:+.3f} [{c}, {d}]"


def gap_label(rows: list[dict], g: str) -> str:
    vals = sorted({int(float(r["gold_gap"])) for r in rows if r["group"] == g})
    if not vals:
        return g
    if len(vals) == 1:
        return f"{g} ({vals[0]})"
    return f"{g} ({vals[0]}-{vals[-1]})"


def aggregate(rows: list[dict]):
    """Return base -> group -> mode -> (correct, n, both, pairs)."""
    buckets = defaultdict(list)
    for r in rows:
        buckets[(r["base_program_id"], r["group"], r["mode"])].append(r)
    stats = defaultdict(lambda: defaultdict(dict))
    for (b, g, m), rs in buckets.items():
        both, pairs, bad = pair_counts(rs)
        correct = sum(int(r["correct"]) for r in rs)
        if bad or len(rs) != 2 * pairs:
            raise SystemExit(f"{b} {g} {m}: incomplete twins ({bad}); "
                             f"rows={len(rs)}, complete={pairs}")
        stats[b][g][m] = (correct, len(rs), both, pairs)
    return stats


def metric(stats, sample, g, m, kind):
    c = n = both = pairs = 0
    for b in sample:
        cc, nn, bb, pp = stats[b][g][m]
        c += cc; n += nn; both += bb; pairs += pp
    if kind == "single":
        return c / n if n else None
    return both / pairs if pairs else None


def add_cmp(out, scope, batch, naming, numbering, group, mode, contrast,
            metric_name, vals, estimate):
    vals = np.asarray(vals, dtype=float)
    vals = vals[np.isfinite(vals)]
    out.append({"scope": scope, "batch": batch, "naming": naming,
                "numbering": numbering, "group": group, "mode": mode,
                "contrast": contrast, "metric": metric_name,
                "estimate": estimate, "lo": pct(vals, 0.025) if len(vals) else None,
                "hi": pct(vals, 0.975) if len(vals) else None, "bootstrap": len(vals)})


def find_cmp(comps, scope, naming, numbering, group, mode, contrast, metric_name,
             batch=None):
    for c in reversed(comps):
        if (c["scope"] == scope and c["naming"] == naming
                and (batch is None or c["batch"] == batch)
                and c["numbering"] == numbering and c["group"] == group
                and c["mode"] == mode and c["contrast"] == contrast
                and c["metric"] == metric_name):
            return c
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-root", type=Path, default=W4 / "results" / "grid_runs")
    ap.add_argument("--out", type=Path, default=W4 / "docs" / "layout" / "Grid_Results.md")
    ap.add_argument("--batches", nargs="+", default=DEFAULT_BATCHES)
    ap.add_argument("--namings", nargs="+", default=DEFAULT_NAMINGS)
    ap.add_argument("--numberings", nargs="+", default=DEFAULT_NUMBERINGS)
    ap.add_argument("--bootstrap", type=int, default=B)
    a = ap.parse_args()
    batches = list(dict.fromkeys(a.batches))
    namings = list(dict.fromkeys(a.namings))
    numberings = list(dict.fromkeys(a.numberings))

    datasets = {}
    for batch in batches:
        for naming in namings:
            for numbering in numberings:
                sid = f"{batch}/{naming}/{numbering}"
                path = a.data_root / batch / naming / numbering / "per_item.csv"
                if not path.exists():
                    raise SystemExit(f"missing {path}")
                rows = load(path)
                if not rows:
                    raise SystemExit(f"empty {path}")
                seen = {(r["group"], r["mode"]) for r in rows}
                expected = {(g, m) for g in GROUPS for m in MODES}
                if seen != expected:
                    raise SystemExit(f"{sid}: missing cells: {sorted(expected - seen)}; "
                                     f"extra cells: {sorted(seen - expected)}")
                bases = sorted({r["base_program_id"] for r in rows})
                stats = aggregate(rows)
                missing = [(b, g, m) for b in bases for g in GROUPS for m in MODES
                           if m not in stats.get(b, {}).get(g, {})]
                if missing:
                    raise SystemExit(f"{sid}: missing base/group/mode cells: {missing[:4]}")
                shapes = {(stats[b][g][m][1], stats[b][g][m][3])
                          for b in bases for g in GROUPS for m in MODES}
                if len(shapes) != 1:
                    raise SystemExit(f"{sid}: non-uniform cell/pair counts {sorted(shapes)}")
                per_base_n, per_base_pairs = next(iter(shapes))
                n_cell = per_base_n * len(bases)
                pairs = per_base_pairs * len(bases)
                if len(rows) != n_cell * len(GROUPS) * len(MODES):
                    raise SystemExit(f"{sid}: {len(rows)} rows != "
                                     f"{n_cell} x {len(GROUPS)} x {len(MODES)}")
                datasets[sid] = {"stats": stats, "rows": rows, "bases": bases,
                                 "cell_n": n_cell, "pairs": pairs}

    # One bootstrap index array per distinct base list; scalar series are cached.
    np_rng = np.random.default_rng(20261210)
    idx_cache = {}
    def boot_idx(bases):
        key = tuple(bases)
        if key not in idx_cache:
            idx_cache[key] = np_rng.integers(0, len(bases), size=(a.bootstrap, len(bases)))
        return idx_cache[key]

    series_cache = {}
    def series(stats, bases, group, mode, kind):
        key = (id(stats), tuple(bases), group, mode, kind)
        if key in series_cache:
            return series_cache[key]
        vals = []
        for b in bases:
            c, n, both, pairs = stats[b][group][mode]
            if kind == "single":
                vals.append(c / n if n else np.nan)
            else:
                vals.append(both / pairs if pairs else np.nan)
        arr = np.asarray(vals, dtype=float)
        out = arr[boot_idx(bases)].mean(axis=1)
        series_cache[key] = out
        return out

    lines = ["# Numbering x mask grid results", "",
             "Two independent batches. Denominators and measured gaps are read from the",
             "per-item CSVs; the table works for a 3-base smoke run and the formal 90-base run.",
             "Intervals resample whole base programs; merged intervals use b1+b2 as 180 bases.", ""]
    comparisons = []
    summary = {}

    # Per-dataset tables and near-far / analyzer-window intervals.
    for batch in batches:
        lines += [f"# Batch {batch}", ""]
        for naming in namings:
            for numbering in numberings:
                sid = f"{batch}/{naming}/{numbering}"
                rows = datasets[sid]["rows"]
                stats = datasets[sid]["stats"]
                bases = datasets[sid]["bases"]
                # Denominators were validated when the dataset was loaded.
                n_cell = datasets[sid]["cell_n"]
                complete = datasets[sid]["pairs"]
                gaps = {g: gap_label(rows, g) for g in GROUPS}
                lines += [f"## {sid}: main (correct / {n_cell})", "",
                          "| method | " + " | ".join(gaps[g] for g in GROUPS) + " |",
                          "|---|" + "---:|" * len(GROUPS)]
                for m in MODES:
                    vals = []
                    for g in GROUPS:
                        c = sum(stats[b][g][m][0] for b in bases)
                        vals.append(f"{c}/{n_cell}")
                    lines.append(f"| {m} | {' | '.join(vals)} |")
                lines += ["", f"## {sid}: twin pairs both correct (pairs / {complete})", "",
                          "| method | " + " | ".join(gaps[g] for g in GROUPS) + " |",
                          "|---|" + "---:|" * len(GROUPS)]
                for m in MODES:
                    vals = [f"{sum(stats[b][g][m][2] for b in bases)}/{complete}" for g in GROUPS]
                    lines.append(f"| {m} | {' | '.join(vals)} |")
                for m in MODES:
                    for kind in ("single", "twin"):
                        est = (metric(stats, bases, "32", m, kind)
                               - metric(stats, bases, "4051", m, kind))
                        vals = (series(stats, bases, "32", m, kind)
                                - series(stats, bases, "4051", m, kind))
                        add_cmp(comparisons, "dataset", batch, naming, numbering,
                                "near-far", m, "near-far", kind, vals, est)
                for m in ("analyzer_fwd=64", "analyzer_back=64",
                          "analyzer_fwd_first4=64", "analyzer_back_first4=64"):
                    for kind in ("single", "twin"):
                        est = (metric(stats, bases, "4051", m, kind)
                               - metric(stats, bases, "4051", "window=64", kind))
                        vals = (series(stats, bases, "4051", m, kind)
                                - series(stats, bases, "4051", "window=64", kind))
                        add_cmp(comparisons, "dataset", batch, naming, numbering,
                                "4051", m, "analyzer-window@4051", kind, vals, est)
                summary[sid] = {"batch": batch, "naming": naming, "numbering": numbering,
                                "rows": len(rows), "bases": len(bases),
                                "cell_n": n_cell, "pairs": complete,
                                "gaps": gaps,
                                "cells": {f"{g}|{m}": {
                                    "n": n_cell,
                                    "correct": sum(stats[b][g][m][0] for b in bases),
                                    "both": sum(stats[b][g][m][2] for b in bases),
                                    "pairs": complete,
                                    "accuracy": sum(stats[b][g][m][0] for b in bases) / n_cell,
                                    "pair_accuracy": sum(stats[b][g][m][2] for b in bases) / complete,
                                    "gold_gap": sorted({int(float(r["gold_gap"])) for r in rows
                                                        if r["group"] == g}),
                                } for g in GROUPS for m in MODES}}
                lines += ["", "### Base-program cluster intervals (95% CI)", "",
                          "| mode | contrast | metric | estimate [95% CI] |",
                          "|---|---|---|---:|"]
                for c in comparisons[-((len(MODES) * 2) + (4 * 2)):]:
                    lines.append(f"| {c['mode']} | {c['contrast']} | {c['metric']} | "
                                 f"{fmt(c['estimate'], c['lo'], c['hi'])} |")
                lines.append("")

    # Merged b1+b2 statistics (key = batch:base).
    merged_available = all(b in batches for b in DEFAULT_BATCHES)
    merged = {}
    if merged_available:
        for naming in namings:
            for numbering in numberings:
                stats = {}
                bases = []
                for batch in batches:
                    sid = f"{batch}/{naming}/{numbering}"
                    for b, groups in datasets[sid]["stats"].items():
                        key = f"{batch}:{b}"
                        stats[key] = groups
                        bases.append(key)
                merged[(naming, numbering)] = {"stats": stats, "bases": bases}
                n_cell = sum(len(datasets[f"{batch}/{naming}/{numbering}"]["rows"])
                             for batch in batches) // (len(GROUPS) * len(MODES))
                complete = n_cell // 2
                rows = [r for batch in batches
                        for r in datasets[f"{batch}/{naming}/{numbering}"]["rows"]]
                gaps = {g: gap_label(rows, g) for g in GROUPS}
                lines += [f"## merged/{naming}/{numbering}: main (correct / {n_cell})", "",
                          "| method | " + " | ".join(gaps[g] for g in GROUPS) + " |",
                          "|---|" + "---:|" * len(GROUPS)]
                for m in MODES:
                    vals = [f"{sum(stats[b][g][m][0] for b in bases)}/{n_cell}" for g in GROUPS]
                    lines.append(f"| {m} | {' | '.join(vals)} |")
                lines += ["", f"## merged/{naming}/{numbering}: twin pairs both correct (pairs / {complete})", "",
                          "| method | " + " | ".join(gaps[g] for g in GROUPS) + " |",
                          "|---|" + "---:|" * len(GROUPS)]
                for m in MODES:
                    vals = [f"{sum(stats[b][g][m][2] for b in bases)}/{complete}" for g in GROUPS]
                    lines.append(f"| {m} | {' | '.join(vals)} |")
                merged_comp_start = len(comparisons)
                summary[f"merged/{naming}/{numbering}"] = {
                    "batch": "merged", "naming": naming, "numbering": numbering,
                    "rows": len(rows), "bases": len(bases), "cell_n": n_cell,
                    "pairs": complete, "gaps": gaps,
                    "cells": {f"{g}|{m}": {
                        "n": n_cell,
                        "correct": sum(stats[b][g][m][0] for b in bases),
                        "both": sum(stats[b][g][m][2] for b in bases),
                        "pairs": complete,
                        "accuracy": sum(stats[b][g][m][0] for b in bases) / n_cell,
                        "pair_accuracy": sum(stats[b][g][m][2] for b in bases) / complete,
                        "gold_gap": sorted({int(float(r["gold_gap"])) for r in rows
                                            if r["group"] == g}),
                    } for g in GROUPS for m in MODES}}
                for m in MODES:
                    for kind in ("single", "twin"):
                        est = (metric(stats, bases, "32", m, kind)
                               - metric(stats, bases, "4051", m, kind))
                        vals = (series(stats, bases, "32", m, kind)
                                - series(stats, bases, "4051", m, kind))
                        add_cmp(comparisons, "merged", "merged", naming, numbering,
                                "near-far", m, "near-far", kind, vals, est)
                for m in ("analyzer_fwd=64", "analyzer_back=64",
                          "analyzer_fwd_first4=64", "analyzer_back_first4=64"):
                    for kind in ("single", "twin"):
                        est = (metric(stats, bases, "4051", m, kind)
                               - metric(stats, bases, "4051", "window=64", kind))
                        vals = (series(stats, bases, "4051", m, kind)
                                - series(stats, bases, "4051", "window=64", kind))
                        add_cmp(comparisons, "merged", "merged", naming, numbering,
                                "4051", m, "analyzer-window@4051", kind, vals, est)
                lines += ["", "### Base-program cluster intervals (95% CI)", "",
                          "| mode | contrast | metric | estimate [95% CI] |",
                          "|---|---|---|---:|"]
                for c in comparisons[merged_comp_start:]:
                    lines.append(f"| {c['mode']} | {c['contrast']} | {c['metric']} | "
                                 f"{fmt(c['estimate'], c['lo'], c['hi'])} |")
                lines.append("")

    # Cross-numbering effects: defslot/original and permuted/original.
    lines += ["# Numbering effects (paired by base)", "",
              "| scope | naming | mode | group | defslot-original single | permuted-original single | defslot-original twin | permuted-original twin |",
              "|---|---|---|---:|---:|---:|---:|---:|"]
    scopes = [(batch, batch, None) for batch in batches]
    if merged_available:
        scopes.append(("merged", "merged", None))
    if "original" not in numberings or not any(
            x in numberings for x in ("defslot", "permuted")):
        scopes = []
    for scope_label, batch_label, _ in scopes:
        for naming in namings:
            for mode in NUMBERING_MODES:
                for g in GROUPS:
                    for numbering in [x for x in ("defslot", "permuted")
                                      if x in numberings]:
                        if scope_label == "merged":
                            base_stats = merged[(naming, "original")]["stats"]
                            other = merged[(naming, numbering)]["stats"]
                            base_list = merged[(naming, "original")]["bases"]
                        else:
                            base_stats = datasets[f"{scope_label}/{naming}/original"]["stats"]
                            other = datasets[f"{scope_label}/{naming}/{numbering}"]["stats"]
                            base_list = datasets[f"{scope_label}/{naming}/original"]["bases"]
                        if set(other) != set(base_stats) or set(base_list) != set(other):
                            raise SystemExit(f"{scope_label}/{naming}: base sets differ "
                                             f"between {numbering} and original")
                        for kind in ("single", "twin"):
                            est = (metric(other, base_list, g, mode, kind)
                                   - metric(base_stats, base_list, g, mode, kind))
                            vals = (series(other, base_list, g, mode, kind)
                                    - series(base_stats, base_list, g, mode, kind))
                            add_cmp(comparisons, "numbering", scope_label, naming, numbering,
                                    g, mode, f"{numbering}-original", kind, vals, est)
                    def ci_for(numbering, kind):
                        c = find_cmp(comparisons, "numbering", naming, numbering,
                                     g, mode, f"{numbering}-original", kind,
                                     batch=scope_label)
                        return fmt(c["estimate"], c["lo"], c["hi"]) if c else "-"
                    lines.append(f"| {scope_label} | {naming} | {mode} | {g} | "
                                 f"{ci_for('defslot', 'single')} | {ci_for('permuted', 'single')} | "
                                 f"{ci_for('defslot', 'twin')} | {ci_for('permuted', 'twin')} |")

    # Mask decomposition: 2x2 back x first4, plus first4 vs local_global.
    lines += ["", "# Mask decomposition (paired by base)", "",
              "| scope | naming | numbering | group | back-fwd single | fwd4-fwd single | fwd4-first4 single | back4-fwd4 single | back-fwd twin | fwd4-fwd twin | fwd4-first4 twin | back4-fwd4 twin |",
              "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for scope_label in ([f"{b}" for b in batches] + (["merged"] if merged_available else [])):
        for naming in namings:
            for numbering in numberings:
                for g in GROUPS:
                    if scope_label == "merged":
                        stats = merged[(naming, numbering)]["stats"]
                        bases = merged[(naming, numbering)]["bases"]
                    else:
                        stats = datasets[f"{scope_label}/{naming}/{numbering}"]["stats"]
                        bases = datasets[f"{scope_label}/{naming}/{numbering}"]["bases"]
                    for contrast, m1, m2 in (
                        ("analyzer_back-analyzer_fwd", "analyzer_back=64", "analyzer_fwd=64"),
                        ("analyzer_fwd_first4-analyzer_fwd", "analyzer_fwd_first4=64", "analyzer_fwd=64"),
                        ("analyzer_fwd_first4-local_global", "analyzer_fwd_first4=64", "local_global=64:first:4"),
                        ("analyzer_back_first4-analyzer_fwd_first4", "analyzer_back_first4=64", "analyzer_fwd_first4=64"),
                    ):
                        for kind in ("single", "twin"):
                            est = (metric(stats, bases, g, m1, kind)
                                   - metric(stats, bases, g, m2, kind))
                            vals = (series(stats, bases, g, m1, kind)
                                    - series(stats, bases, g, m2, kind))
                            add_cmp(comparisons, "mask", scope_label, naming, numbering,
                                    g, m1, contrast, kind, vals, est)
                    def mask_ci(contrast, kind):
                        for cc in reversed(comparisons):
                            if (cc["scope"] == "mask" and cc["batch"] == scope_label
                                    and cc["naming"] == naming
                                    and cc["numbering"] == numbering and cc["group"] == g
                                    and cc["contrast"] == contrast and cc["metric"] == kind):
                                return fmt(cc["estimate"], cc["lo"], cc["hi"])
                        return "-"
                    lines.append(f"| {scope_label} | {naming} | {numbering} | {g} | "
                                 f"{mask_ci('analyzer_back-analyzer_fwd', 'single')} | "
                                 f"{mask_ci('analyzer_fwd_first4-analyzer_fwd', 'single')} | "
                                 f"{mask_ci('analyzer_fwd_first4-local_global', 'single')} | "
                                 f"{mask_ci('analyzer_back_first4-analyzer_fwd_first4', 'single')} | "
                                 f"{mask_ci('analyzer_back-analyzer_fwd', 'twin')} | "
                                 f"{mask_ci('analyzer_fwd_first4-analyzer_fwd', 'twin')} | "
                                 f"{mask_ci('analyzer_fwd_first4-local_global', 'twin')} | "
                                 f"{mask_ci('analyzer_back_first4-analyzer_fwd_first4', 'twin')} |")

    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.with_suffix(".json").write_text(
        json.dumps({"cells": summary, "comparisons": comparisons}, indent=2) + "\n",
        encoding="utf-8", newline="\n")
    a.out.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print("wrote", a.out, "and", a.out.with_suffix(".json"), "comparisons", len(comparisons))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
