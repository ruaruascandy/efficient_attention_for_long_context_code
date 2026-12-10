"""Tables for the two-batch numbering/mask grid.

    python w4_grid_tables.py --data-root results/grid_runs \
      --out docs/layout/Grid_Results.md

The script refuses incomplete twin pairs and missing (batch, naming, numbering)
combinations. Each data set must contain 1,440 rows x 7 modes.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

W4 = Path(__file__).resolve().parent
MODES = ["full", "window=64", "local_global=64:first:4",
         "analyzer_fwd=64", "analyzer_back=64",
         "analyzer_fwd_first4=64", "analyzer_back_first4=64"]
GROUPS = ["32", "450", "1646", "4051"]
BATCHES = ["b1", "b2"]
NAMINGS = ["n", "d"]
NUMBERINGS = ["original", "defslot", "permuted"]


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


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-root", type=Path, default=W4 / "results" / "grid_runs")
    ap.add_argument("--out", type=Path, default=W4 / "docs" / "layout" / "Grid_Results.md")
    a = ap.parse_args()

    lines = ["# Numbering x mask grid results", "",
             "Two independent batches; 90 bases x 2 queries x 2 twins x 4 positions = 1,440 rows per",
             "naming/numbering dataset. Correct counts are /360 per distance; twin counts are /180.",
             "Window is group target 32, measured 59; other columns use measured gaps.", ""]
    summary = {}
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
                for g in GROUPS:
                    for m in MODES:
                        rs = [r for r in rows if r["group"] == g and r["mode"] == m]
                        if len(rs) != 360:
                            raise SystemExit(f"{key} {g} {m}: {len(rs)} rows, expected 360")
                        _, complete, bad = pair_counts(rs)
                        if bad or complete != 180:
                            raise SystemExit(f"{key} {g} {m}: incomplete pairs {bad}, complete {complete}")
                lines += [f"## {key}: main (correct / 360)", "",
                          "| method | window (target 32, measured 59) | 450 (449) | 1646 (1649) | 4051 (4049) |",
                          "|---|---:|---:|---:|---:|"]
                for m in MODES:
                    vals = []
                    for g in GROUPS:
                        rs = [r for r in rows if r["group"] == g and r["mode"] == m]
                        c = sum(int(r["correct"]) for r in rs)
                        vals.append(f"{c}/{len(rs)}")
                    lines.append(f"| {m} | {' | '.join(vals)} |")
                lines += ["", f"## {key}: twin pairs both correct (pairs / 180)", "",
                          "| method | window | 450 | 1646 | 4051 |", "|---|---:|---:|---:|---:|"]
                for m in MODES:
                    vals = []
                    for g in GROUPS:
                        rs = [r for r in rows if r["group"] == g and r["mode"] == m]
                        c, n, bad = pair_counts(rs)
                        vals.append(f"{c}/{n}")
                    lines.append(f"| {m} | {' | '.join(vals)} |")
                summary[key] = {"rows": len(rows), "modes": MODES,
                                "distance_targets": GROUPS, "twin_complete": 180}
                lines.append("")
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.with_suffix(".json").write_text(json.dumps(summary, indent=2) + "\n",
                                          encoding="utf-8", newline="\n")
    a.out.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print("wrote", a.out, "and", a.out.with_suffix(".json"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
