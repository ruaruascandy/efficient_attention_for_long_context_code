"""Coverage of manual evidence by a strict analyzer, a relaxed structural baseline,
and a lexical baseline, on the 30 fixed LCC samples.

    python lcc_coverage.py --out results/lcc_coverage.json --report LCC_Coverage_Report.md

Definitions:
  strict      week2_mvp.analyze(context): requires the restricted subset and a final
              top-level result assignment; failure counts as zero candidates.
  structural  relaxed, indentation/assignment/use-based candidate generator; no full
              AST is required, so it runs on truncated real code. Candidates inside the
              target's enclosing scope are definitions of target identifiers first,
              then other uses, ranked by proximity to the target.
  lexical     all lines ranked by the number of target identifiers they contain, then
              proximity.

The manual evidence lines come from LCC_Sample_Verification_ZH.csv. Docstring rows
(empty evidence) are excluded from evidence coverage but kept in analysis counts.
Coverage at a token budget is the fraction of manual evidence lines selected before
the cumulative token count of selected lines exceeds the budget.
"""
from __future__ import annotations

import argparse
import collections
import csv
import io
import json
import keyword
import re
import sys
from pathlib import Path

W4 = Path(__file__).resolve().parent
PROJECT = W4.parent
sys.path.insert(0, str(PROJECT / "week2" / "selection"))
sys.path.insert(0, str(PROJECT / "week3"))
import week2_mvp as w2  # noqa: E402
import w3_core as core  # noqa: E402

IDENT = re.compile(r"[A-Za-z_]\w*")
ASSIGN = re.compile(r"^\s*(?:self\.)?(\w+)\s*(?:[-+*/%&|^]?=)(?!=)")
DEF = re.compile(r"^\s*(?:async\s+)?def\s+(\w+)")
CLASS = re.compile(r"^\s*class\s+(\w+)")
BUDGETS = (32, 64, 128, 256)


def indent(line: str) -> int:
    return len(line[: len(line) - len(line.lstrip())].expandtabs(8))


def names(text: str) -> list[str]:
    out = []
    for x in IDENT.findall(text):
        if x not in keyword.kwlist and x != "self" and x not in out:
            out.append(x)
    return out


def parse_evidence(s: str) -> list[int]:
    lines = []
    for part in s.split(";"):
        part = part.strip()
        if not part or part == "?":
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            lines.extend(range(int(a), int(b) + 1))
        else:
            lines.append(int(part))
    return sorted(set(lines))


def scope_start(lines: list[str], target_indent: int) -> int:
    for i in range(len(lines) - 1, -1, -1):
        line = lines[i]
        if not line.strip():
            continue
        if indent(line) < target_indent and (DEF.match(line) or CLASS.match(line)):
            return i
    return 0


def structural_candidates(ctx: str, target: str) -> list[int]:
    lines = ctx.splitlines()
    tnames = names(target)
    if not tnames:
        return []
    tgt_indent = indent(target)
    start = scope_start(lines, tgt_indent)
    end = len(lines) - 1
    defs, uses = [], []
    for i in range(start, end + 1):
        line = lines[i]
        if not line.strip():
            continue
        m = ASSIGN.match(line) or DEF.match(line) or CLASS.match(line)
        hit = m.group(1) if m else None
        if hit and hit in tnames:
            defs.append(i)
        elif any(n in line for n in tnames):
            uses.append(i)
    if not defs and not uses:
        # Scope-local lookup found nothing (e.g. the target calls a method defined
        # elsewhere in the file). Fall back to a file-level scan; this is the
        # relaxed static baseline, not a full call-graph analyser.
        for i in range(0, end + 1):
            line = lines[i]
            if not line.strip():
                continue
            m = ASSIGN.match(line) or DEF.match(line) or CLASS.match(line)
            hit = m.group(1) if m else None
            if hit and hit in tnames:
                defs.append(i)
            elif any(n in line for n in tnames):
                uses.append(i)
    def score_use(i):
        overlap = sum(1 for n in tnames if n in lines[i])
        return (-overlap, abs(i - end))
    uses.sort(key=score_use)
    seen, out = set(), []
    for i in defs + uses:
        if i not in seen:
            seen.add(i); out.append(i)
    return out


def lexical_candidates(ctx: str, target: str) -> list[int]:
    lines = ctx.splitlines()
    tnames = names(target)
    if not tnames:
        return []
    scored = []
    for i, line in enumerate(lines):
        overlap = sum(1 for n in tnames if n in line)
        if overlap:
            scored.append((-overlap, abs(i - len(lines)), i))
    scored.sort()
    return [i for _, _, i in scored]


def line_tokens(tok, line: str) -> int:
    enc = tok.encode(line, add_special_tokens=False)
    return len(enc["input_ids"] if isinstance(enc, dict) else enc)


def cover(order: list[int], gold: list[int], tok, lines: list[str], budget: int):
    chosen, used = [], 0
    for i in order:
        n = line_tokens(tok, lines[i])
        if used + n > budget:
            break
        chosen.append(i); used += n
    if not gold:
        return 0.0, 0, 0
    hit = len(set(chosen) & set(gold))
    return hit / len(gold), hit, len(gold)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", type=Path, default=W4 / "results" / "lcc_sample_30" / "sample.jsonl")
    ap.add_argument("--csv", type=Path, default=W4 / "LCC_Sample_Verification_ZH.csv")
    ap.add_argument("--out", type=Path, default=W4 / "results" / "lcc_coverage.json")
    ap.add_argument("--report", type=Path, default=W4 / "LCC_Coverage_Report.md")
    a = ap.parse_args()

    tok = core.load_tokenizer()
    rows = [json.loads(l) for l in a.sample.read_text(encoding="utf-8").splitlines()]
    verdicts = {r["index"]: r for r in csv.DictReader(io.StringIO(a.csv.read_text(encoding="utf-8-sig")))}
    results = []
    strict_ok = 0
    struct_gen = lex_gen = 0
    evidence_rows = 0
    for r in rows:
        idx = r["index"]; ctx = r["context"]; gt = r["gt"]; lines = ctx.splitlines()
        v = verdicts[str(idx)]
        gold = [i - 1 for i in parse_evidence(v["evidence_lines"]) if 1 <= i <= len(lines)]
        has_evidence = bool(gold)
        if has_evidence:
            evidence_rows += 1
        try:
            w2.analyze(ctx)
            strict_ok += 1; err = ""
        except Exception as exc:  # noqa: BLE001
            err = f"{type(exc).__name__}: {str(exc)[:80]}"
        struct = structural_candidates(ctx, gt)
        lex = lexical_candidates(ctx, gt)
        if struct: struct_gen += 1
        if lex: lex_gen += 1
        row = {"index": idx, "has_evidence": has_evidence, "gold_lines": len(gold),
               "strict_error": err, "struct_gen": bool(struct), "lex_gen": bool(lex),
               "struct_unbounded_recall": (len(set(struct) & set(gold)) / len(gold)) if gold else None,
               "lex_unbounded_recall": (len(set(lex) & set(gold)) / len(gold)) if gold else None,
               "budgets": {}}
        for b in BUDGETS:
            sr, sh, sg = cover(struct, gold, tok, lines, b)
            lr, lh, lg = cover(lex, gold, tok, lines, b)
            row["budgets"][str(b)] = {"struct": sr, "struct_hit": sh, "struct_gold": sg,
                                     "lex": lr, "lex_hit": lh, "lex_gold": lg}
        results.append(row)

    ev_rows = [r for r in results if r["has_evidence"]]
    summary = {"n": len(rows), "n_with_evidence": evidence_rows,
               "strict_success": strict_ok, "strict_fail": len(rows) - strict_ok,
               "strict_error_types": dict(collections.Counter(
                   r["strict_error"].split(":")[0] for r in results if r["strict_error"])),
               "structural_candidate_generation": struct_gen,
               "lexical_candidate_generation": lex_gen,
               "struct_unbounded_mean": sum(r["struct_unbounded_recall"] for r in ev_rows) / len(ev_rows),
               "lex_unbounded_mean": sum(r["lex_unbounded_recall"] for r in ev_rows) / len(ev_rows),
               "budgets": {}}
    for b in BUDGETS:
        ss = [r["budgets"][str(b)]["struct"] for r in results if r["has_evidence"]]
        ll = [r["budgets"][str(b)]["lex"] for r in results if r["has_evidence"]]
        summary["budgets"][str(b)] = {"struct_mean_recall": sum(ss) / len(ss),
                                      "lex_mean_recall": sum(ll) / len(ll)}
    out = {"summary": summary, "rows": results}
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    lines_md = ["# LCC coverage: strict analyzer vs structural vs lexical", "",
                f"30 fixed validation samples (seed 20261207); {evidence_rows} have manual evidence lines "
                f"(the 3 docstring targets have none and are kept in the analysis counts, not in coverage).", "",
                "## Analysis / candidate generation", "",
                "| method | analyzed / candidate | count | unbounded evidence recall (27 with evidence) |", "|---|---|---:|---:|",
                f"| strict week2 analyzer | success | {strict_ok}/{len(rows)} | - |",
                f"| relaxed structural | non-empty candidates | {struct_gen}/{len(rows)} | "
                f"{summary['struct_unbounded_mean']:.3f} |",
                f"| lexical | non-empty candidates | {lex_gen}/{len(rows)} | "
                f"{summary['lex_unbounded_mean']:.3f} |", "",
                "Unbounded recall is measured on the candidate set before any token budget; it separates candidate generation from ranking.",
                f"Strict failure types: {summary['strict_error_types']}.", "",
                "## Coverage of manual evidence at a token budget", "",
                "| budget (tokens) | structural mean recall | lexical mean recall |",
                "|---:|---:|---:|"]
    for b in BUDGETS:
        s = summary["budgets"][str(b)]
        lines_md.append(f"| {b} | {s['struct_mean_recall']:.3f} | {s['lex_mean_recall']:.3f} |")
    lines_md += ["", "## Per sample", "",
                 "| index | evidence lines | structural gen | lexical gen | struct unbounded | lex unbounded | 64 struct | 64 lex |",
                 "|---:|---:|---|---|---:|---:|---:|---:|"]
    for r in results:
        def f(x): return "-" if x is None else f"{x:.2f}"
        lines_md.append(f"| {r['index']} | {r['gold_lines']} | {r['struct_gen']} | {r['lex_gen']} | "
                        f"{f(r['struct_unbounded_recall'])} | {f(r['lex_unbounded_recall'])} | "
                        f"{f(r['budgets']['64']['struct'])} | {f(r['budgets']['64']['lex'])} |")
    lines_md += ["", "## Interpretation", "",
                 "- The strict analyzer requires the Week-2 restricted subset and a final top-level result "
                 "assignment; it produces candidates for none of the 30 real-code contexts, so the first "
                 "bottleneck is syntax/subset support, not ranking.",
                 "- The structural and lexical baselines both run without a full parser; their candidate "
                 "generation is reported separately from budgeted coverage.",
                 "- Coverage uses the manual evidence lines from LCC_Sample_Verification_ZH.csv; docstring "
                 "rows are excluded from coverage but remain in the analysis denominator.",
                 "- The relaxed structural baseline is not a full static analyzer: it uses indentation, "
                 "assignment/definition and use lines, with a file-level fallback when the local scope has "
                 "no candidates. It produces candidates for all 30 but covers only "
                 f"{summary['struct_unbounded_mean']:.3f} of the manual evidence before any budget; the "
                 f"lexical baseline covers {summary['lex_unbounded_mean']:.3f}. Thus candidate generation, "
                 "not only ranking, is a bottleneck.",
                 "- At 256 tokens the structural/lexical recalls are "
                 f"{summary['budgets']['256']['struct_mean_recall']:.3f} / "
                 f"{summary['budgets']['256']['lex_mean_recall']:.3f}; the gap to unbounded recall is the "
                 "ranking loss. A tolerant parser (parso/tree-sitter) and a larger manual annotation would "
                 "be the next step for a true static-vs-lexical comparison."]
    a.report.write_text("\n".join(lines_md) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(summary, indent=2))
    print("wrote", a.out, "and", a.report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
