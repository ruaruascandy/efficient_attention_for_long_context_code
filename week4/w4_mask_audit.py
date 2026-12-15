"""Audit the four analyzer mask variants on a few base programs.

    python w4_mask_audit.py --data-dir results/grid_b1/n/original --bases 3 \
        --out results/grid_audit/mask_3bases.json

At the near (window) position the definition tokens are already inside the
64-token window. Therefore the forward-only analyzer mask must be elementwise
equal to ordinary window. The back and first4 toggles are checked for the
expected extra edges, not assumed to be equal.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

import torch

W4 = Path(__file__).resolve().parent
PROJECT = W4.parent
sys.path.insert(0, str(PROJECT / "week3"))
sys.path.insert(0, str(W4))
import w3_core as core  # noqa: E402
import w4_analyzer  # noqa: E402
import w4_masks  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", type=Path, required=True)
    ap.add_argument("--split", default="layout_test")
    ap.add_argument("--bases", type=int, default=3)
    ap.add_argument("--out", type=Path, default=W4 / "results" / "mask_audit.json")
    a = ap.parse_args()

    rows = core.load_split(a.split, a.data_dir)
    base_ids = sorted({r["base_program_id"] for r in rows})[: a.bases]
    rows = [r for r in rows if r["base_program_id"] in base_ids]
    tok = core.load_tokenizer()
    used = defaultdict(int)
    failures = []
    checked_rows = []
    for r in rows:
        prompt = core.build_prompt(tok, r["code"], "completion")
        ids, offsets = core.encode_prompt(tok, prompt)
        n = len(ids)
        gold = core.span_token_positions(offsets, prompt.code_start, r["gold_static_spans"])
        tok_def = sorted({t for ts in gold for t in ts})
        analyzer = w4_analyzer.analyzer_tokens(tok, r, prompt, offsets)
        window = core.mask_window(n, 64)
        fwd = w4_masks.analyzer_mask(n, 64, analyzer, back=False, first4=False)
        back = w4_masks.analyzer_mask(n, 64, analyzer, back=True, first4=False)
        fwd4 = w4_masks.analyzer_mask(n, 64, analyzer, back=False, first4=True)
        back4 = w4_masks.analyzer_mask(n, 64, analyzer, back=True, first4=True)
        rec = {"id": r["id"], "base": r["base_program_id"], "position": r["position"],
               "n": n, "analysis": {}}
        if r["position"] == "window":
            rec["analysis"]["fwd_equals_window"] = bool(torch.equal(fwd, window))
            used["near_rows"] += 1
            if not rec["analysis"]["fwd_equals_window"]:
                failures.append({"id": r["id"], "check": "fwd==window"})
        rec["analysis"]["analyzer_equals_gold"] = (analyzer == tok_def)
        rec["analysis"]["back_equals_local_global"] = bool(
            torch.equal(back, core.mask_local_global(n, 64, analyzer)))
        rec["analysis"]["back_changes"] = int((back != fwd).sum())
        rec["analysis"]["first4_changes"] = int((fwd4 != fwd).sum())
        rec["analysis"]["back4_changes"] = int((back4 != fwd).sum())
        rec["analysis"]["def_tokens"] = len(tok_def)
        # Causality and diagonal for all four analyzer masks.
        causal_bad = False
        diag_bad = False
        for name, m in (("fwd", fwd), ("back", back), ("fwd4", fwd4), ("back4", back4)):
            if bool(torch.triu(m, diagonal=1).any()):
                causal_bad = True
                failures.append({"id": r["id"], "check": f"{name} causal"})
            if not bool(torch.diag(m).all()):
                diag_bad = True
                failures.append({"id": r["id"], "check": f"{name} diagonal"})
        rec["analysis"]["causal"] = not causal_bad
        rec["analysis"]["diagonal"] = not diag_bad
        if not rec["analysis"]["analyzer_equals_gold"]:
            failures.append({"id": r["id"], "check": "analyzer==gold"})
        if not rec["analysis"]["back_equals_local_global"]:
            failures.append({"id": r["id"], "check": "back==analyzer_union"})
        if r["position"] == "window":
            rec["analysis"]["fwd4_equals_first4"] = bool(
                torch.equal(fwd4, core.mask_local_global(n, 64, [0, 1, 2, 3])))
            if not rec["analysis"]["fwd4_equals_first4"]:
                failures.append({"id": r["id"], "check": "fwd4==first4"})
            if rec["analysis"]["back_changes"] == 0:
                failures.append({"id": r["id"], "check": "back changes near"})
        else:
            used["far_rows"] += 1
            rec["analysis"]["fwd_changes_vs_window"] = int((fwd != window).sum())
            if rec["analysis"]["fwd_changes_vs_window"] == 0:
                failures.append({"id": r["id"], "check": "fwd changes far"})
            if rec["analysis"]["back_changes"] == 0:
                failures.append({"id": r["id"], "check": "back changes far"})
        if rec["analysis"]["first4_changes"] == 0:
            failures.append({"id": r["id"], "check": "first4 changes"})
        checked_rows.append(rec)
    result = {"bases": base_ids, "rows": len(rows), "counts": dict(used),
              "rows_detail": checked_rows, "failures": failures, "passed": not failures}
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(result, indent=2))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
