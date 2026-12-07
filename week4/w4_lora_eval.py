"""Evaluate a frozen base model or a saved LoRA adapter under a chosen mask.

Used for the O2 controls:
  * frozen base, gold_union: should reproduce the frozen baseline (main, 450:
    9/120 single, 1/60 pairs);
  * trained adapter, window: direct keys are capped at 64 per row, but 36
    layers give an effective receptive field of 1 + 36 x 63 = 2269 tokens. At
    450 and 1646 the definition is still reachable indirectly, so window is not
    a true cutoff there; only at 4051 should pair accuracy be near 0. Use 4051
    for the strict cutoff check and compare 450/1646 against gold_union;
  * trained adapter, gold_union: the training condition, sanity check.

    python w4_lora_eval.py --model /data/models/Qwen2.5-Coder-3B-Instruct \
        --mask gold_union --distances 450 --out results/eval_frozen_gu_450
    python w4_lora_eval.py --model ... --adapter results/lora_gu_450/adapter \
        --mask window --distances 450 --out results/eval_lora_win_450
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import sys
import time
from pathlib import Path

W4 = Path(__file__).resolve().parent
PROJECT = W4.parent
sys.path.insert(0, str(W4))
sys.path.insert(0, str(PROJECT / "week3"))
import w3_core as core  # noqa: E402
import w4_lora as L  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--adapter", default="", help="saved LoRA adapter directory; empty = frozen base")
    ap.add_argument("--data-dir", type=Path, default=W4 / "data")
    ap.add_argument("--split", default="paired_test")
    ap.add_argument("--mask", default="gold_union",
                    choices=["gold_union", "window", "analyzer_union"])
    ap.add_argument("--window", type=int, default=64)
    ap.add_argument("--distances", type=int, nargs="+", default=[450])
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--dtype", default="bfloat16", choices=["bfloat16", "float16", "float32"])
    ap.add_argument("--attn", default="sdpa", choices=["sdpa", "eager"])
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    if not a.model or not a.model.strip():
        raise SystemExit("--model is empty; run: export MODEL=/path/to/Qwen2.5-Coder-3B-Instruct")

    import torch
    from transformers import AutoModelForCausalLM

    tok = core.load_tokenizer()
    rows = [r for r in core.load_split(a.split, a.data_dir)
            if int(r["distance_target"]) in a.distances]
    if a.limit:
        rows = rows[:a.limit]
    if not rows:
        raise SystemExit("no rows selected")

    device = "cuda" if torch.cuda.is_available() else "cpu"
    dtype = {"bfloat16": torch.bfloat16, "float16": torch.float16,
             "float32": torch.float32}[a.dtype]
    base = AutoModelForCausalLM.from_pretrained(
        a.model, dtype=dtype, attn_implementation=a.attn).to(device)
    if a.adapter:
        from peft import PeftModel

        model = PeftModel.from_pretrained(base, a.adapter).to(device)
    else:
        model = base
    model.eval()
    digits = torch.tensor(core.digit_ids(tok), device=device)

    preds = []
    t0 = time.time()
    with torch.inference_mode():
        for r in rows:
            item = L.encode_instance(tok, r)
            mask = L.build_mask(a.mask, item["n"], item["gold"], item["analyzer"],
                                device, a.window)
            scores = L.logits_for(model, item["ids"], mask, digits, device)
            probs = torch.softmax(scores[0], dim=-1)
            pred = int(probs.argmax())
            preds.append({
                "id": r["id"], "base_program_id": r["base_program_id"],
                "pair_id": r["pair_id"], "twin": int(r["twin"]),
                "variant": r["variant"], "distance_target": int(r["distance_target"]),
                "distance_tokens": int(r["distance_tokens"]),
                "pred": pred, "gold": int(r["answer"]),
                "p_gold": float(probs[int(r["answer"])]),
                "correct": int(pred == int(r["answer"])),
            })
    summary = L.summarize(preds)
    mode = L.MODE_LABEL[a.mask]
    a.out.mkdir(parents=True, exist_ok=True)
    with (a.out / "per_item_test.csv").open("w", newline="", encoding="utf-8") as fh:
        fields = ["id", "base_program_id", "pair_id", "twin", "variant", "split",
                  "distance_target", "distance_tokens", "family", "group", "style",
                  "mode", "pred", "gold", "correct", "p_gold"]
        wr = csv.DictWriter(fh, fieldnames=fields)
        wr.writeheader()
        for p in preds:
            wr.writerow({
                "id": p["id"], "base_program_id": p["base_program_id"],
                "pair_id": p["pair_id"], "twin": p["twin"], "variant": p["variant"],
                "split": "test", "distance_target": p["distance_target"],
                "distance_tokens": p["distance_tokens"], "family": "paired",
                "group": str(p["distance_target"]), "style": "completion",
                "mode": mode, "pred": p["pred"], "gold": p["gold"],
                "correct": p["correct"], "p_gold": f"{p['p_gold']:.6f}",
            })
    metrics = {"model": a.model, "adapter": a.adapter, "mask": a.mask, "mode": mode,
               "distances": a.distances, "instances": len(preds),
               "seconds": round(time.time() - t0, 1), "test": summary}
    with (a.out / "metrics.json").open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(metrics, indent=2) + "\n")

    print(f"mode {mode}  adapter {'yes' if a.adapter else 'no'}  "
          f"single {summary['single_correct']}/{summary['n']}  "
          f"pairs {summary['pair_both']}/{summary['pairs']}")
    for d, v in sorted(summary["by_distance"].items()):
        print(f"  {d}: single {v['single_correct']}/{v['n']}")
    print("wrote", a.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
