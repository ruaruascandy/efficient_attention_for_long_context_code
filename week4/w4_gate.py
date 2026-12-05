"""Week-4 readout gate on the new paired data.

Two quick levels before the long run:

    leak   the program with "# result = <answer>" appended: a competent model
           must copy the digit. If this fails, the prompt/readout is broken and
           the visibility comparison would be uninterpretable.
    full   the same programs, full attention, no hint: a capability check on
           this data (it has a decoy chain, so it is harder than Week-3's needle)

    python w4_gate.py --model /data/models/Qwen2.5-Coder-3B-Instruct --limit 16

gate_pass requires leak >= 0.8. Full is reported, not gated.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import torch

W4 = Path(__file__).resolve().parent
PROJECT = W4.parent
sys.path.insert(0, str(PROJECT / "week3"))
import w3_core as core  # noqa: E402
import w3_run as w3  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--data-dir", type=Path, default=W4 / "data")
    ap.add_argument("--split", default="paired_test")
    ap.add_argument("--limit", type=int, default=16)
    ap.add_argument("--distances", type=int, nargs="+", default=None)
    ap.add_argument("--style", default="completion", choices=["completion", "chat"])
    ap.add_argument("--dtype", default="bfloat16", choices=["bfloat16", "float16", "float32"])
    ap.add_argument("--attn", default="sdpa", choices=["sdpa", "eager"])
    ap.add_argument("--out", type=Path, default=None)
    a = ap.parse_args()

    torch.manual_seed(0)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    dtype = {"bfloat16": torch.bfloat16, "float16": torch.float16, "float32": torch.float32}[a.dtype]
    tok = core.load_tokenizer()
    dids = core.digit_ids(tok)

    rows = core.load_split(a.split, a.data_dir)
    if a.distances:
        rows = [r for r in rows if r["distance_target"] in a.distances]
    rows = rows[: a.limit]
    if not rows:
        print("no rows selected", file=sys.stderr)
        return 2

    from transformers import AutoModelForCausalLM

    model = AutoModelForCausalLM.from_pretrained(
        a.model, dtype=dtype, attn_implementation=a.attn).to(device).eval()

    def predict(code: str) -> tuple[int, float]:
        prompt = core.build_prompt(tok, code, a.style)
        ids, _ = core.encode_prompt(tok, prompt)
        probs, _, _ = w3.digit_scores(model, ids, core.mask_full(len(ids), device), device, dids)
        return int(probs.argmax()), probs

    report = {"model": a.model, "split": a.split, "limit": a.limit,
              "distances": a.distances, "device": device, "levels": {}}
    per_level = {}
    for level in ("leak", "full"):
        preds, golds, p_gold = [], [], []
        for r in rows:
            code = r["code"]
            if level == "leak":
                code = code.rstrip("\n") + f"\n# result = {r['answer']}\n"
            pred, probs = predict(code)
            preds.append(pred)
            golds.append(int(r["answer"]))
            p_gold.append(float(probs[int(r["answer"])]))
        k = sum(int(p == g) for p, g in zip(preds, golds))
        lo, hi = core.wilson(k, len(rows))
        report["levels"][level] = {
            "n": len(rows), "correct": k, "accuracy": k / len(rows),
            "wilson": [round(lo, 4), round(hi, 4)],
            "mean_p_gold": sum(p_gold) / len(p_gold),
            "pred_hist": {str(d): preds.count(d) for d in range(10)},
        }
        per_level[level] = (preds, golds)
        print(f"{level:5s} n={len(rows):3d} acc={k / len(rows):.3f} "
              f"wilson=[{lo:.2f},{hi:.2f}] mean_p_gold={report['levels'][level]['mean_p_gold']:.3f}")

    # pair accuracy under full attention: both twins correct
    full_pred = {r["id"]: p for r, p in zip(rows, per_level["full"][0])}
    pairs: dict[str, dict[int, int]] = {}
    for r in rows:
        pairs.setdefault(r["pair_id"], {})[int(r["twin"])] = full_pred[r["id"]]
    complete = [v for v in pairs.values() if len(v) == 2]
    # a pair counts only when both predictions equal both answers
    answers: dict[str, dict[int, int]] = {}
    for r in rows:
        answers.setdefault(r["pair_id"], {})[int(r["twin"])] = int(r["answer"])
    both = sum(1 for pid, v in pairs.items()
               if len(v) == 2 and all(v[t] == answers[pid][t] for t in v))
    report["full_pair"] = {"pairs": len(complete),
                           "both_correct": both,
                           "pair_accuracy": both / len(complete) if complete else float("nan")}
    report["gate_pass"] = report["levels"]["leak"]["accuracy"] >= 0.8
    print(f"pair  n={len(complete):3d} both={both} pair_accuracy="
          f"{report['full_pair']['pair_accuracy']:.3f}  (full attention)")
    print(f"\ngate_pass={report['gate_pass']}")
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        with a.out.open("w", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(report, indent=2) + "\n")
        print("wrote", a.out)
    if not report["gate_pass"]:
        print("STOP: the model cannot copy a visible answer digit; fix the prompt/readout first.")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
