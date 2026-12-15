"""Paired comparison between two frozen runs (e.g. uniform naming vs n/d contrast).

Both runs must cover the same instances and modes; the script joins on
(mode, id) and reports, per mode and per distance:

    accuracy of each condition,
    twin-pair accuracy of each condition,
    exact McNemar on the same instances (PER-ITEM test: the four instances of a
    base program share the program and are correlated, so the p-value is a
    per-item test, not a program-level one),
    a program-level summary (each base program = its 4 instances): improved,
    unchanged, worse.

    python w4_compare.py \
        --base results/main_uniform_frozen_3b/per_item.csv \
        --contrast results/nd_contrast_frozen_3b/per_item.csv \
        --out results/compare_nd

Outputs: compare_summary.csv (p in scientific notation), program_level.csv,
compare_meta.json. Use --intersect when the contrast run covers fewer distances
(e.g. a 4051-only evaluation against the full frozen per_item file).

The two runs must use the same data seeds; the n/d contrast only changes the
first character of filler identifiers, so instance ids and answers are equal.
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import sys
from pathlib import Path

W4 = Path(__file__).resolve().parent
PROJECT = W4.parent
sys.path.insert(0, str(PROJECT / "week3"))
import w3_core as core  # noqa: E402


def read_rows(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def pair_key(row: dict) -> tuple[str, str]:
    return row["mode"], row["pair_id"]


def pair_accuracy(rows: list[dict]) -> dict[tuple[str, str], bool]:
    """(mode, pair_id) -> both twins correct."""
    twins: dict[tuple[str, str], list[int]] = collections.defaultdict(list)
    for r in rows:
        twins[pair_key(r)].append(int(r["correct"]))
    return {k: all(v) for k, v in twins.items()}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", type=Path, required=True)
    ap.add_argument("--contrast", type=Path, required=True)
    ap.add_argument("--modes", nargs="+", default=None,
                    help="restrict both runs to these mode labels (e.g. gold_union=64)")
    ap.add_argument("--intersect", action="store_true",
                    help="compare the common (mode, id) cells when one run covers fewer distances")
    ap.add_argument("--out", type=Path, default=None)
    a = ap.parse_args()

    base = read_rows(a.base)
    contrast = read_rows(a.contrast)
    if a.modes:
        base = [r for r in base if r["mode"] in a.modes]
        contrast = [r for r in contrast if r["mode"] in a.modes]
    b_index = {(r["mode"], r["id"]): r for r in base}
    c_index = {(r["mode"], r["id"]): r for r in contrast}
    dropped = 0
    if set(b_index) != set(c_index):
        if not a.intersect:
            missing = len(set(b_index) ^ set(c_index))
            raise SystemExit(f"the two runs do not cover the same (mode, id) cells: {missing} differ")
        common = set(b_index) & set(c_index)
        dropped = len(set(b_index) ^ set(c_index))
        b_index = {k: b_index[k] for k in common}
        c_index = {k: c_index[k] for k in common}
        if not b_index:
            raise SystemExit("no common (mode, id) cells")

    modes = list(dict.fromkeys(r["mode"] for r in base))
    distances = sorted({r["distance_target"] for r in base})
    base_pair = pair_accuracy(base)
    contrast_pair = pair_accuracy(contrast)

    rows_out = []
    for mode in modes:
        for dist in ["all"] + distances:
            keys = [k for k in b_index if k[0] == mode
                    and (dist == "all" or b_index[k]["distance_target"] == dist)]
            if not keys:
                continue
            b_ok = [int(b_index[k]["correct"]) for k in keys]
            c_ok = [int(c_index[k]["correct"]) for k in keys]
            b = sum(1 for x, y in zip(b_ok, c_ok) if x and not y)
            c = sum(1 for x, y in zip(b_ok, c_ok) if y and not x)
            pair_ids = {pair_key(b_index[k]) for k in keys}
            bp = sum(1 for pid in pair_ids if base_pair.get(pid))
            cp = sum(1 for pid in pair_ids if contrast_pair.get(pid))
            rows_out.append({
                "mode": mode, "distance": dist, "n_instances": len(keys),
                "base_acc": sum(b_ok) / len(keys),
                "contrast_acc": sum(c_ok) / len(keys),
                "n_pairs": len(pair_ids),
                "base_pair_acc": bp / len(pair_ids),
                "contrast_pair_acc": cp / len(pair_ids),
                "base_only": b, "contrast_only": c,
                "mcnemar_p": core.mcnemar_exact(b, c),
            })

    # program-level: a base program contributes 4 instances (2 twins x 2 variants)
    per_program: dict[tuple[str, str], list[int]] = collections.defaultdict(lambda: [0, 0])
    for k in b_index:
        key = (k[0], b_index[k]["base_program_id"])
        per_program[key][0] += int(b_index[k]["correct"])
        per_program[key][1] += int(c_index[k]["correct"])
    distance_of = {b_index[k]["base_program_id"]: b_index[k]["distance_target"] for k in b_index}
    prog_rows = []
    for mode in modes:
        for dist in ["all"] + distances:
            prog_keys = [(m, bid) for (m, bid) in per_program if m == mode
                         and (dist == "all" or distance_of[bid] == dist)]
            if not prog_keys:
                continue
            improved = sum(1 for _, bid in prog_keys
                           if per_program[(mode, bid)][1] > per_program[(mode, bid)][0])
            unchanged = sum(1 for _, bid in prog_keys
                            if per_program[(mode, bid)][1] == per_program[(mode, bid)][0])
            worse = sum(1 for _, bid in prog_keys
                        if per_program[(mode, bid)][1] < per_program[(mode, bid)][0])
            prog_rows.append({
                "mode": mode, "distance": dist, "n_programs": len(prog_keys),
                "instances_per_program": 4,
                "improved": improved, "unchanged": unchanged, "worse": worse,
                "base_correct_total": sum(per_program[k][0] for k in prog_keys),
                "contrast_correct_total": sum(per_program[k][1] for k in prog_keys),
            })

    out_dir = a.out or a.base.parent
    out_dir.mkdir(parents=True, exist_ok=True)

    def fmt(key: str, value):
        if key == "mcnemar_p":
            return f"{value:.3e}"
        return f"{value:.4f}" if isinstance(value, float) else value

    with (out_dir / "compare_summary.csv").open("w", newline="", encoding="utf-8") as fh:
        wr = csv.DictWriter(fh, fieldnames=list(rows_out[0].keys()))
        wr.writeheader()
        for r in rows_out:
            wr.writerow({k: fmt(k, v) for k, v in r.items()})
    with (out_dir / "program_level.csv").open("w", newline="", encoding="utf-8") as fh:
        wr = csv.DictWriter(fh, fieldnames=list(prog_rows[0].keys()))
        wr.writeheader()
        wr.writerows(prog_rows)
    with (out_dir / "compare_meta.json").open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps({"base": a.base.as_posix(), "contrast": a.contrast.as_posix(),
                             "cells_compared": len(b_index),
                             "intersected": a.intersect, "cells_dropped": dropped,
                             "note": "cells = (mode, instance) pairs; mcnemar_p is a "
                                     "per-item exact test; program_level.csv aggregates "
                                     "the 4 instances of each base program"}, indent=2) + "\n")

    if a.intersect:
        print(f"intersected on {len(b_index)} common cells ({dropped} dropped)")
    print(f"{'mode':26s} {'dist':5s} {'n':>4s} {'base':>6s} {'contrast':>8s} "
          f"{'pairB':>6s} {'pairC':>6s} {'B-only':>6s} {'C-only':>6s} {'p':>10s}")
    for r in rows_out:
        print(f"{r['mode']:26s} {str(r['distance']):5s} {r['n_instances']:4d} "
              f"{r['base_acc']:6.3f} {r['contrast_acc']:8.3f} "
              f"{r['base_pair_acc']:6.3f} {r['contrast_pair_acc']:6.3f} "
              f"{r['base_only']:6d} {r['contrast_only']:6d} {r['mcnemar_p']:10.2e}")
    print(f"\nprogram-level (4 instances per base program; mcnemar above is per-item)")
    print(f"{'mode':26s} {'dist':5s} {'programs':>8s} {'improved':>8s} {'unchanged':>9s} "
          f"{'worse':>5s} {'base_ok':>7s} {'contrast_ok':>11s}")
    for r in prog_rows:
        if r["distance"] != "all":
            continue
        print(f"{r['mode']:26s} {'all':5s} {r['n_programs']:8d} {r['improved']:8d} "
              f"{r['unchanged']:9d} {r['worse']:5d} {r['base_correct_total']:7d} "
              f"{r['contrast_correct_total']:11d}")
    print("\nwrote", out_dir / "compare_summary.csv", "and", out_dir / "program_level.csv")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
