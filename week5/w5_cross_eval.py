"""Cross-task / cross-model mask evaluation (Week-5 workstream C).

Generic digit-readout evaluator for synthetic JSONL tasks (Week-4 paired data,
Week-3 needle data, or the Week-5 two-hop ``w5_hard.py`` data):

    cd week5
    python w5_cross_eval.py --model /data/models/Qwen2.5-Coder-3B-Instruct \
      --data data_hard/hard_test.jsonl \
      --masks full,window=64,local_global=64:first:4,cone_fwd_first4=64,cone_fwd=64 \
      --out results/cross_hard_3b

The tokenizer defaults to the model's own tokenizer; pass
``--tokenizer ../week3/_ref/tokenizer`` for the reproducible Qwen tokenizer.
The digit readout is the same 10-way readout used in Weeks 3 and 4.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
import time
import zlib
from pathlib import Path

from w5_common import W3, W4, W5, read_jsonl, relpath, safe_div, wilson, write_json
import w5_analyze as A5
import w5_masks as M5
import w5_model as MODEL
import w3_core as core


def prompt_and_evidence(tok, row: dict, style: str) -> dict:
    code = row["code"]
    prompt = core.build_prompt(tok, code, style)
    ids, offsets = core.encode_prompt(tok, prompt)
    n = len(ids)
    gold_spans = row.get("gold_static_spans", [])
    gold_tokens = A5.spans_to_tokens(offsets, prompt.code_start, gold_spans)
    deep = cone = []
    analyzer_error = ""
    try:
        deep = A5.analyzer_token_positions(tok, code, offsets, prompt.code_start, "deepest")
        cone = A5.analyzer_token_positions(tok, code, offsets, prompt.code_start, "cone")
    except Exception as exc:  # noqa: BLE001
        analyzer_error = f"{type(exc).__name__}: {exc}"
    evidence = {"gold": gold_tokens, "analyzer": deep, "cone": cone}
    return {"prompt": prompt, "ids": ids, "offsets": offsets, "n": n,
            "evidence": evidence, "gold_tokens": gold_tokens,
            "analyzer_error": analyzer_error,
            "n_code": sum(1 for s, e in offsets if e > s and s >= prompt.code_start and e <= prompt.code_end)}


def aggregate(rows: list[dict], keyfunc) -> list[dict]:
    groups: dict[tuple, list[dict]] = {}
    for r in rows:
        groups.setdefault(keyfunc(r), []).append(r)
    out = []
    for key, rs in sorted(groups.items(), key=lambda kv: tuple(str(x) for x in kv[0])):
        n = len(rs)
        correct = sum(int(r["correct"]) for r in rs)
        lo, hi = wilson(correct, n)
        pair_map: dict[str, list[int]] = {}
        for r in rs:
            if r.get("pair_id"):
                pair_map.setdefault(str(r["pair_id"]), []).append(int(r["correct"]))
        complete = [v for v in pair_map.values() if len(v) == 2]
        pair_both = sum(1 for v in complete if all(v))
        gold_vis = [r["gold_direct_frac"] for r in rs
                    if r.get("gold_direct_frac") not in ("", None)]
        out.append({
            "group": list(key), "n": n, "correct": correct,
            "accuracy": correct / n if n else 0.0, "wilson_lo": lo, "wilson_hi": hi,
            "pairs": len(complete), "pair_both": pair_both,
            "pair_acc": pair_both / len(complete) if complete else None,
            "mean_tokens": sum(int(r["n_tokens"]) for r in rs) / n if n else 0.0,
            "mean_connections": sum(float(r["connections"]) for r in rs) / n if n else 0.0,
            "mean_gold_visible": sum(gold_vis) / len(gold_vis) if gold_vis else None,
        })
    return out


def row_group(row: dict) -> str:
    """A readable difficulty group that keeps hop/distance labels separate."""
    if row.get("group") not in (None, ""):
        return str(row["group"])
    parts = []
    for field in ("distance_target", "target_tokens", "hops", "position"):
        val = row.get(field)
        if val not in (None, ""):
            parts.append(f"{field}={val}")
    return "|".join(parts) if parts else "all"


def source_labels(paths) -> list[str]:
    """Stable per-input labels; same basename in different dirs stays distinct."""
    labels = []
    seen: dict[str, int] = {}
    for path in paths:
        label = relpath(path)
        seen[label] = seen.get(label, 0) + 1
        if seen[label] > 1:
            label = f"{label}#{seen[label]}"
        labels.append(label)
    return labels


def summary_group_key(row: dict) -> tuple:
    return (row["dataset"], row["source_file"], row["group"], row["mode"])


def paired_correct(rows: list[dict], a_mode: str, b_mode: str) -> dict | None:
    """Pair a_mode vs b_mode on the same (source_file, id) rows."""
    by_key: dict[tuple, dict[str, int]] = {}
    for r in rows:
        if r["mode"] in (a_mode, b_mode):
            by_key.setdefault((r["source_file"], r["id"]), {})[r["mode"]] = int(r["correct"])
    pairs = [(d[a_mode], d[b_mode]) for d in by_key.values() if a_mode in d and b_mode in d]
    if not pairs:
        return None
    wins = sum(1 for x, y in pairs if x and not y)
    losses = sum(1 for x, y in pairs if y and not x)
    ties = len(pairs) - wins - losses
    return {"n": len(pairs), "a_wins": wins, "b_wins": losses, "ties": ties,
            "acc_a": sum(x for x, _ in pairs) / len(pairs),
            "acc_b": sum(y for _, y in pairs) / len(pairs),
            "p_mcnemar": core.mcnemar_exact(wins, losses)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--tokenizer", default=None,
                    help="tokenizer path; default = model path; 'bundled' = Qwen ref")
    ap.add_argument("--adapter", default="")
    ap.add_argument("--data", type=Path, nargs="+", required=True)
    ap.add_argument("--masks", default=(
        "full,window=64,local_global=64:first:4,"
        "analyzer_fwd=64,analyzer_fwd_first4=64,"
        "cone_fwd=64,cone_fwd_first4=64,gold_fwd_first4=64"))
    ap.add_argument("--style", default="completion", choices=["completion", "chat"])
    ap.add_argument("--limit", type=int, default=0, help="rows per data file (0 = all)")
    ap.add_argument("--max-tokens", type=int, default=12288)
    ap.add_argument("--dtype", default="bfloat16", choices=["bfloat16", "float16", "float32"])
    ap.add_argument("--attn", default="sdpa", choices=["sdpa", "eager"])
    ap.add_argument("--trust-remote-code", action="store_true")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()

    spec_strings = [s.strip() for s in a.masks.split(",") if s.strip()]
    specs = [M5.parse_mask_spec(s) for s in spec_strings]
    tok = MODEL.load_tokenizer(a.model, a.tokenizer if a.tokenizer else a.model,
                               a.trust_remote_code)
    digit_ids = core.digit_ids(tok)
    model, device, layers = MODEL.load_model(
        a.model, dtype=a.dtype, attn=a.attn, adapter=a.adapter,
        trust_remote_code=a.trust_remote_code)
    import torch

    rows_all = []
    for path, label in zip(a.data, source_labels(a.data)):
        file_rows = read_jsonl(path)
        if a.limit:
            file_rows = file_rows[:a.limit]
        for r in file_rows:
            r = {**r, "_source_file": label}
            rows_all.append(r)
    if not rows_all:
        raise SystemExit("no input rows")

    skipped = []
    per_item = []
    out = a.out
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    with torch.inference_mode():
        for row_no, row in enumerate(rows_all, 1):
            if "code" not in row or "answer" not in row:
                skipped.append({"id": row.get("id"), "reason": "missing code/answer"})
                continue
            answer = int(row["answer"])
            if not 0 <= answer <= 9:
                skipped.append({"id": row.get("id"), "reason": "answer outside 0..9"})
                continue
            try:
                info = prompt_and_evidence(tok, row, a.style)
            except Exception as exc:  # noqa: BLE001
                skipped.append({"id": row.get("id"), "reason": f"prompt: {exc}"})
                continue
            n = info["n"]
            if a.max_tokens and n > a.max_tokens:
                skipped.append({"id": row.get("id"),
                                "reason": f"tokens>{a.max_tokens} ({n})"})
                continue
            dataset = str(row.get("family") or row.get("skeleton_id") or row["_source_file"])
            group = row_group(row)
            gold_tokens = info["gold_tokens"]
            for spec, sd in zip(spec_strings, specs):
                source = sd.get("evidence")
                if sd["kind"] == "evidence" and source in ("analyzer", "cone") \
                        and info["analyzer_error"]:
                    skipped.append({"id": row.get("id"), "mode": spec,
                                    "reason": f"analyzer: {info['analyzer_error']}"})
                    continue
                if sd["kind"] == "evidence" and source == "gold" and not gold_tokens:
                    skipped.append({"id": row.get("id"), "mode": spec,
                                    "reason": "no gold tokens"})
                    continue
                seed = zlib.crc32(f"{row.get('seed', row.get('id'))}|{spec}".encode())
                mask = M5.build_spec_mask(spec, n, info["evidence"], device=device, seed=seed)
                t1 = time.time()
                probs, margin, ent = MODEL.digit_scores(model, info["ids"], mask, device, digit_ids)
                pred = int(probs.argmax())
                direct = [bool(mask[n - 1, g].item()) for g in gold_tokens]
                per_item.append({
                    "source_file": row["_source_file"], "dataset": dataset,
                    "id": row.get("id"), "family": row.get("family", ""),
                    "group": group, "mode": spec, "n_tokens": n,
                    "n_code_tokens": info["n_code"], "layers": layers,
                    "gold_n": len(gold_tokens),
                    "gold_gap": (n - 1 - min(gold_tokens)) if gold_tokens else "",
                    "gold_direct_frac": (sum(direct) / len(direct)) if direct else "",
                    "pred": pred, "gold": answer, "correct": int(pred == answer),
                    "p_gold": float(probs[answer]), "margin": float(margin),
                    "entropy": float(ent), "connections": int(mask.sum().item()),
                    "pair_id": row.get("pair_id", ""),
                    "twin": row.get("twin", ""), "variant": row.get("variant", ""),
                    "seconds": round(time.time() - t1, 3),
                })
            if (row_no % 20) == 0:
                print(f"  {row_no}/{len(rows_all)} rows ({time.time() - t0:.0f}s)", flush=True)

    if not per_item:
        raise SystemExit("no conditions were evaluated; see skipped reasons")
    fields = list(per_item[0].keys())
    with (out / "per_item.csv").open("w", newline="", encoding="utf-8") as fh:
        wr = csv.DictWriter(fh, fieldnames=fields)
        wr.writeheader()
        wr.writerows(per_item)
    groups = aggregate(per_item, summary_group_key)
    flat = []
    for g in groups:
        flat.append({"dataset": g["group"][0], "source_file": g["group"][1],
                     "group": g["group"][2], "mode": g["group"][3],
                     **{k: v for k, v in g.items() if k != "group"}})
    with (out / "summary.csv").open("w", newline="", encoding="utf-8") as fh:
        wr = csv.DictWriter(fh, fieldnames=list(flat[0].keys()))
        wr.writeheader()
        wr.writerows(flat)

    # Paired comparisons vs full, and sink effect vs the same spec without first:4.
    sources = sorted({(r["dataset"], r["source_file"]) for r in per_item})
    paired_full = []
    paired_sink = []
    for ds, src in sources:
        ds_rows = [r for r in per_item
                   if r["dataset"] == ds and r["source_file"] == src]
        modes = sorted({r["mode"] for r in ds_rows})
        if "full" in modes:
            for mode in modes:
                if mode == "full":
                    continue
                d = paired_correct(ds_rows, mode, "full")
                if d:
                    paired_full.append({"dataset": ds, "source_file": src,
                                        "condition": mode, "baseline": "full", **d})
        for mode in modes:
            no_sink = M5.mask_without_sink_label(mode)
            if no_sink and no_sink in modes:
                d = paired_correct(ds_rows, mode, no_sink)
                if d:
                    paired_sink.append({"dataset": ds, "source_file": src,
                                        "condition": mode,
                                        "without_sink": no_sink, **d})
    def write_pairs(name, rows):
        if not rows:
            return
        fields_p = list(rows[0].keys())
        with (out / name).open("w", newline="", encoding="utf-8") as fh:
            wr = csv.DictWriter(fh, fieldnames=fields_p)
            wr.writeheader()
            wr.writerows(rows)
    write_pairs("paired_vs_full.csv", paired_full)
    write_pairs("paired_sink.csv", paired_sink)

    meta = {
        "model": a.model, "tokenizer": a.tokenizer or a.model, "adapter": a.adapter,
        "data": [str(x) for x in a.data], "masks": spec_strings, "style": a.style,
        "dtype": a.dtype, "attn": a.attn, "layers": layers, "device": str(device),
        "rows": len(rows_all), "evaluated_rows": len({(r["source_file"], r["id"]) for r in per_item}),
        "evaluated_conditions": len(per_item), "skipped": skipped,
        "seconds": round(time.time() - t0, 1),
        "paired_vs_full": paired_full, "paired_sink": paired_sink,
        "summary": flat,
    }
    write_json(out / "metrics.json", meta)
    print(json.dumps({"model": a.model, "rows": len(rows_all),
                      "conditions": len(per_item), "seconds": meta["seconds"],
                      "skipped": len(skipped)}, indent=2))
    print("wrote", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
