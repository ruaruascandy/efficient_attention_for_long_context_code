"""Acceptance audit for the four-layout data.

Checks, per base program:
  - semantics: the interpreter gives the same answer across all four positions;
  - twins: codes differ in one digit and answers differ;
  - input: full prompt token count is identical across positions; actual distance saved;
  - window: all definition tokens are inside the final 64-token window;
  - remote: no definition token is directly visible in the final 64-token window;
  - analyzer: spans and token sets equal the moved gold definition.

    python w4_layout_audit.py --data-dir data_layout_dev --split layout_dev --out results/layout_audit_dev.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

W4 = Path(__file__).resolve().parent
PROJECT = W4.parent
sys.path.insert(0, str(PROJECT / "week3"))
sys.path.insert(0, str(W4))
import w3_core as core  # noqa: E402
import w4_analyzer  # noqa: E402

POSITIONS = ("window", "450", "1646", "4051")


def gold_tokens(tok, prompt, offsets, spans):
    return sorted({t for ts in core.span_token_positions(offsets, prompt.code_start, spans) for t in ts})


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", type=Path, required=True)
    ap.add_argument("--split", default="layout_test")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()

    tok = core.load_tokenizer()
    rows = [json.loads(l) for l in (a.data_dir / f"{a.split}.jsonl").read_text(encoding="utf-8").splitlines()]
    report = {"n_rows": len(rows), "failures": [], "by_base": {}, "passed": True}
    by_base = {}
    for r in rows:
        by_base.setdefault((r["base_program_id"], r["variant"], r["twin"]), {})[r["position"]] = r

    token_equal = semantics_ok = window_direct = remote_no_direct = analyzer_ok = 0
    n_bases = 0
    for (base, variant, twin), positions in by_base.items():
        n_bases += 1
        if set(positions) != set(POSITIONS):
            report["failures"].append({"base": base, "variant": variant, "twin": twin,
                                       "error": f"positions {sorted(positions)}"})
            continue
        lengths = {positions[p]["n_tokens"] for p in POSITIONS}
        if len(lengths) == 1:
            token_equal += 1
        else:
            report["failures"].append({"base": base, "variant": variant, "twin": twin,
                                       "error": f"token lengths {sorted(lengths)}"})
        answers = set()
        for p in POSITIONS:
            r = positions[p]
            try:
                ns = {}
                exec(r["code"], ns)  # noqa: S102 - generated arithmetic only
                got = int(ns["result"])
            except Exception as exc:  # noqa: BLE001
                report["failures"].append({"id": r["id"], "error": f"exec {type(exc).__name__}: {exc}"})
                continue
            if got != int(r["answer"]):
                report["failures"].append({"id": r["id"], "error": f"answer {got} != {r['answer']}"})
            answers.add(got)
            prompt = core.build_prompt(tok, r["code"], "completion")
            ids, offsets = core.encode_prompt(tok, prompt)
            n = len(ids)
            gt = gold_tokens(tok, prompt, offsets, r["gold_static_spans"])
            gap = n - 1 - min(gt)
            if gap != int(r["distance_tokens"]):
                report["failures"].append({"id": r["id"], "error": f"distance {gap} != {r['distance_tokens']}"})
            if p == "window":
                if min(gt) >= n - 64:
                    window_direct += 1
                else:
                    report["failures"].append({"id": r["id"], "error": "window definition not direct"})
            else:
                if max(gt) < n - 64:
                    remote_no_direct += 1
                else:
                    report["failures"].append({"id": r["id"], "error": "remote definition directly visible"})
            try:
                aud = w4_analyzer.analyzer_audit(r["code"], r["gold_static_spans"])
                spans = aud["spans"]
                gold = [(int(x), int(y)) for x, y in r["gold_static_spans"]]
                at = {t for s, e in spans for t in gold_tokens(tok, prompt, offsets, [(s, e)])}
                if spans == gold and at == set(gt):
                    analyzer_ok += 1
                else:
                    report["failures"].append({"id": r["id"],
                                               "error": f"analyzer spans {spans} gold {gold}"})
            except Exception as exc:  # noqa: BLE001
                report["failures"].append({"id": r["id"], "error": f"analyzer {type(exc).__name__}: {exc}"})
        if len(answers) == 1:
            semantics_ok += 1
        else:
            report["failures"].append({"base": base, "variant": variant, "twin": twin,
                                       "error": f"answers across positions {sorted(answers)}"})
        # twin check against twin 0/1
    by_pair = {}
    for r in rows:
        by_pair.setdefault((r["base_program_id"], r["variant"], r["position"]), []).append(r)
    one_digit = answer_differ = 0
    for key, rs in by_pair.items():
        if len(rs) != 2:
            report["failures"].append({"key": key, "error": f"twins {len(rs)}"})
            continue
        r0, r1 = sorted(rs, key=lambda x: x["twin"])
        diff = [k for k, (x, y) in enumerate(zip(r0["code"], r1["code"])) if x != y]
        if len(diff) == 1 and r0["code"][diff[0]].isdigit() and r1["code"][diff[0]].isdigit():
            one_digit += 1
        else:
            report["failures"].append({"key": key, "error": f"twin diff {len(diff)}"})
        if r0["answer"] != r1["answer"]:
            answer_differ += 1
        else:
            report["failures"].append({"key": key, "error": "twin answers equal"})

    report["summary"] = {
        "base_variant_twin_groups": n_bases,
        "token_length_equal": token_equal,
        "semantics_ok": semantics_ok,
        "window_direct": window_direct,
        "remote_no_direct": remote_no_direct,
        "analyzer_ok": analyzer_ok,
        "twin_one_digit": one_digit,
        "twin_answer_differ": answer_differ,
    }
    report["passed"] = not report["failures"]
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report["summary"], indent=2))
    print("failures", len(report["failures"]), "passed", report["passed"])
    print("wrote", a.out)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
