"""End-to-end LCC evaluation of sparse evidence masks (Week-5 workstream A).

For each reviewed LCC row the script:
  1. builds the raw code-completion context and the target line token ids;
  2. selects remote evidence lines with a Week-5 candidate/ranker method;
  3. builds a local-window mask, optionally with first-4 sinks and selected
     remote tokens as forward (or bidirectional) global evidence;
  4. scores the true target line (teacher-forced NLL, token accuracy, exact-line
     teacher-forced accuracy) and, with ``--score generate|both``, greedy-decodes
     the next line for exact match / edit similarity.

The context is never augmented with ``gt`` for selection; annotations are used
only to tag copyable rows and report subsets.  The default tokenizer is the
bundled Qwen tokenizer, matching Week 3/4; pass ``--tokenizer`` to override.

    cd week5
    python w5_lcc_eval.py --model /data/models/Qwen2.5-Coder-3B-Instruct \
        --methods lexical_v2,distance --budgets 64 \
        --variants fwd_first4,fwd --score nll --out results/lcc_eval_demo
"""
from __future__ import annotations

import argparse
import csv
import difflib
import json
import math
import sys
import time
from pathlib import Path

from w5_common import (W4, W5, encode_ids, line_token_positions, read_jsonl,
                       sha256_file, write_json, write_jsonl)
import w5_candidates as W5C
import w5_masks as W5M
import w5_model as M5
import w3_core as core
import lcc_coverage as C


def load_annotations(path: Path) -> dict[int, dict]:
    if not path or not path.exists():
        return {}
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return {int(r["index"]): r for r in csv.DictReader(fh)}


def split_target(tok, context: str, gt: str) -> tuple[list[int], list[int], bool]:
    ctx_ids = encode_ids(tok, context)
    tgt_ids = encode_ids(tok, gt)
    full = encode_ids(tok, context + gt)
    return ctx_ids, tgt_ids, full != ctx_ids + tgt_ids


def selected_condition_rows(row: dict, tok, prep: dict, line_positions: list[list[int]],
                            ranker, methods: list[str], budgets: list[int],
                            variants: list[str], window: int) -> list[dict]:
    out = []
    for method in methods:
        order = W5C.order_for_method(prep, method, ranker)
        for budget in budgets:
            selected, cost = C.select(order, tok, prep["lines"], int(budget))
            selected_tokens = W5C.selected_tokens(line_positions, selected)
            for variant in variants:
                out.append({
                    "condition": "selected",
                    "method": method, "budget": int(budget), "variant": variant,
                    "selected_lines": [int(i) + 1 for i in selected],
                    "selected_cost": int(cost),
                    "selected_tokens": selected_tokens,
                    "mask_label": f"selected_{variant}",
                })
    return out


def mask_for_condition(cond: dict, n: int, device, window: int):
    if cond["condition"] == "baseline":
        return W5M.build_spec_mask(cond["spec"], n, evidence=None, device=device)
    first4 = cond["variant"].endswith("first4")
    back = cond["variant"].startswith("back")
    return W5M.evidence_mask(n, window, cond["selected_tokens"], first4=first4,
                             back=back, device=device)


def generate_line(model, tok, ctx_ids: list[int], cond: dict, window: int,
                  max_new: int, device, gen_max_chars: int = 400) -> tuple[str, str]:
    stop = set(encode_ids(tok, "\n"))
    if getattr(tok, "eos_token_id", None) is not None:
        stop.add(int(tok.eos_token_id))
    gen_ids = M5.greedy_tokens(
        model, ctx_ids,
        lambda n: mask_for_condition(cond, n, device, window),
        max_new, stop, device)
    text = tok.decode(gen_ids, skip_special_tokens=True)
    line = text.split("\n", 1)[0]
    return line, text[:gen_max_chars]


def numeric(x):
    return None if x in ("", None) else float(x)


def mean_of(rows: list[dict], key: str) -> float | None:
    vals = [numeric(r.get(key)) for r in rows]
    vals = [v for v in vals if v is not None]
    return sum(vals) / len(vals) if vals else None


def aggregate_rows(rows: list[dict], group_key) -> list[dict]:
    groups: dict[tuple, list[dict]] = {}
    for r in rows:
        groups.setdefault(group_key(r), []).append(r)
    out = []
    for key, rs in sorted(groups.items(), key=lambda kv: tuple(str(x) for x in kv[0])):
        n = len(rs)
        exact = [numeric(r.get("exact_match")) for r in rs]
        exact = [x for x in exact if x is not None]
        edit = [numeric(r.get("edit_similarity")) for r in rs]
        edit = [x for x in edit if x is not None]
        out.append({
            "group": list(key),
            "n": n,
            "mean_nll": mean_of(rs, "teacher_nll"),
            "mean_ppl": mean_of(rs, "teacher_ppl"),
            "mean_token_acc": mean_of(rs, "teacher_token_acc"),
            "tf_exact_rate": mean_of(rs, "teacher_exact"),
            "exact_match_rate": sum(exact) / len(exact) if exact else None,
            "mean_edit_similarity": sum(edit) / len(edit) if edit else None,
            "mean_selected_cost": mean_of(rs, "selected_cost"),
            "mean_selected_lines": mean_of(rs, "n_selected_lines"),
        })
    return out


def paired_nll(rows: list[dict], baseline_label: str = "baseline:full") -> list[dict]:
    """Paired per-item NLL comparisons (lower is better) vs a baseline."""
    by_item: dict[int, dict[str, dict]] = {}
    for r in rows:
        by_item.setdefault(int(r["index"]), {})[r["condition_label"]] = r
    out = []
    labels = sorted({r["condition_label"] for r in rows if r["condition_label"] != baseline_label})
    for label in labels:
        pairs = []
        for idx, d in by_item.items():
            if label in d and baseline_label in d:
                a, b = numeric(d[label].get("teacher_nll")), numeric(d[baseline_label].get("teacher_nll"))
                if a is not None and b is not None:
                    pairs.append((a, b))
        if not pairs:
            continue
        wins = sum(1 for a, b in pairs if a < b)
        losses = sum(1 for a, b in pairs if a > b)
        ties = len(pairs) - wins - losses
        out.append({
            "condition": label, "baseline": baseline_label, "n": len(pairs),
            "mean_nll_condition": sum(a for a, _ in pairs) / len(pairs),
            "mean_nll_baseline": sum(b for _, b in pairs) / len(pairs),
            "mean_delta": sum(a - b for a, b in pairs) / len(pairs),
            "nll_wins": wins, "nll_losses": losses, "nll_ties": ties,
            "p_mcnemar": core.mcnemar_exact(wins, losses),
        })
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--adapter", default="")
    ap.add_argument("--sample", type=Path,
                    default=W4 / "results" / "lcc_sample_30" / "sample.jsonl")
    ap.add_argument("--annotations", type=Path,
                    default=W4 / "annotations" / "lcc" / "LCC_Sample_Verification_ZH.csv")
    ap.add_argument("--tokenizer", default="bundled",
                    help="'bundled' (Qwen) or a tokenizer/model path")
    ap.add_argument("--methods", default="lexical_v2,distance")
    ap.add_argument("--budgets", type=int, nargs="+", default=[64])
    ap.add_argument("--variants", nargs="+", default=["fwd_first4", "fwd"],
                    choices=["fwd_first4", "fwd", "back_first4", "back"])
    ap.add_argument("--window", type=int, default=64)
    ap.add_argument("--local-tokens", type=int, default=64)
    ap.add_argument("--ranker", type=Path, default=W5 / "results" / "lcc_ranker_w5.json")
    ap.add_argument("--no-baselines", action="store_true")
    ap.add_argument("--score", default="nll", choices=["nll", "generate", "both"])
    ap.add_argument("--gen-max-tokens", type=int, default=64)
    ap.add_argument("--max-tokens", type=int, default=12288,
                    help="skip rows whose context+target exceeds this; 0 disables")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--indices", type=int, nargs="+", default=None)
    ap.add_argument("--dtype", default="bfloat16",
                    choices=["bfloat16", "float16", "float32"])
    ap.add_argument("--attn", default="sdpa", choices=["sdpa", "eager"])
    ap.add_argument("--trust-remote-code", action="store_true")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()

    methods = [m.strip() for m in a.methods.split(",") if m.strip()]
    if "learned" in methods and not a.ranker.exists():
        raise SystemExit(f"learned method needs ranker JSON: {a.ranker}")
    ranker = W5C.load_ranker(a.ranker) if "learned" in methods else None
    tok = M5.load_tokenizer(a.model, a.tokenizer, a.trust_remote_code)
    rows_all = read_jsonl(a.sample)
    annotations = load_annotations(a.annotations)
    if a.indices:
        rows_all = [r for r in rows_all if int(r["index"]) in set(a.indices)]
    rows = []
    skipped = []
    for r in rows_all:
        idx = int(r["index"])
        verdict = annotations.get(idx)
        lines = r["context"].splitlines()
        local = C.local_window(tok, lines, a.local_tokens)
        evidence = [i - 1 for i in C.parse_evidence(verdict.get("evidence_lines", ""))
                    if 1 <= i <= len(lines)] if verdict else []
        remote_evidence = [i for i in evidence if i not in local]
        if verdict:
            r = {**r, "copyable": verdict.get("verdict_copyable", "").strip().lower() == "yes",
                 "evidence_lines": [i + 1 for i in evidence],
                 "has_remote_evidence": bool(remote_evidence)}
        else:
            r = {**r, "copyable": None, "evidence_lines": [], "has_remote_evidence": None}
        ctx_ids, tgt_ids, boundary_mismatch = split_target(tok, r["context"], r["gt"])
        if not ctx_ids or not tgt_ids:
            skipped.append({"index": idx, "reason": "empty_context_or_target"})
            continue
        if boundary_mismatch:
            skipped.append({"index": idx, "reason": "tokenization_boundary_mismatch"})
            continue
        if a.max_tokens and len(ctx_ids) + len(tgt_ids) > a.max_tokens:
            skipped.append({"index": idx,
                            "reason": f"tokens>{a.max_tokens} ({len(ctx_ids) + len(tgt_ids)})"})
            continue
        rows.append((r, ctx_ids, tgt_ids))
    if a.limit:
        rows = rows[:a.limit]
    if not rows:
        raise SystemExit("no rows selected")
    print(f"selected {len(rows)} rows; skipped {len(skipped)}", flush=True)

    model, device, layers = M5.load_model(
        a.model, dtype=a.dtype, attn=a.attn, adapter=a.adapter,
        trust_remote_code=a.trust_remote_code)
    import torch
    out = a.out
    out.mkdir(parents=True, exist_ok=True)

    per_item = []
    t0 = time.time()
    with torch.inference_mode():
        for row_no, (r, ctx_ids, tgt_ids) in enumerate(rows, 1):
            idx = int(r["index"])
            lines = r["context"].splitlines()
            prep = W5C.prepare_context(tok, r["context"], a.local_tokens)
            line_positions = line_token_positions(tok, r["context"])
            conditions = []
            if not a.no_baselines:
                conditions.append({"condition": "baseline", "spec": "full",
                                   "method": "baseline", "budget": None, "variant": "",
                                   "selected_lines": [], "selected_cost": 0,
                                   "selected_tokens": [], "mask_label": "full"})
                conditions.append({"condition": "baseline", "spec": f"window={a.window}",
                                   "method": "baseline", "budget": None, "variant": "",
                                   "selected_lines": [], "selected_cost": 0,
                                   "selected_tokens": [],
                                   "mask_label": f"window={a.window}"})
                conditions.append({"condition": "baseline",
                                   "spec": f"local_global={a.window}:first:4",
                                   "method": "baseline", "budget": None, "variant": "",
                                   "selected_lines": [], "selected_cost": 0,
                                   "selected_tokens": [],
                                   "mask_label": f"local_global={a.window}:first:4"})
            conditions += selected_condition_rows(r, tok, prep, line_positions, ranker,
                                                  methods, a.budgets, a.variants, a.window)
            for cond in conditions:
                label = (f"baseline:{cond['mask_label']}" if cond["condition"] == "baseline"
                         else f"{cond['method']}|b{cond['budget']}|{cond['variant']}")
                n = len(ctx_ids) + len(tgt_ids)
                full_ids = ctx_ids + tgt_ids
                mask = mask_for_condition(cond, n, device, a.window)
                t1 = time.time()
                row = {
                    "index": idx, "condition": cond["condition"],
                    "condition_label": label, "mask": cond["mask_label"],
                    "method": cond["method"], "budget": cond["budget"],
                    "variant": cond["variant"], "window": a.window,
                    "n_ctx_tokens": len(ctx_ids), "n_target_tokens": len(tgt_ids),
                    "n_tokens": n,
                    "n_selected_lines": len(cond["selected_lines"]),
                    "selected_lines": ";".join(str(x) for x in cond["selected_lines"]),
                    "selected_cost": int(cond["selected_cost"]),
                    "n_selected_tokens": len(cond["selected_tokens"]),
                    "n_local_lines": len(prep["local_lines"]),
                    "n_candidates": len(prep["candidates"]),
                    "copyable": r.get("copyable"),
                    "has_remote_evidence": r.get("has_remote_evidence"),
                    "teacher_nll": "", "teacher_ppl": "", "teacher_token_acc": "",
                    "teacher_exact": "",
                    "pred_text": "", "exact_match": "", "edit_similarity": "",
                }
                nlls = preds = None
                if a.score in ("nll", "both"):
                    nlls, preds = M5.token_nll(model, full_ids, mask, len(ctx_ids),
                                               tgt_ids, device)
                    mean_nll = sum(nlls) / len(nlls)
                    row["teacher_nll"] = mean_nll
                    row["teacher_ppl"] = math.exp(min(mean_nll, 50.0))
                    row["teacher_token_acc"] = sum(1 for p, g in zip(preds, tgt_ids) if p == g) / len(tgt_ids)
                    row["teacher_exact"] = int(all(p == g for p, g in zip(preds, tgt_ids)))
                if a.score in ("generate", "both"):
                    pred_line, pred_raw = generate_line(model, tok, ctx_ids, cond, a.window,
                                                        a.gen_max_tokens, device)
                    gt_line = r["gt"].rstrip("\n")
                    row["pred_text"] = pred_raw
                    row["exact_match"] = int(pred_line == gt_line)
                    row["edit_similarity"] = difflib.SequenceMatcher(
                        None, pred_line, gt_line).ratio()
                row["seconds"] = round(time.time() - t1, 3)
                per_item.append(row)
            print(f"  {row_no}/{len(rows)} index={idx} ({time.time() - t0:.0f}s)", flush=True)

    fields = list(per_item[0].keys()) if per_item else []
    with (out / "per_item.csv").open("w", newline="", encoding="utf-8") as fh:
        wr = csv.DictWriter(fh, fieldnames=fields)
        wr.writeheader()
        wr.writerows(per_item)
    groups = aggregate_rows(
        per_item, lambda r: (r["mask"], r["method"], r["budget"], r["variant"]))
    summary = {
        "sample": str(a.sample), "annotations": str(a.annotations),
        "model": a.model, "adapter": a.adapter, "tokenizer": a.tokenizer,
        "methods": methods, "budgets": a.budgets, "variants": a.variants,
        "window": a.window, "local_tokens": a.local_tokens, "score": a.score,
        "max_tokens": a.max_tokens, "instances": len(rows), "skipped": skipped,
        "seconds": round(time.time() - t0, 1), "layers": layers,
        "device": str(device), "conditions": groups,
        "paired_nll_vs_full": paired_nll(per_item),
    }
    write_json(out / "metrics.json", summary)
    with (out / "summary.csv").open("w", newline="", encoding="utf-8") as fh:
        flat = []
        for g in groups:
            flat.append({"mask": g["group"][0], "method": g["group"][1],
                         "budget": g["group"][2], "variant": g["group"][3],
                         **{k: v for k, v in g.items() if k != "group"}})
        if flat:
            wr = csv.DictWriter(fh, fieldnames=list(flat[0].keys()))
            wr.writeheader()
            wr.writerows(flat)
    print("wrote", out)
    print(json.dumps({k: summary[k] for k in ("instances", "seconds", "skipped")}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
