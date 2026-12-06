"""Paired comparison between two frozen runs (e.g. uniform naming vs n/d contrast).

Both runs must cover the same instances and modes; the script joins on
(mode, id) and reports, per mode and per distance:

    accuracy of each condition,
    twin-pair accuracy of each condition,
    exact McNemar on the same instances.

    python w4_compare.py \
        --base results/frozen_3b/per_item.csv \
        --contrast results/frozen_3b_fillersd/per_item.csv \
        --out results/compare_uniform_vs_fillersd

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
    ap.add_argument("--out", type=Path, default=None)
    a = ap.parse_args()

    base = read_rows(a.base)
    contrast = read_rows(a.contrast)
    b_index = {(r["mode"], r["id"]): r for r in base}
    c_index = {(r["mode"], r["id"]): r for r in contrast}
    if set(b_index) != set(c_index):
        missing = len(set(b_index) ^ set(c_index))
        raise SystemExit(f"the two runs do not cover the same (mode, id) cells: {missing} differ")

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

    out_dir = a.out or a.base.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    with (out_dir / "compare_summary.csv").open("w", newline="", encoding="utf-8") as fh:
        wr = csv.DictWriter(fh, fieldnames=list(rows_out[0].keys()))
        wr.writeheader()
        for r in rows_out:
            wr.writerow({k: (f"{v:.4f}" if isinstance(v, float) else v) for k, v in r.items()})
    with (out_dir / "compare_meta.json").open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps({"base": str(a.base), "contrast": str(a.contrast),
                             "cells_compared": len(b_index),
                             "note": "cells = (mode, instance) pairs; instances = 360"}, indent=2) + "\n")

    print(f"{'mode':26s} {'dist':5s} {'n':>4s} {'base':>6s} {'contrast':>8s} "
          f"{'pairB':>6s} {'pairC':>6s} {'B-only':>6s} {'C-only':>6s} {'p':>9s}")
    for r in rows_out:
        print(f"{r['mode']:26s} {str(r['distance']):5s} {r['n_instances']:4d} "
              f"{r['base_acc']:6.3f} {r['contrast_acc']:8.3f} "
              f"{r['base_pair_acc']:6.3f} {r['contrast_pair_acc']:6.3f} "
              f"{r['base_only']:6d} {r['contrast_only']:6d} {r['mcnemar_p']:9.2e}")
    print("\nwrote", out_dir / "compare_summary.csv")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
