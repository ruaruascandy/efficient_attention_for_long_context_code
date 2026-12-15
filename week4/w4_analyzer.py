"""Analyzer-selected evidence spans (the deployable replacement for gold spans).

The Week-2 analyzer reads source only: it parses the program, builds the
dependency graph of the final assignment, and returns character spans. For the
Week-4 programs the evidence the mask must expose is the definition (the deepest
node of the dependency cone), so analyzer_union uses those spans instead of the
gold annotations and otherwise keeps the gold_union mask rule.

    python w4_analyzer.py --out results/analyzer_union_check.json

The check compares analyzer spans with gold_static_spans on every instance:
character spans and token sets must match; mismatches are listed by id.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

W4 = Path(__file__).resolve().parent
PROJECT = W4.parent
sys.path.insert(0, str(PROJECT / "week2" / "selection"))
sys.path.insert(0, str(PROJECT / "week3"))
import week2_mvp as w2  # noqa: E402
import w3_core as core  # noqa: E402


def analyzer_audit(code: str, gold_spans) -> dict:
    """Analyzer spans plus the candidate-set checks reported by the audit."""
    a = w2.analyze(code)
    if not a.distances:
        raise ValueError("empty dependency cone")
    gold = [(int(s), int(e)) for s, e in gold_spans]
    gold_nodes = [n for n, node in a.nodes.items()
                  if (int(node.start), int(node.end)) in gold]
    if not gold_nodes:
        raise ValueError("gold span does not match any analyzer node")
    cone = set(a.distances)
    maxd = max(a.distances.values())
    in_cone = all(n in cone for n in gold_nodes)
    deepest = all(a.distances.get(n) == maxd for n in gold_nodes)
    unique = len(gold_nodes) == 1
    cone_blocks = set().union(*(a.node_blocks[n] for n in cone)) if cone else set()
    gold_blocks = set().union(*(a.node_blocks[n] for n in gold_nodes))
    block_subset = gold_blocks <= cone_blocks
    leaves = [n for n in a.distances
              if a.distances[n] == maxd
              and a.nodes[n].kind == "assign"
              and not a.nodes[n].deps]
    if not leaves:
        leaves = [n for n in a.distances if a.distances[n] == maxd]
    spans = sorted((int(a.nodes[n].start), int(a.nodes[n].end)) for n in leaves)
    return {"spans": spans, "in_cone": in_cone, "deepest": deepest,
            "unique": unique, "block_subset": block_subset}


def analyzer_spans(code: str) -> list[tuple[int, int]]:
    """Deepest nodes of the dependency cone (the definitions the target uses)."""
    return _deepest_spans(code)


def _deepest_spans(code: str) -> list[tuple[int, int]]:
    a = w2.analyze(code)
    if not a.distances:
        raise ValueError("empty dependency cone")
    maxd = max(a.distances.values())
    leaves = [n for n in a.distances
              if a.distances[n] == maxd
              and a.nodes[n].kind == "assign"
              and not a.nodes[n].deps]
    if not leaves:
        leaves = [n for n in a.distances if a.distances[n] == maxd]
    return sorted((int(a.nodes[n].start), int(a.nodes[n].end)) for n in leaves)


def analyzer_tokens(tok, row: dict, prompt, offsets) -> list[int]:
    spans = analyzer_spans(row["code"])
    hits = core.span_token_positions(offsets, prompt.code_start, spans)
    return sorted({t for ts in hits for t in ts})


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", type=Path, default=W4 / "data")
    ap.add_argument("--splits", nargs="+", default=["paired_train", "paired_test"])
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()

    tok = core.load_tokenizer()
    report = {"analyzer": "week2_mvp.analyze; deepest dependency-cone leaves",
              "splits": {}, "passed": True}
    for split in a.splits:
        rows = core.load_split(split, a.data_dir)
        n = failures = span_exact = token_equal = 0
        in_cone = deepest = unique = block_subset = 0
        mismatches = []
        for row in rows:
            n += 1
            try:
                audit = analyzer_audit(row["code"], row["gold_static_spans"])
            except Exception as exc:  # noqa: BLE001 - report, do not abort the audit
                failures += 1
                if len(mismatches) < 10:
                    mismatches.append({"id": row["id"], "error": f"{type(exc).__name__}: {exc}"})
                continue
            spans = audit["spans"]
            gold = [(int(x), int(y)) for x, y in row["gold_static_spans"]]
            if spans == gold:
                span_exact += 1
            in_cone += int(audit["in_cone"])
            deepest += int(audit["deepest"])
            unique += int(audit["unique"])
            block_subset += int(audit["block_subset"])
            prompt = core.build_prompt(tok, row["code"], "completion")
            _, offsets = core.encode_prompt(tok, prompt)
            def toks(sp):
                out = set()
                for s, e in sp:
                    out |= {t for ts in core.span_token_positions(offsets, prompt.code_start,
                                                                   [(s, e)]) for t in ts}
                return out
            if toks(spans) == toks(gold):
                token_equal += 1
            elif len(mismatches) < 10:
                mismatches.append({"id": row["id"], "analyzer": spans, "gold": gold})
        passed = (failures == 0 and span_exact == n and token_equal == n
                  and in_cone == n and deepest == n and unique == n and block_subset == n)
        report["splits"][split] = {"n": n, "failures": failures,
                                   "in_cone": in_cone, "deepest": deepest,
                                   "unique_gold_node": unique,
                                   "block_subset": block_subset,
                                   "span_exact": span_exact,
                                   "token_equal": token_equal,
                                   "mismatches": mismatches}
        report["passed"] = report["passed"] and passed
        print(f"{split}: n={n} failures={failures} in_cone={in_cone} "
              f"deepest={deepest} unique={unique} block_subset={block_subset} "
              f"span_exact={span_exact} token_equal={token_equal} pass={passed}")

    a.out.parent.mkdir(parents=True, exist_ok=True)
    with a.out.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(report, indent=2) + "\n")
    print("wrote", a.out, "passed", report["passed"])
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
