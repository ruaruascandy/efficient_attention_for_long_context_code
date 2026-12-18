"""Corrected v2 LCC evaluation of sparse evidence masks (Week-5 workstream A).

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
This v2 entrypoint uses the fixed completion prefix, actual remote-token
positions in [4, cut), 31 matched conditions, and corrected PPL aggregation
(mean NLL, macro PPL, corpus PPL, legacy item-PPL).  The old
``w5_lcc_eval.py`` is retained only to reproduce the pre-correction diagnostic
results.

    cd week5
    python w5_lcc_eval_v2.py --model /data/models/Qwen2.5-Coder-3B-Instruct \
        --methods lexical_v2,distance,learned --budgets 64 128 \
        --variants fwd_first4 fwd --score nll --out results/lcc_v2_demo
"""
from __future__ import annotations

import argparse
import csv
import difflib
import hashlib
import json
import math
import re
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
from w5_reaggregate import score_summary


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


def remote_map(tok, context, ctx_len, width):
    """Eligible remote token positions per line under the v2 fixed prefix.

    [0, 4) is reserved, [4, cut) is selectable and [cut, ctx_len) is the
    locally visible code.  Positions are in the full context encoding.
    """
    cut = max(0, ctx_len - width)
    positions = line_token_positions(tok, context)
    return [[t for t in line if 4 <= t < cut] for line in positions]


def selected_condition_rows(prep: dict, line_positions: list[list[int]],
                            ranker, methods: list[str], budgets: list[int],
                            variants: list[str]) -> list[dict]:
    out = []
    for method in methods:
        order = W5C.order_for_method(prep, method, ranker)
        for budget in budgets:
            selected, selected_tokens = W5C.select_by_token_positions(
                order, line_positions, int(budget))
            for variant in variants:
                out.append({
                    "condition": "selected",
                    "method": method, "budget": int(budget), "variant": variant,
                    "selected_lines": [int(i) + 1 for i in selected],
                    "selected_cost": int(len(selected_tokens)),
                    "selected_tokens": selected_tokens,
                    "mask_label": f"selected_{variant}",
                })
    return out


def conditions_v2(prep, remote, ctx_len, r, ranker, methods, budgets,
                  variants, width=64, seeds=(11, 29, 47), annotated=True):
    """Build the corrected LCC protocol for one row.

    Annotated rows get the 31-condition protocol including ``oracle_lines``.
    Unannotated rows (e.g. the independent Test 200 split) use the 29
    annotation-free conditions: baselines, pinned, selectors, recent and
    random matched controls.
    """
    import random

    if width != 64 or "distance" not in methods or "fwd_first4" not in variants:
        raise ValueError("v2 requires width=64, distance and fwd_first4")
    if annotated and r.get("evidence_lines") is None:
        raise ValueError("missing reviewed evidence")
    conds = []

    def baseline(spec):
        conds.append(dict(condition="baseline", spec=spec, method="baseline",
                          budget=None, variant="", selected_lines=[],
                          selected_cost=0, selected_tokens=[], mask_label=spec,
                          pin=False))

    def extra(name, budget, tokens, lines=(), sink=True):
        ts = sorted(set(tokens))
        conds.append(dict(condition="selected", method=name, budget=budget,
                          variant="fwd_first4" if sink else "fwd",
                          selected_lines=list(lines), selected_cost=len(ts),
                          selected_tokens=ts, mask_label=name, pin=True))

    baseline("full")
    for w in (64, 128, 192):
        baseline(f"window={w}")
        baseline(f"local_global={w}:first:4")
    extra("pinned64", 0, [], sink=False)
    extra("pinned64_first4", 0, [])
    # selected_condition_rows returns selected masks for all methods/budgets/variants.
    selected = selected_condition_rows(prep, remote, ranker, methods,
                                       budgets, variants)
    for c in selected:
        c["pin"] = True
    conds.extend(selected)
    pool = list(range(4, max(0, ctx_len - width)))
    allowed = set(pool)
    gold = []
    if annotated:
        gold = sorted({int(j) - 1 for j in r["evidence_lines"]}, reverse=True)
        if any(i < 0 or i >= len(remote) for i in gold):
            raise ValueError("bad annotation line number")
    for b in budgets:
        ref = next(c for c in selected if c["method"] == "distance"
                   and c["budget"] == b and c["variant"] == "fwd_first4")
        k = ref["selected_cost"]
        if not 0 <= k <= min(b, len(pool)):
            raise ValueError("invalid matched cost")
        extra("recent_match", b, pool[-k:] if k else [])
        for seed in seeds:
            rng = random.Random(f"w5v2-{r['index']}-{b}-{seed}")
            extra(f"random_match_s{seed}", b, rng.sample(pool, k))
        if annotated:
            chosen, tokens = W5C.select_by_token_positions(
                [i for i in gold if remote[i]], remote, b)
            extra("oracle_lines", b, tokens, [i + 1 for i in chosen])
    for c in conds:
        ts = c["selected_tokens"]
        if not set(ts) <= allowed or len(set(ts)) != c["selected_cost"]:
            raise ValueError("invalid remote positions")
    return conds


def condition_label(cond: dict) -> str:
    if cond["condition"] == "baseline":
        return f"baseline:{cond['mask_label']}"
    return f"{cond['method']}|b{cond['budget']}|{cond['variant']}"


def _duplicate_sample_errors(rows: list[dict]) -> list[str]:
    """Reject duplicate indices or contexts before spending GPU time."""
    by_idx = {}
    by_ctx = {}
    by_norm = {}
    errors = []
    for row in rows:
        idx = int(row["index"])
        ctx = row["context"]
        norm = "\n".join(line.rstrip() for line in ctx.splitlines())
        if idx in by_idx:
            errors.append(f"duplicate index {idx}")
        by_idx[idx] = 1
        h = hashlib.sha256(ctx.encode("utf-8")).hexdigest()
        n = hashlib.sha256(norm.encode("utf-8")).hexdigest()
        if h in by_ctx:
            errors.append(f"duplicate context index {idx} (same as {by_ctx[h]})")
        by_ctx[h] = idx
        if n in by_norm:
            errors.append(f"duplicate normalised context index {idx} (same as {by_norm[n]})")
        by_norm[n] = idx
    return errors


def _base_mask_for_condition(cond: dict, n: int, device, window: int):
    if cond["condition"] == "baseline":
        return W5M.build_spec_mask(cond["spec"], n, evidence=None, device=device)
    first4 = cond["variant"].endswith("first4")
    back = cond["variant"].startswith("back")
    return W5M.evidence_mask(n, window, cond["selected_tokens"], first4=first4,
                             back=back, device=device)


def mask_for_condition(cond: dict, n: int, device, window: int, ctx_len: int):
    m = _base_mask_for_condition(cond, n, device, window)
    if cond.get("pin", False):
        W5M.pin_context(m, ctx_len, window)
    return m


def condition_window(cond: dict, default_width: int):
    """Width actually used by a condition (Full has no finite width)."""
    if cond.get("condition") != "baseline":
        return default_width
    spec = str(cond.get("spec", ""))
    if spec == "full" or "=" not in spec:
        return ""
    return int(spec.split("=", 1)[1].split(":", 1)[0])


def generate_line(model, tok, ctx_ids: list[int], cond: dict, window: int,
                  max_new: int, device, gen_max_chars: int = 400) -> tuple[str, str]:
    stop = set(encode_ids(tok, "\n"))
    if getattr(tok, "eos_token_id", None) is not None:
        stop.add(int(tok.eos_token_id))
    gen_ids = M5.greedy_tokens(
        model, ctx_ids,
        lambda n: mask_for_condition(cond, n, device, window, len(ctx_ids)),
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
        has_nll = all(numeric(r.get("teacher_nll")) is not None for r in rs)
        if has_nll:
            stats = score_summary(rs)
        else:
            stats = {
                "n": n, "target_tokens": None, "mean_nll": None,
                "macro_ppl": None, "corpus_ppl": None,
                "mean_token_acc": None, "tf_exact_rate": None,
                "mean_item_ppl_legacy": None,
            }
        out.append({
            "group": list(key),
            **stats,
            "exact_match_rate": sum(exact) / len(exact) if exact else None,
            "mean_edit_similarity": sum(edit) / len(edit) if edit else None,
            "mean_selected_cost": mean_of(rs, "selected_cost"),
            "mean_selected_lines": mean_of(rs, "n_selected_lines"),
            "mean_connections": mean_of(rs, "connections"),
            "mean_readout_connections": mean_of(rs, "readout_connections"),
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
            "p_sign_raw": core.mcnemar_exact(wins, losses),
        })
    return out


def write_summary_csv(out: Path, groups: list[dict]) -> None:
    with (out / "summary.csv").open("w", newline="", encoding="utf-8") as fh:
        flat = []
        for g in groups:
            flat.append({"mask": g["group"][0], "method": g["group"][1],
                         "budget": g["group"][2], "variant": g["group"][3],
                         **{k: v for k, v in g.items() if k != "group"}})
        if not flat:
            return
        fields = []
        for row in flat:
            for key in row:
                if key not in fields:
                    fields.append(key)
        wr = csv.DictWriter(fh, fieldnames=fields)
        wr.writeheader()
        wr.writerows(flat)


def finalize_from_per_item(a, methods: list[str]) -> int:
    """Rebuild metrics.json and summary.csv from an existing per_item.csv.

    This is used to salvage an expensive completed evaluation when writing
    metrics failed after per_item.csv had already been written.  No model or
    tokenizer is loaded and no per-item result is changed.
    """
    if a.out is None:
        raise SystemExit("--out is required with --finalize-only")
    per_path = a.out / "per_item.csv"
    if not per_path.exists():
        raise SystemExit(f"cannot finalize: missing {per_path}")
    with per_path.open(encoding="utf-8", newline="") as fh:
        per_item = list(csv.DictReader(fh))
    if not per_item:
        raise SystemExit(f"cannot finalize: empty {per_path}")
    groups = aggregate_rows(
        per_item, lambda r: (r["mask"], r["method"], r["budget"], r["variant"]))
    ann_by_index = {}
    for row in per_item:
        idx = int(row["index"])
        if idx not in ann_by_index:
            ann_by_index[idx] = str(row.get("annotated", "")).strip().lower() in (
                "true", "1", "yes")
    instances = len(ann_by_index)
    n_annotated = sum(1 for v in ann_by_index.values() if v)
    n_unannotated = instances - n_annotated
    condition_labels = sorted({r["condition_label"] for r in per_item})
    summary = {
        "protocol_version": "week5_v2",
        "protocol_variant": ("unannotated" if n_annotated == 0 else
                             "annotated" if n_unannotated == 0 else
                             "mixed_optional"),
        "finalized_from_per_item": True,
        "sample": str(a.sample),
        "annotations": None if a.no_annotations else str(a.annotations),
        "sample_sha256": sha256_file(a.sample) if a.sample.exists() else None,
        "annotations_sha256": (sha256_file(a.annotations)
                               if not a.no_annotations and a.annotations.exists() else None),
        "ranker": str(a.ranker) if "learned" in methods else None,
        "ranker_sha256": (sha256_file(a.ranker)
                          if "learned" in methods and a.ranker.exists() else None),
        "ranker_version": (a.ranker.name if "learned" in methods else None),
        "model": a.model, "adapter": a.adapter, "tokenizer": a.tokenizer,
        "dtype": a.dtype, "attn": a.attn, "command": " ".join(
            [Path(sys.executable).name] + sys.argv),
        "candidate_protocol": "fixed_prefix_remote_positions_[4,cut)",
        "random_seeds": a.random_seeds,
        "methods": methods, "budgets": a.budgets, "variants": a.variants,
        "window": a.window, "local_tokens": a.local_tokens, "score": a.score,
        "max_tokens": a.max_tokens, "instances": instances,
        "n_annotated": n_annotated, "n_unannotated": n_unannotated,
        "require_annotations": a.require_annotations,
        "condition_include": a.condition_include,
        "condition_exclude": a.condition_exclude,
        "condition_labels": condition_labels,
        "skipped": [],
        "skipped_note": ("skipped list was not persisted before the original "
                         "metrics write failed; preflight enforces skipped==0"),
        "seconds": round(sum(float(r.get("seconds") or 0) for r in per_item), 1),
        "layers": None, "device": None,
        "conditions": groups,
        "paired_nll_vs_full": paired_nll(per_item),
    }
    write_json(a.out / "metrics.json", summary)
    write_summary_csv(a.out, groups)
    print(f"finalized {a.out} from {len(per_item)} per-item rows; "
          f"instances={instances}, conditions={len(condition_labels)}")
    print(json.dumps({k: summary[k] for k in
                      ("instances", "seconds", "skipped")}, indent=2))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--adapter", default="")
    ap.add_argument("--sample", type=Path,
                    default=W4 / "results" / "lcc_sample_30" / "sample.jsonl")
    ap.add_argument("--annotations", type=Path,
                    default=W4 / "annotations" / "lcc" / "LCC_Sample_Verification_ZH.csv")
    ap.add_argument("--no-annotations", action="store_true",
                    help="evaluate unannotated rows (e.g. Test 200); oracle conditions are omitted")
    ap.add_argument("--require-annotations", action="store_true",
                    help="skip/error when any selected row has no annotation")
    ap.add_argument("--tokenizer", default="bundled",
                    help="'bundled' (Qwen) or a tokenizer/model path")
    ap.add_argument("--methods", default="lexical_v2,distance,learned")
    ap.add_argument("--budgets", type=int, nargs="+", default=[64, 128])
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
    ap.add_argument("--condition-include", action="append", default=[],
                    help="regex matched against condition_label (repeatable)")
    ap.add_argument("--condition-exclude", action="append", default=[],
                    help="regex excluded against condition_label (repeatable)")
    ap.add_argument("--dtype", default="bfloat16",
                    choices=["bfloat16", "float16", "float32"])
    ap.add_argument("--attn", default="sdpa", choices=["sdpa", "eager"])
    ap.add_argument("--trust-remote-code", action="store_true")
    ap.add_argument("--random-seeds", type=int, nargs="+", default=[11, 29, 47],
                    help="seeds for matched random controls")
    ap.add_argument("--preflight-only", action="store_true",
                    help="validate rows/annotations/conditions on CPU and exit before loading the model")
    ap.add_argument("--preflight-out", type=Path, default=None,
                    help="optional JSON output for --preflight-only")
    ap.add_argument("--finalize-only", action="store_true",
                    help="rebuild metrics.json/summary.csv from an existing per_item.csv; no model load")
    ap.add_argument("--out", type=Path, default=None)
    a = ap.parse_args()

    methods = [m.strip() for m in a.methods.split(",") if m.strip()]
    include_patterns = [re.compile(p) for p in a.condition_include]
    exclude_patterns = [re.compile(p) for p in a.condition_exclude]
    if a.no_baselines:
        raise SystemExit("--no-baselines is not supported by w5_lcc_eval_v2.py")
    if not (a.window == a.local_tokens == 64):
        raise SystemExit("w5_lcc_eval_v2.py requires --window 64 and --local-tokens 64")
    if "distance" not in methods or "fwd_first4" not in a.variants:
        raise SystemExit("w5_lcc_eval_v2.py requires methods including distance "
                         "and variants including fwd_first4")
    if a.preflight_only and a.finalize_only:
        raise SystemExit("--preflight-only and --finalize-only are mutually exclusive")
    if a.finalize_only:
        return finalize_from_per_item(a, methods)
    if "learned" in methods and not a.ranker.exists():
        raise SystemExit(f"learned method needs ranker JSON: {a.ranker}")
    if not a.preflight_only and a.out is None:
        raise SystemExit("--out is required unless --preflight-only is used")
    if not a.random_seeds:
        raise SystemExit("--random-seeds must not be empty")
    ranker = W5C.load_ranker(a.ranker) if "learned" in methods else None
    tok = M5.load_tokenizer(a.model, a.tokenizer, a.trust_remote_code)
    rows_all = read_jsonl(a.sample)
    duplicate_errors = _duplicate_sample_errors(rows_all)
    if duplicate_errors:
        raise SystemExit("duplicate sample rows: " + "; ".join(duplicate_errors[:12]))
    if a.no_annotations:
        annotations = {}
    elif not a.annotations.exists():
        raise SystemExit(f"annotations file not found: {a.annotations}; "
                         "pass --no-annotations for an unannotated split")
    else:
        annotations = load_annotations(a.annotations)
    if a.indices:
        rows_all = [r for r in rows_all if int(r["index"]) in set(a.indices)]
    rows = []
    skipped = []
    for r in rows_all:
        idx = int(r["index"])
        verdict = annotations.get(idx)
        annotated = verdict is not None
        if a.require_annotations and not annotated:
            skipped.append({"index": idx, "reason": "missing_annotation"})
            continue
        lines = r["context"].splitlines()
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
        try:
            remote = remote_map(tok, r["context"], len(ctx_ids), a.window)
        except Exception as exc:  # noqa: BLE001
            skipped.append({"index": idx, "reason": f"remote_map: {exc}"})
            continue
        if len(remote) != len(lines):
            skipped.append({"index": idx, "reason": "line/token mapping mismatch"})
            continue
        if annotated:
            ok = str(verdict.get("verdict_target_ok", "")).strip().lower()
            if ok and ok != "yes":
                skipped.append({"index": idx, "reason": f"verdict_target_ok={ok}"})
                continue
            raw_evidence = [int(x) for x in C.parse_evidence(verdict.get("evidence_lines", ""))]
            if any(i < 1 or i > len(lines) for i in raw_evidence):
                skipped.append({"index": idx, "reason": "evidence_line_out_of_range"})
                continue
            evidence_lines = sorted(set(raw_evidence))
            new_remote = [i for i in evidence_lines if remote[i - 1]]
            old_local = set(C.local_window(tok, lines, a.local_tokens))
            old_remote = [i for i in evidence_lines if (i - 1) not in old_local]
            copyable = verdict.get("verdict_copyable", "").strip().lower() == "yes"
            has_remote_evidence = bool(new_remote)
            has_remote_evidence_v1 = bool(old_remote)
            target_type = str(verdict.get("verdict_target_type", "")).strip()
            evidence_strength = str(verdict.get("evidence_strength", "")).strip()
        else:
            evidence_lines, new_remote, old_remote = [], [], []
            copyable = ""
            has_remote_evidence = ""
            has_remote_evidence_v1 = ""
            target_type = ""
            evidence_strength = ""
        r = {**r,
             "annotated": annotated,
             "copyable": copyable,
             "evidence_lines": evidence_lines,
             "has_remote_evidence": has_remote_evidence,
             "has_remote_evidence_v1": has_remote_evidence_v1,
             "target_type": target_type,
             "evidence_strength": evidence_strength}
        rows.append((r, ctx_ids, tgt_ids, remote))
    if a.limit:
        rows = rows[:a.limit]
    if not rows:
        raise SystemExit("no rows selected")
    n_annotated = sum(1 for r, *_ in rows if r.get("annotated"))
    n_unannotated = len(rows) - n_annotated
    if annotations and n_annotated == 0:
        raise SystemExit("annotations matched 0 selected sample rows; "
                         "pass --no-annotations for an unannotated split")
    print(f"selected {len(rows)} rows (annotated={n_annotated}, "
          f"unannotated={n_unannotated}); skipped {len(skipped)}", flush=True)

    if a.preflight_only:
        from collections import Counter

        cond_dist: Counter = Counter()
        cond_labels: dict[str, int] = {}
        errors = []
        for r, ctx_ids, tgt_ids, remote in rows:
            idx = int(r["index"])
            try:
                prep = W5C.prepare_context(tok, r["context"], a.local_tokens,
                                           remote_positions=remote)
                conditions = conditions_v2(
                    prep, remote, len(ctx_ids), r, ranker, methods,
                    a.budgets, a.variants, a.window,
                    seeds=tuple(a.random_seeds),
                    annotated=bool(r.get("annotated", True)))
                if include_patterns or exclude_patterns:
                    conditions = [
                        c for c in conditions
                        if (not include_patterns
                            or any(p.search(condition_label(c)) for p in include_patterns))
                        and not any(p.search(condition_label(c)) for p in exclude_patterns)
                    ]
                if not conditions:
                    errors.append(f"index {idx}: condition filter left no conditions")
                cond_dist[len(conditions)] += 1
                for c in conditions:
                    label = condition_label(c)
                    cond_labels[label] = cond_labels.get(label, 0) + 1
            except Exception as exc:  # noqa: BLE001
                errors.append(f"index {idx}: {type(exc).__name__}: {exc}")
        report = {
            "protocol_version": "week5_v2",
            "sample": str(a.sample),
            "annotations": None if a.no_annotations else str(a.annotations),
            "n_rows": len(rows),
            "n_annotated": n_annotated,
            "n_unannotated": n_unannotated,
            "skipped": skipped,
            "skipped_by_reason": dict(Counter(x["reason"] for x in skipped)),
            "condition_count_distribution": {str(k): v for k, v in sorted(cond_dist.items())},
            "condition_labels": sorted(cond_labels),
            "condition_row_counts": dict(sorted(cond_labels.items())),
            "random_seeds": a.random_seeds,
            "errors": errors,
            "ok": not skipped and not errors,
        }
        if a.preflight_out is not None:
            write_json(a.preflight_out, report)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if report["ok"] else 1

    model, device, layers = M5.load_model(
        a.model, dtype=a.dtype, attn=a.attn, adapter=a.adapter,
        trust_remote_code=a.trust_remote_code)
    import torch
    out = a.out
    out.mkdir(parents=True, exist_ok=True)

    per_item = []
    t0 = time.time()
    with torch.inference_mode():
        for row_no, (r, ctx_ids, tgt_ids, remote) in enumerate(rows, 1):
            idx = int(r["index"])
            prep = W5C.prepare_context(tok, r["context"], a.local_tokens,
                                       remote_positions=remote)
            conditions = conditions_v2(
                prep, remote, len(ctx_ids), r, ranker, methods,
                a.budgets, a.variants, a.window,
                seeds=tuple(a.random_seeds),
                annotated=bool(r.get("annotated", True)))
            if include_patterns or exclude_patterns:
                conditions = [
                    c for c in conditions
                    if (not include_patterns
                        or any(p.search(condition_label(c)) for p in include_patterns))
                    and not any(p.search(condition_label(c)) for p in exclude_patterns)
                ]
            for cond in conditions:
                label = condition_label(cond)
                n = len(ctx_ids) + len(tgt_ids)
                full_ids = ctx_ids + tgt_ids
                mask = mask_for_condition(cond, n, device, a.window, len(ctx_ids))
                t1 = time.time()
                selected_tokens = [int(x) for x in cond["selected_tokens"]]
                row = {
                    "index": idx, "condition": cond["condition"],
                    "condition_label": label, "mask": cond["mask_label"],
                    "method": cond["method"], "budget": cond["budget"],
                    "variant": cond["variant"],
                    "window": condition_window(cond, a.window),
                    "n_ctx_tokens": len(ctx_ids), "n_target_tokens": len(tgt_ids),
                    "n_tokens": n,
                    "n_selected_lines": len(cond["selected_lines"]),
                    "selected_lines": ";".join(str(x) for x in cond["selected_lines"]),
                    "selected_cost": int(cond["selected_cost"]),
                    "n_selected_tokens": len(selected_tokens),
                    "selected_tokens": ";".join(str(x) for x in selected_tokens),
                    "selected_tokens_sha256": hashlib.sha256(
                        ",".join(str(x) for x in selected_tokens).encode("utf-8")
                    ).hexdigest()[:16],
                    "pin": bool(cond.get("pin", False)),
                    "n_local_tokens": min(len(ctx_ids), a.window),
                    "n_eligible_lines": sum(bool(x) for x in remote),
                    "n_candidates": len(prep["candidates"]),
                    "annotated": bool(r.get("annotated", True)),
                    "target_type": r.get("target_type", ""),
                    "evidence_strength": r.get("evidence_strength", ""),
                    "evidence_lines": (
                        ";".join(str(x) for x in r.get("evidence_lines", []))
                        if r.get("annotated") else ""),
                    "copyable": r.get("copyable"),
                    "has_remote_evidence": r.get("has_remote_evidence"),
                    "has_remote_evidence_v1": r.get("has_remote_evidence_v1"),
                    "connections": int(mask.sum().item()),
                    "readout_connections": int(mask[len(ctx_ids) - 1:n - 1].sum().item()),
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

    if not per_item:
        raise SystemExit("no conditions evaluated (check --condition-include/--condition-exclude)")
    fields = list(per_item[0].keys()) if per_item else []
    with (out / "per_item.csv").open("w", newline="", encoding="utf-8") as fh:
        wr = csv.DictWriter(fh, fieldnames=fields)
        wr.writeheader()
        wr.writerows(per_item)
    groups = aggregate_rows(
        per_item, lambda r: (r["mask"], r["method"], r["budget"], r["variant"]))
    summary = {
        "protocol_version": "week5_v2",
        "protocol_variant": ("unannotated" if n_annotated == 0 else
                             "annotated" if n_unannotated == 0 else
                             "mixed_optional"),
        "sample": str(a.sample),
        "annotations": None if a.no_annotations else str(a.annotations),
        "sample_sha256": sha256_file(a.sample) if a.sample.exists() else None,
        "annotations_sha256": (sha256_file(a.annotations)
                               if not a.no_annotations and a.annotations.exists() else None),
        "ranker": str(a.ranker) if "learned" in methods else None,
        "ranker_sha256": (sha256_file(a.ranker)
                          if "learned" in methods and a.ranker.exists() else None),
        "ranker_version": (a.ranker.name if "learned" in methods else None),
        "model": a.model, "adapter": a.adapter, "tokenizer": a.tokenizer,
        "dtype": a.dtype, "attn": a.attn, "command": " ".join(
            [Path(sys.executable).name] + sys.argv),
        "candidate_protocol": "fixed_prefix_remote_positions_[4,cut)",
        "random_seeds": a.random_seeds,
        "methods": methods, "budgets": a.budgets, "variants": a.variants,
        "window": a.window, "local_tokens": a.local_tokens, "score": a.score,
        "max_tokens": a.max_tokens, "instances": len(rows),
        "n_annotated": n_annotated, "n_unannotated": n_unannotated,
        "require_annotations": a.require_annotations,
        "condition_include": a.condition_include,
        "condition_exclude": a.condition_exclude,
        "condition_labels": sorted({r["condition_label"] for r in per_item}),
        "skipped": skipped,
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
            summary_fields = []
            for row in flat:
                for key in row:
                    if key not in summary_fields:
                        summary_fields.append(key)
            wr = csv.DictWriter(fh, fieldnames=summary_fields)
            wr.writeheader()
            wr.writerows(flat)
    print("wrote", out)
    print(json.dumps({k: summary[k] for k in ("instances", "seconds", "skipped")}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
