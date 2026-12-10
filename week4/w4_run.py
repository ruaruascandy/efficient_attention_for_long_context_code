"""Week-4 frozen baseline on the paired counterfactual data.

Same model surface as Week 3 (frozen Qwen, completion prompt, 10-way digit
readout); the difference is the data: every twin pair differs by one remote
digit, so a model that cannot read that digit cannot get both twins right.

    python w4_run.py --model /data/models/Qwen2.5-Coder-3B-Instruct \
        --data-dir data --split paired_test \
        --modes full,window=64,local_global=64:first:4,block=4,gold_union=64 \
        --out results/frozen_3b

Modes are Week-3's recipe language (see week3/w3_run.py):
    full | window=W | local_global=W:first:K | local_global=W:linestart:S |
    block=L | gold_union=W | analyzer_union=W | random=W;
    analyzer_fwd=W | analyzer_back=W | analyzer_fwd_first4=W |
    analyzer_back_first4=W.

analyzer_* modes use the Week-2 analyzer (deepest dependency-cone nodes) instead
of gold annotations. analyzer_union is the backward-compatible alias for
analyzer_back; the fwd/back and first4 toggles are audited by w4_mask_audit.py.
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import sys
import time
from pathlib import Path

import torch

W4 = Path(__file__).resolve().parent
PROJECT = W4.parent
sys.path.insert(0, str(PROJECT / "week3"))
sys.path.insert(0, str(W4))
import w3_core as core  # noqa: E402
import w3_run as w3  # noqa: E402
import w4_analyzer  # noqa: E402
import w4_masks  # noqa: E402

DEFAULT_MODES = "full,window=64,local_global=64:first:4,block=4,gold_union=64"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="Qwen/Qwen2.5-Coder-3B-Instruct")
    ap.add_argument("--random-model", action="store_true", help="tiny random Qwen2, no weights")
    ap.add_argument("--data-dir", type=Path, default=W4 / "data")
    ap.add_argument("--split", default="paired_test")
    ap.add_argument("--lengths", type=int, nargs="+", default=[0],
                    help="byte_length filter; 0 = all")
    ap.add_argument("--distances", type=int, nargs="+", default=None,
                    help="keep only these distance_target values (for chunked cluster runs)")
    ap.add_argument("--style", default="completion", choices=["completion", "chat"])
    ap.add_argument("--modes", default=DEFAULT_MODES)
    ap.add_argument("--limit", type=int, default=0, help="0 = all")
    ap.add_argument("--dtype", default="bfloat16", choices=["bfloat16", "float16", "float32"])
    ap.add_argument("--attn", default="sdpa", choices=["sdpa", "eager"])
    ap.add_argument("--no-reach", action="store_true", help="skip reachability analysis")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()

    if not a.random_model:
        mp = Path(a.model).expanduser()
        if mp.is_absolute() or a.model.startswith("/"):
            if not mp.exists():
                print(f"model path does not exist: {mp}; pass a directory with config.json "
                      f"or a valid HuggingFace repo id", file=sys.stderr)
                return 2
            a.model = str(mp)

    torch.manual_seed(0)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    dtype = {"bfloat16": torch.bfloat16, "float16": torch.float16, "float32": torch.float32}[a.dtype]

    tok = core.load_tokenizer()
    dids = core.digit_ids(tok)

    rows = [r for r in core.load_split(a.split, a.data_dir)
            if 0 in a.lengths or r["byte_length"] in a.lengths]
    if a.distances:
        rows = [r for r in rows if r["distance_target"] in a.distances]
    if a.limit:
        rows = rows[: a.limit]
    if not rows:
        print(f"no rows in {a.data_dir}/{a.split}.jsonl", file=sys.stderr)
        return 2

    if a.random_model:
        from transformers import Qwen2Config, Qwen2ForCausalLM

        cfg = Qwen2Config(
            vocab_size=len(tok), hidden_size=64, intermediate_size=128,
            num_hidden_layers=2, num_attention_heads=4, num_key_value_heads=2,
            max_position_embeddings=32768, tie_word_embeddings=False,
        )
        model = Qwen2ForCausalLM(cfg).to(device)
        layers = int(cfg.num_hidden_layers)
    else:
        from transformers import AutoModelForCausalLM

        model = AutoModelForCausalLM.from_pretrained(
            a.model, dtype=dtype, attn_implementation=a.attn
        ).to(device)
        layers = int(model.config.num_hidden_layers)
    model.eval()

    recipes = []
    for spec in a.modes.split(","):
        if spec.startswith("analyzer_"):
            name, _, width = spec.partition("=")
            if not width:
                raise SystemExit(f"missing width in mode: {spec}")
            back = name in ("analyzer_union", "analyzer_back", "analyzer_back_first4")
            first4 = name in ("analyzer_fwd_first4", "analyzer_back_first4")
            if name not in ("analyzer_union", "analyzer_fwd", "analyzer_back",
                            "analyzer_fwd_first4", "analyzer_back_first4"):
                raise SystemExit(f"unknown analyzer mode: {spec}")
            recipes.append(("analyzer", {"w": int(width), "first4": first4,
                                         "back": back, "label": spec}))
        else:
            recipes.append(w3.parse_mode(spec))
    labels = [r[1]["label"] if r[0] == "analyzer" else w3.mode_label(r) for r in recipes]
    a.out.mkdir(parents=True, exist_ok=True)
    per_item = a.out / "per_item.csv"
    fields = ["id", "base_program_id", "pair_id", "twin", "variant",
              "split", "distance_target", "distance_tokens", "family", "group",
              "style", "mode", "n_tokens", "n_code_tokens", "connections", "conn_frac",
              "layers", "reach_measured", "gold_n", "gold_gap", "gold_visible_frac", "gold_direct_frac",
              "gold_min_hops", "gold_max_hops",
              "pred", "gold", "correct", "p_gold", "margin", "entropy", "sec"]
    t0 = time.time()
    skipped = 0

    with per_item.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        for k, row in enumerate(rows):
            code = row["code"]
            gold_answer = int(row["answer"])
            spans = row["gold_static_spans"]
            prompt = core.build_prompt(tok, code, a.style)
            ids, offsets = core.encode_prompt(tok, prompt)
            n = len(ids)
            gold_spans = core.span_token_positions(offsets, prompt.code_start, spans)
            gold_tokens = sorted({t for ts in gold_spans for t in ts})
            if not gold_tokens:
                skipped += 1
                continue
            analyzer_tokens = []
            if any(r[0] == "analyzer" for r in recipes):
                analyzer_tokens = w4_analyzer.analyzer_tokens(tok, row, prompt, offsets)
            line_chars = core.line_starts(prompt.text)
            tok_lines = core.char_to_token_starts(line_chars, offsets, 0)

            for ri, recipe in enumerate(recipes):
                # Seed from the program's own seed and the mask width, never from
                # the id string (Week-3 reproducibility fix).
                rand_key = f"{row.get('seed', row['id'])}|{recipe[1].get('w', 0)}"
                if recipe[0] == "analyzer":
                    mask = w4_masks.analyzer_mask(
                        n, recipe[1]["w"], analyzer_tokens, device=device,
                        first4=recipe[1]["first4"], back=recipe[1]["back"])
                else:
                    mask = w3.build_mask(recipe, n, tok_lines, gold_tokens, device,
                                         seed=zlib_crc32(rand_key))
                mode_label = labels[ri]
                t1 = time.time()
                probs, margin, ent = w3.digit_scores(model, ids, mask, device, dids)
                sec = time.time() - t1
                pred = int(probs.argmax())
                vis = {"reach_measured": 0, "gold_n": len(gold_tokens),
                       "gold_visible_frac": "", "gold_direct_frac": "",
                       "gold_min_hops": "", "gold_max_hops": ""}
                if not a.no_reach:
                    gv = core.gold_visibility(mask, gold_tokens, n - 1, layers)
                    vis = {"reach_measured": 1, "gold_n": gv["gold_n"],
                           "gold_visible_frac": gv["gold_visible_frac"],
                           "gold_direct_frac": gv["gold_direct_frac"],
                           "gold_min_hops": gv["gold_min_hops"], "gold_max_hops": gv["gold_max_hops"]}
                writer.writerow({
                    "id": row["id"], "base_program_id": row["base_program_id"],
                    "pair_id": row["pair_id"], "twin": row["twin"], "variant": row["variant"],
                    "split": row["split"], "distance_target": row["distance_target"],
                    "distance_tokens": row["distance_tokens"], "family": row["family"],
                    "group": str(row["distance_target"]), "style": a.style,
                    "mode": mode_label, "n_tokens": n,
                    "n_code_tokens": sum(1 for s, e in offsets if e > s and s >= prompt.code_start
                                         and e <= prompt.code_end),
                    "connections": core.connection_count(mask),
                    "conn_frac": core.connection_count(mask) / (n * (n + 1) / 2),
                    "layers": layers,
                    "gold_gap": (n - 1 - min(gold_tokens)) if gold_tokens else "",
                    **vis,
                    "pred": pred, "gold": gold_answer, "correct": int(pred == gold_answer),
                    "p_gold": float(probs[gold_answer]), "margin": margin,
                    "entropy": ent, "sec": sec,
                })
            if (k + 1) % 20 == 0:
                print(f"  {k + 1}/{len(rows)} items, {time.time() - t0:.0f}s", flush=True)

    # summary: per distance and overall, per mode -------------------------------
    agg = collections.defaultdict(lambda: {"n": 0, "correct": 0, "conn": 0.0, "vis": 0.0,
                                            "direct": 0.0, "gap": 0.0, "tok": 0.0,
                                            "reach": 0})
    with per_item.open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            for key in (("all", r["mode"]), (r["group"], r["mode"])):
                g = agg[key]
                g["n"] += 1
                g["correct"] += int(r["correct"])
                g["conn"] += float(r["connections"])
                g["reach"] += int(r.get("reach_measured", 0))
                if r["gold_visible_frac"] not in ("", "nan"):
                    g["vis"] += float(r["gold_visible_frac"])
                if r["gold_gap"] not in ("", "nan"):
                    g["gap"] += float(r["gold_gap"])
                if r["gold_direct_frac"] not in ("", "nan"):
                    g["direct"] += float(r["gold_direct_frac"])
                g["tok"] += float(r["n_tokens"])
    summary = a.out / "summary.csv"
    with summary.open("w", newline="", encoding="utf-8") as fh:
        wr = csv.writer(fh)
        wr.writerow(["group", "mode", "n", "n_reach", "accuracy", "wilson_lo", "wilson_hi",
                     "mean_connections", "mean_gold_visible_frac", "mean_gold_direct_frac",
                     "mean_gold_gap", "mean_tokens"])
        for (group, mode), g in sorted(agg.items(), key=lambda kv: (str(kv[0][0]), kv[0][1])):
            lo, hi = core.wilson(g["correct"], g["n"])
            reach = g["reach"]
            vis = f"{g['vis'] / reach:.3f}" if reach else ""
            direct = f"{g['direct'] / reach:.3f}" if reach else ""
            wr.writerow([group, mode, g["n"], reach, f"{g['correct'] / g['n']:.4f}",
                         f"{lo:.4f}", f"{hi:.4f}", f"{g['conn'] / g['n']:.1f}",
                         vis, direct, f"{g['gap'] / g['n']:.1f}", f"{g['tok'] / g['n']:.1f}"])
    meta = {
        "model": a.model, "random_model": a.random_model, "split": a.split,
        "data_dir": str(a.data_dir), "distances": a.distances, "style": a.style,
        "modes": labels, "layers": layers,
        "dtype": a.dtype, "attn": a.attn, "device": device,
        "torch": torch.__version__, "items": len(rows), "skipped": skipped,
        "seconds": round(time.time() - t0, 1),
        "item_seconds": round((time.time() - t0) / max(1, len(rows) * len(recipes)), 3),
    }
    (a.out / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(json.dumps(meta, indent=2))
    return 0


def zlib_crc32(text: str) -> int:
    import zlib

    return zlib.crc32(text.encode())


if __name__ == "__main__":
    raise SystemExit(main())
