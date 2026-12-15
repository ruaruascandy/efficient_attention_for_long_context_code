"""Stage metrics for LCC: pool -> ranking -> final hit on the same dev rows.

    python w4_lcc_stages.py --ranker results/lcc_ranker.json \
      --csv annotations/lcc/LCC_Sample_Verification_ZH.csv \
      --out docs/lcc/LCC_Stage_Metrics.md

The three numbers use one denominator (all reviewed rows with remote evidence):
  pool      correct evidence enters the prefix-only lexical candidate pool
  rank|pool among pooled rows, the method selects the acceptable evidence
  final     selected hit over all rows; not-in-pool rows are retained as failures

Copyable rows are separated from manual dependency evidence.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

W4 = Path(__file__).resolve().parent
METHODS = ("lexical", "distance", "learned")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ranker", type=Path, default=W4 / "results" / "lcc_ranker.json")
    ap.add_argument("--csv", type=Path, default=W4 / "annotations" / "lcc" / "LCC_Sample_Verification_ZH.csv")
    ap.add_argument("--budget", default="64")
    ap.add_argument("--out", type=Path, default=W4 / "docs" / "lcc" / "LCC_Stage_Metrics.md")
    a = ap.parse_args()

    rank = json.loads(a.ranker.read_text(encoding="utf-8"))
    ann = {}
    with a.csv.open(encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh):
            ann[int(row["index"])] = row
    rows = [r for r in rank["dev"] if r.get("acceptable")]
    out_rows = []
    for r in rows:
        idx = int(r["index"])
        meta = ann.get(idx, {})
        out_rows.append({
            "index": idx,
            "copyable": meta.get("verdict_copyable", "").strip().lower() == "yes",
            "target_type": meta.get("verdict_target_type", "").strip(),
            "in_pool": bool(r["candidate_coverage"]),
            "hit": {m: bool(r["metrics"][a.budget][m]["hit"]) for m in METHODS},
        })
    n = len(out_rows)
    tables = {}
    for subset_name, subset in (("all", out_rows),
                                ("copyable", [r for r in out_rows if r["copyable"]]),
                                ("dependency", [r for r in out_rows if not r["copyable"]])):
        block = {}
        for m in METHODS:
            pooled = [r for r in subset if r["in_pool"]]
            hits = [r for r in subset if r["hit"][m]]
            block[m] = {
                "n": len(subset),
                "pool_rate": len(pooled) / len(subset) if subset else None,
                "rank_given_pool": (sum(1 for r in pooled if r["hit"][m]) / len(pooled)
                                    if pooled else None),
                "final_hit": len(hits) / len(subset) if subset else None,
                "pool_n": len(pooled),
                "hit_n": len(hits),
            }
        tables[subset_name] = block
    not_in_pool = sorted(r["index"] for r in out_rows if not r["in_pool"])
    test_rows = [r for r in rank["test"] if r.get("acceptable")]
    test_out = []
    for r in test_rows:
        test_out.append({"in_pool": bool(r["candidate_coverage"]),
                         "hit": {m: bool(r["metrics"][a.budget][m]["hit"]) for m in METHODS}})
    test_tables = {}
    for m in METHODS:
        pooled = [r for r in test_out if r["in_pool"]]
        hits = [r for r in test_out if r["hit"][m]]
        test_tables[m] = {"n": len(test_out),
                          "pool_rate": len(pooled) / len(test_out) if test_out else None,
                          "rank_given_pool": (sum(1 for r in pooled if r["hit"][m]) / len(pooled)
                                              if pooled else None),
                          "final_hit": len(hits) / len(test_out) if test_out else None,
                          "pool_n": len(pooled), "hit_n": len(hits)}
    result = {"budget": a.budget, "n": n, "tables": tables, "test": test_tables,
              "not_in_pool": not_in_pool, "rows": out_rows}
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.with_suffix(".json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                                          encoding="utf-8", newline="\n")

    def pct(x):
        return "-" if x is None else f"{100*x:.1f}%"
    lines = ["# LCC stage metrics", "",
             f"Dev remote evidence rows: {n}; budget: {a.budget} tokens; same rows for all methods.", "",
             f"## Internal held-out (199 rows from LCC test; n={len(test_out)})", "",
             "| method | pool rate | rank given pool | final hit |",
             "|---|---:|---:|---:|"]
    for m in METHODS:
        b = test_tables[m]
        lines.append(f"| {m} | {pct(b['pool_rate'])} | {pct(b['rank_given_pool'])} | {pct(b['final_hit'])} |")
    lines += ["", "The 199-row internal pool rate is 100% **by construction**: `lcc_rank_data.py` filters to rows with lexical positive and negative candidates (`if not pos or not neg: continue`). It is not a recall estimate and is not comparable to the Dev 96.3% pool rate.", "",
              "## Dev (30 reviewed; 27 with remote evidence)", "",
              "| method | pool rate | rank given pool | final hit |",
              "|---|---:|---:|---:|"]
    for m in METHODS:
        b = tables["all"][m]
        lines.append(f"| {m} | {pct(b['pool_rate'])} | {pct(b['rank_given_pool'])} | {pct(b['final_hit'])} |")
    lines += ["", "## By evidence type", "",
              "| type | n | method | pool rate | rank given pool | final hit |",
              "|---|---:|---|---:|---:|---:|"]
    for subset in ("copyable", "dependency"):
        for m in METHODS:
            b = tables[subset][m]
            lines.append(f"| {subset} | {b['n']} | {m} | {pct(b['pool_rate'])} | "
                         f"{pct(b['rank_given_pool'])} | {pct(b['final_hit'])} |")
    lines += ["", "## Not-in-pool failures (retained in final denominator)", "",
              ", ".join(str(i) for i in not_in_pool) if not_in_pool else "none", "",
              "`rank given pool` is descriptive: not-in-pool rows are excluded from its denominator,",
              "but they remain failures in `final hit`."]
    a.out.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"n": n, "not_in_pool": not_in_pool,
                      "tables": tables}, ensure_ascii=False, indent=2))
    print("wrote", a.out, "and", a.out.with_suffix(".json"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
