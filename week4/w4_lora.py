"""Week-4 O2: LoRA training under a fixed visibility mask.

Trains a small LoRA adapter on the frozen Qwen2.5-Coder-3B while the attention
mask stays the same in training and evaluation. This asks whether training-time
adaptation lets the model use evidence that is *already visible* under the mask:

    mask gold_union: window 64 plus the gold definition tokens global (oracle)
    mask window:     only the last 64 keys per row are directly visible (36
                     layers give an effective receptive field of 2269 tokens, so
                     450 and 1646 are not true cutoffs; 4051 is)

Data: the four instances of a base program stay together. For each distance the
base programs of paired_train are sorted and the first --train-per-distance go to
training, the next --val-per-distance to validation; paired_test is never used
for training or epoch selection.

    python w4_lora.py --model /data/models/Qwen2.5-Coder-3B-Instruct --smoke
    python w4_lora.py --model ... --mask gold_union --distances 450 --epochs 5 \
        --out results/lora_gu_450
    python w4_lora.py --model ... --mask gold_union --distances 450 1646 4051 \
        --out results/lora_gu
    python w4_lora.py --model ... --mask window --distances 450 1646 4051 \
        --out results/lora_win
    python w4_lora.py --model ... --dry-run --distances 450 1646 4051

The test per_item CSV uses the same mode label as the frozen run
(gold_union=64 or window=64), so w4_compare.py --modes can pair it with the
frozen per_item.csv directly.
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import json
import math
import random
import shlex
import sys
import time
from pathlib import Path

W4 = Path(__file__).resolve().parent
PROJECT = W4.parent
sys.path.insert(0, str(PROJECT / "week3"))
import w3_core as core  # noqa: E402
import w4_analyzer  # noqa: E402

MODE_LABEL = {"gold_union": "gold_union=64", "window": "window=64",
              "analyzer_union": "analyzer_union=64"}


def build_mask(kind: str, n: int, gold_tokens, analyzer_tokens, device, window: int = 64):
    if kind == "gold_union":
        return core.mask_local_global(n, window, gold_tokens, device)
    if kind == "analyzer_union":
        return core.mask_local_global(n, window, analyzer_tokens, device)
    if kind == "window":
        return core.mask_window(n, window, device)
    raise ValueError(f"unknown mask: {kind}")


def encode_instance(tok, row: dict):
    prompt = core.build_prompt(tok, row["code"], "completion")
    ids, offsets = core.encode_prompt(tok, prompt)
    gold = sorted({t for ts in core.span_token_positions(offsets, prompt.code_start,
                                                         row["gold_static_spans"]) for t in ts})
    n_code = sum(1 for s, e in offsets
                 if e > s and s >= prompt.code_start and e <= prompt.code_end)
    analyzer_spans = w4_analyzer.analyzer_spans(row["code"])
    analyzer = sorted({t for ts in core.span_token_positions(offsets, prompt.code_start,
                                                              analyzer_spans) for t in ts})
    return {
        "row": row,
        "ids": ids,
        "gold": gold,
        "analyzer": analyzer,
        "n": len(ids),
        "n_code": n_code,
        "answer": int(row["answer"]),
        "grid": core.digit_ids(tok),
    }


def split_bases(rows, distances, train_n: int, val_n: int):
    by_dist = collections.defaultdict(set)
    for r in rows:
        if int(r["distance_target"]) in distances:
            by_dist[int(r["distance_target"])].add(r["base_program_id"])
    train, val = [], []
    for d in distances:
        bases = sorted(by_dist.get(d, []))
        if len(bases) < train_n + val_n:
            raise SystemExit(f"distance {d} has {len(bases)} train bases, "
                             f"need {train_n + val_n}")
        train += bases[:train_n]
        val += bases[train_n:train_n + val_n]
    return set(train), set(val)


def select_rows(rows, bases, distances):
    return [r for r in rows
            if int(r["distance_target"]) in distances and r["base_program_id"] in bases]


def logits_for(model, ids, mask, digits, device):
    import torch

    base = model.get_base_model() if hasattr(model, "get_base_model") else model
    input_ids = torch.tensor([ids], device=device)
    hidden = base.model(input_ids=input_ids, attention_mask=mask[None, None],
                        use_cache=False).last_hidden_state
    return base.lm_head(hidden[:, -1])[:, digits].float()


def summarize(preds: list[dict]) -> dict:
    by_dist = collections.defaultdict(lambda: {"n": 0, "correct": 0})
    pairs = collections.defaultdict(dict)
    for p in preds:
        d = str(p["distance_target"])
        by_dist[d]["n"] += 1
        by_dist[d]["correct"] += int(p["pred"] == p["gold"])
        pairs[p["pair_id"]][int(p["twin"])] = int(p["pred"] == p["gold"])
    pair_ok = [all(v.values()) for v in pairs.values() if len(v) == 2]
    single = sum(v["correct"] for v in by_dist.values())
    n = sum(v["n"] for v in by_dist.values())
    out = {"n": n, "single_correct": single, "single_acc": single / max(1, n),
           "pairs": len(pair_ok), "pair_both": sum(pair_ok),
           "pair_acc": sum(pair_ok) / max(1, len(pair_ok)),
           "by_distance": {}}
    for d, v in sorted(by_dist.items()):
        out["by_distance"][d] = {"n": v["n"], "single_correct": v["correct"],
                                 "single_acc": v["correct"] / max(1, v["n"])}
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--data-dir", type=Path, default=W4 / "data")
    ap.add_argument("--mask", default="gold_union",
                    choices=["gold_union", "window", "analyzer_union"])
    ap.add_argument("--window", type=int, default=64)
    ap.add_argument("--distances", type=int, nargs="+", default=[450, 1646, 4051])
    ap.add_argument("--train-per-distance", type=int, default=24)
    ap.add_argument("--val-per-distance", type=int, default=6)
    ap.add_argument("--epochs", type=int, default=5)
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--r", type=int, default=8)
    ap.add_argument("--alpha", type=int, default=16)
    ap.add_argument("--dropout", type=float, default=0.0)
    ap.add_argument("--grad-accum", type=int, default=4)
    ap.add_argument("--max-grad-norm", type=float, default=1.0)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--dtype", default="bfloat16", choices=["bfloat16", "float16", "float32"])
    ap.add_argument("--attn", default="sdpa", choices=["sdpa", "eager"])
    ap.add_argument("--grad-checkpoint", action="store_true")
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--label-shuffle", action="store_true",
                    help="control: shuffle the training targets (evaluation uses true labels)")
    ap.add_argument("--smoke", action="store_true", help="one-item one-step update check")
    ap.add_argument("--dry-run", action="store_true", help="data split check, no model")
    a = ap.parse_args()
    if not a.model or not a.model.strip():
        raise SystemExit("--model is empty; run: export MODEL=/path/to/Qwen2.5-Coder-3B-Instruct")

    tok = core.load_tokenizer()
    train_rows_all = core.load_split("paired_train", a.data_dir)
    test_rows_all = core.load_split("paired_test", a.data_dir)
    train_bases, val_bases = split_bases(train_rows_all, a.distances,
                                         a.train_per_distance, a.val_per_distance)
    train_rows = select_rows(train_rows_all, train_bases, a.distances)
    val_rows = select_rows(train_rows_all, val_bases, a.distances)
    test_rows = [r for r in test_rows_all if int(r["distance_target"]) in a.distances]
    print(f"train instances {len(train_rows)}  val instances {len(val_rows)}  "
          f"test instances {len(test_rows)}  "
          f"(bases: {len(train_bases)} train / {len(val_bases)} val)", flush=True)
    if a.dry_run:
        for name, rows in (("train", train_rows), ("val", val_rows)):
            c = collections.Counter(str(r["distance_target"]) for r in rows)
            print(f"  {name}: " + ", ".join(f"{d}:{c[d]}" for d in sorted(c)))
        return 0

    import torch
    import torch.nn.functional as F
    from peft import LoraConfig, get_peft_model
    from transformers import AutoModelForCausalLM

    torch.manual_seed(a.seed)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    dtype = {"bfloat16": torch.bfloat16, "float16": torch.float16,
             "float32": torch.float32}[a.dtype]
    base = AutoModelForCausalLM.from_pretrained(
        a.model, dtype=dtype, attn_implementation=a.attn).to(device)
    if a.grad_checkpoint:
        base.gradient_checkpointing_enable()
        base.enable_input_require_grads()
    cfg = LoraConfig(task_type="CAUSAL_LM", target_modules=["q_proj", "v_proj"],
                     r=a.r, lora_alpha=a.alpha, lora_dropout=a.dropout, bias="none")
    try:
        # PEFT keeps the adapter in fp32 and autocasts it to the base dtype
        model = get_peft_model(base, cfg, autocast_adapter_dtype=True)
    except TypeError:
        model = get_peft_model(base, cfg)
    model.print_trainable_parameters()
    trainable = {n: p for n, p in model.named_parameters() if p.requires_grad}
    opt = torch.optim.AdamW(trainable.values(), lr=a.lr, weight_decay=0.0)
    digits = core.digit_ids(tok)
    digits_t = torch.tensor(digits, device=device)

    def encode_all(rows):
        return [encode_instance(tok, r) for r in rows]

    train_data = encode_all(train_rows)
    val_data = encode_all(val_rows)
    if a.label_shuffle:
        shuffled = [it["answer"] for it in train_data]
        random.Random(a.seed + 1).shuffle(shuffled)
        for it, y in zip(train_data, shuffled):
            it["train_answer"] = y

    def run_eval(data):
        model.eval()
        preds = []
        with torch.inference_mode():
            for item in data:
                mask = build_mask(a.mask, item["n"], item["gold"], item["analyzer"],
                                  device, a.window)
                scores = logits_for(model, item["ids"], mask, digits_t, device)
                probs = torch.softmax(scores[0], dim=-1)
                pred = int(probs.argmax())
                r = item["row"]
                preds.append({
                    "id": r["id"], "base_program_id": r["base_program_id"],
                    "pair_id": r["pair_id"], "twin": int(r["twin"]),
                    "variant": r["variant"], "distance_target": int(r["distance_target"]),
                    "distance_tokens": int(r["distance_tokens"]),
                    "pred": pred, "gold": int(r["answer"]),
                    "p_gold": float(probs[int(r["answer"])]),
                    "correct": int(pred == int(r["answer"])),
                })
        model.train()
        return preds

    if a.smoke:
        item = next(x for x in train_data if x["row"]["id"] == "w4_d450_b00001_qA_t0") \
            if any(x["row"]["id"] == "w4_d450_b00001_qA_t0" for x in train_data) \
            else train_data[0]
        mask = build_mask(a.mask, item["n"], item["gold"], item["analyzer"],
                          device, a.window)
        scores = logits_for(model, item["ids"], mask, digits_t, device)
        loss = F.cross_entropy(scores, torch.tensor([item["answer"]], device=device))
        if not torch.isfinite(loss):
            raise SystemExit("FAIL: loss is not finite")
        loss.backward()
        active = [(n, p) for n, p in trainable.items()
                  if p.grad is not None and p.grad.abs().max().item() > 0]
        if not active:
            raise SystemExit("FAIL: no LoRA parameter received a non-zero gradient")
        name, param = active[0]
        before = param.detach().clone()
        opt.step()
        change = (param.detach() - before).abs().max().item()
        if change <= 0:
            raise SystemExit("FAIL: LoRA weights did not change")
        print(f"PASS  item={item['row']['id']}  loss={loss.item():.4f}")
        print(f"updated={name}  max_weight_change={change:.3e}")
        return 0

    out = a.out or (W4 / "results" / f"lora_{a.mask}")
    out.mkdir(parents=True, exist_ok=True)
    history = []
    best = {"pair": -1.0, "single": -1.0, "epoch": 0, "state": None}
    rng = random.Random(a.seed)
    for epoch in range(1, a.epochs + 1):
        model.train()
        order = list(range(len(train_data)))
        rng.shuffle(order)
        opt.zero_grad(set_to_none=True)
        t0 = time.time()
        losses = []
        for step, k in enumerate(order, 1):
            item = train_data[k]
            mask = build_mask(a.mask, item["n"], item["gold"], item["analyzer"],
                              device, a.window)
            scores = logits_for(model, item["ids"], mask, digits_t, device)
            target = item.get("train_answer", item["answer"])
            loss = F.cross_entropy(scores, torch.tensor([target], device=device))
            (loss / a.grad_accum).backward()
            losses.append(loss.item())
            if step % a.grad_accum == 0 or step == len(order):
                torch.nn.utils.clip_grad_norm_(list(trainable.values()), a.max_grad_norm)
                opt.step()
                opt.zero_grad(set_to_none=True)
        val = summarize(run_eval(val_data))
        train_loss = sum(losses) / max(1, len(losses))
        row = {"epoch": epoch, "train_loss": train_loss, "seconds": round(time.time() - t0, 1),
               "val_single_correct": val["single_correct"], "val_n": val["n"],
               "val_pair_both": val["pair_both"], "val_pairs": val["pairs"],
               "val_pair_acc": val["pair_acc"]}
        history.append(row)
        print(f"epoch {epoch}: loss {train_loss:.4f}  "
              f"val single {val['single_correct']}/{val['n']}  "
              f"val pairs {val['pair_both']}/{val['pairs']}  "
              f"({row['seconds']}s)", flush=True)
        key = (val["pair_acc"], val["single_acc"])
        if key > (best["pair"], best["single"]):
            best = {"pair": val["pair_acc"], "single": val["single_acc"], "epoch": epoch,
                    "state": {k: v.detach().cpu().clone()
                              for k, v in model.state_dict().items() if "lora_" in k}}

    if best["state"] is not None:
        model.load_state_dict(best["state"], strict=False)
    print(f"selected epoch {best['epoch']} (val pair acc {best['pair']:.3f})", flush=True)

    test_preds = run_eval(encode_all(test_rows))
    test = summarize(test_preds)
    print(f"test: single {test['single_correct']}/{test['n']}  "
          f"pairs {test['pair_both']}/{test['pairs']}", flush=True)
    for d, v in sorted(test["by_distance"].items()):
        print(f"  {d}: single {v['single_correct']}/{v['n']}", flush=True)

    # test per_item uses the frozen mode label so w4_compare can pair the runs
    mode = MODE_LABEL[a.mask]
    with (out / "per_item_test.csv").open("w", newline="", encoding="utf-8") as fh:
        fields = ["id", "base_program_id", "pair_id", "twin", "variant", "split",
                  "distance_target", "distance_tokens", "family", "group", "style",
                  "mode", "n_tokens", "n_code_tokens", "connections", "conn_frac",
                  "layers", "gold_n", "gold_gap", "gold_visible_frac",
                  "gold_direct_frac", "gold_min_hops", "gold_max_hops",
                  "pred", "gold", "correct", "p_gold", "margin", "entropy", "sec"]
        wr = csv.DictWriter(fh, fieldnames=fields)
        wr.writeheader()
        for p, item in zip(test_preds, encode_all(test_rows)):
            r = item["row"]
            wr.writerow({
                "id": r["id"], "base_program_id": r["base_program_id"],
                "pair_id": r["pair_id"], "twin": r["twin"], "variant": r["variant"],
                "split": r["split"], "distance_target": r["distance_target"],
                "distance_tokens": r["distance_tokens"], "family": r["family"],
                "group": str(r["distance_target"]), "style": "completion",
                "mode": mode, "n_tokens": item["n"],
                "n_code_tokens": item["n_code"], "connections": "",
                "conn_frac": "", "layers": 36, "gold_n": len(item["gold"]),
                "gold_gap": (item["n"] - 1 - min(item["gold"])) if item["gold"] else "",
                "gold_visible_frac": "", "gold_direct_frac": "",
                "gold_min_hops": "", "gold_max_hops": "",
                "pred": p["pred"], "gold": p["gold"], "correct": p["correct"],
                "p_gold": f"{p['p_gold']:.6f}", "margin": "", "entropy": "", "sec": "",
            })
    with (out / "val_history.csv").open("w", newline="", encoding="utf-8") as fh:
        wr = csv.DictWriter(fh, fieldnames=list(history[0].keys()))
        wr.writeheader()
        wr.writerows(history)
    command = " ".join(shlex.quote(x) for x in sys.argv)
    (out / "command.txt").write_text(command + "\n", encoding="utf-8")
    model.save_pretrained(out / "adapter")
    adapter_dir = out / "adapter"
    adapter_files = sorted(adapter_dir.glob("adapter_model.*"))
    adapter_sha = (hashlib.sha256(adapter_files[0].read_bytes()).hexdigest()
                   if adapter_files else "")
    metrics = {"model": a.model, "data_dir": a.data_dir.as_posix(),
               "adapter": adapter_dir.as_posix(), "adapter_sha256": adapter_sha,
               "mask": a.mask, "mode": mode, "window": a.window,
               "distances": a.distances, "train_instances": len(train_rows),
               "val_instances": len(val_rows), "test_instances": len(test_rows),
               "epochs": a.epochs, "lr": a.lr, "r": a.r, "alpha": a.alpha,
               "seed": a.seed, "grad_accum": a.grad_accum,
               "grad_checkpoint": a.grad_checkpoint,
               "label_shuffle": a.label_shuffle, "command": command,
               "selected_epoch": best["epoch"], "val_pair_acc": best["pair"],
               "test": test, "out": out.as_posix()}
    with (out / "metrics.json").open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(metrics, indent=2) + "\n")
    print("wrote", out, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
