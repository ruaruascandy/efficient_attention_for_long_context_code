"""Acceptance test for the three copyable LCC samples.

The acceptance table is lexical, at a 64-token budget with a free 64-token local
window. Acceptable remote lines are the full-line copy locations:
  2340: 391 or 498
  3277: 793
  5224: 368
Any one acceptable line counts as a hit.

    cd week4
    python lcc_acceptance.py
    python lcc_coverage.py --query prefix --local-tokens 64 --self-check
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lcc_coverage as C  # noqa: E402
import w3_core as core  # noqa: E402

EXPECTED = {
    2340: {"acceptable": [391, 498], "prefix_candidate": True,
           "prefix_selected": False, "gt_selected": True},
    3277: {"acceptable": [793], "prefix_candidate": True,
           "prefix_selected": False, "gt_selected": True},
    5224: {"acceptable": [368], "prefix_candidate": False,
           "prefix_selected": False, "gt_selected": True},
}


def yes(b: bool) -> str:
    return "yes" if b else "no"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", type=Path, default=C.W4 / "results" / "lcc_sample_30" / "sample.jsonl")
    ap.add_argument("--out", type=Path, default=C.W4 / "results" / "lcc_acceptance.json")
    ap.add_argument("--report", type=Path, default=C.W4 / "docs" / "lcc" / "LCC_Acceptance_Report.md")
    ap.add_argument("--indices", type=int, nargs="+", default=None)
    ap.add_argument("--local-tokens", type=int, default=64)
    a = ap.parse_args()

    tok = core.load_tokenizer()
    rows = [json.loads(l) for l in a.sample.read_text(encoding="utf-8").splitlines()]
    wanted = set(a.indices) if a.indices else set(EXPECTED)
    rows = [r for r in rows if r["index"] in wanted]
    out_rows = []
    all_ok = True
    for r in rows:
        idx = r["index"]
        if idx not in EXPECTED:
            continue
        exp = EXPECTED[idx]
        ctx, gt, lines = r["context"], r["gt"], r["context"].splitlines()
        local = C.local_window(tok, lines, a.local_tokens)
        full = [i + 1 for i, line in enumerate(lines) if line.strip() == gt.strip()]
        remote = [i for i in full if i - 1 not in local]
        actual = {"index": idx, "full_line_locations": full, "acceptable_remote": remote,
                  "expected": exp, "queries": {}}
        for q in ("prefix", "gt"):
            if q == "prefix":
                qn = C.prefix_names(tok, ctx, a.local_tokens)
                qi = C.indent(next((ln for ln in reversed(lines) if ln.strip()), ""))
            else:
                qn = C.names(gt)
                qi = C.indent(gt)
            cand = [i for i in C.lexical_candidates(ctx, qn) if i not in local]
            cand_set = {i + 1 for i in cand}
            sel64, cost64 = C.select(cand, tok, lines, 64)
            sel64_set = {i + 1 for i in sel64}
            candidate_hit = any(x in cand_set for x in exp["acceptable"])
            selected_hit = any(x in sel64_set for x in exp["acceptable"])
            budgets = {}
            for b in C.BUDGETS:
                sel, cost = C.select(cand, tok, lines, b)
                s = {i + 1 for i in sel}
                budgets[str(b)] = {
                    "selected": sorted(s),
                    "cost": cost,
                    "selected_hit": any(x in s for x in exp["acceptable"]),
                }
            actual["queries"][q] = {
                "candidate_lines": sorted(cand_set),
                "candidate_hit": candidate_hit,
                "selected_64": sorted(sel64_set),
                "selected_64_hit": selected_hit,
                "cost_64": cost64,
                "budgets": budgets,
            }
        checks = {
            "acceptable_remote": remote == exp["acceptable"],
            "prefix_candidate": actual["queries"]["prefix"]["candidate_hit"] == exp["prefix_candidate"],
            "prefix_selected": actual["queries"]["prefix"]["selected_64_hit"] == exp["prefix_selected"],
            "gt_selected": actual["queries"]["gt"]["selected_64_hit"] == exp["gt_selected"],
        }
        actual["checks"] = checks
        actual["pass"] = all(checks.values())
        all_ok = all_ok and actual["pass"]
        out_rows.append(actual)

    out = {"n": len(out_rows), "pass": all_ok, "rows": out_rows}
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    lines_md = ["# LCC copyable acceptance test", "",
                "Free local window is line-expanded; the 64-token budget charges only remote lines.",
                "Acceptable evidence is the full-line copy location; for 2340 either line counts.",
                "", "| sample | acceptable remote | prefix candidate | prefix selected | gt selected | result |",
                "|---:|---|---:|---:|---:|---|"]
    for r in out_rows:
        p, g = r["queries"]["prefix"], r["queries"]["gt"]
        lines_md.append(f"| {r['index']} | {r['acceptable_remote']} | {yes(p['candidate_hit'])} | "
                        f"{yes(p['selected_64_hit'])} | {yes(g['selected_64_hit'])} | "
                        f"{'PASS' if r['pass'] else 'FAIL'} |")
    lines_md += ["", "`PASS` means the behavior matches the expected acceptance criterion (including 5224 correctly not entering the prefix candidate set); it does not mean the evidence was selected.", "", "## Details", "",
                 "| sample | query | candidates | selected at 64 | cost | selected at 256 | cost 256 |",
                 "|---:|---|---:|---:|---:|---:|---:|"]
    for r in out_rows:
        for q in ("prefix", "gt"):
            d = r["queries"][q]
            lines_md.append(f"| {r['index']} | {q} | {len(d['candidate_lines'])} | "
                            f"{d['selected_64']} | {d['cost_64']} | "
                            f"{d['budgets']['256']['selected']} | {d['budgets']['256']['cost']} |")
    lines_md += ["", "## Notes", "",
                 "- This acceptance table uses the lexical selector: query names from the prefix or gt, "
                 "all remote lines containing them, ranked by overlap and proximity.",
                 "- Candidate lines, selected lines and actual remote cost are stored in the JSON.",
                 "- A FAIL means the implementation, the data hash, or the expected table must be checked."]
    a.report.write_text("\n".join(lines_md) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(out, ensure_ascii=False, indent=2))
    print("wrote", a.out, "and", a.report)
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
