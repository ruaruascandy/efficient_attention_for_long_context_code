"""Week-4 binding diagnostic: are candidate names, not the remote digit, the bottleneck?

The Week-4 frozen baseline asked one question: when the model gets an item
wrong under full attention, is it because

    (A) it cannot find the definition among hundreds of look-alike n<6-digit>
        filler names, or
    (B) it finds the definition but binds to the wrong candidate chain?

This script isolates (B). On the same programs it renames ONLY the two candidate
variables (the two chain lines) to x<digits> / y<digits>, keeping the definition,
every filler line, the remote digit and all token positions unchanged. Exactly
three token ids change (the queried candidate appears twice, the other once).
Half the base programs get x for candidate A, half get y, so a prefix cannot
become a positional cue.

    python w4_bind.py --model /data/models/Qwen2.5-Coder-3B-Instruct
    python w4_bind.py --model ... --distances 450 1646 --bases 16 --seed 42

--bases is sampled PER DISTANCE (fresh Random(seed) for each), so the per-distance
numbers are directly comparable to the earlier one-distance runs.

Metrics per condition (original / renamed), on full attention:

    single correct /N          ordinary accuracy
    both twins correct /P      pair accuracy: the twin pair with different answers
    answered other candidate   prediction equals the *other* query variant's value
                               (i.e. the decoy chain was evaluated); chance ~N/10

Interpretation:
    renamed higher + other-candidate lower  -> binding problem; rename candidates
    renamed about the same                  -> the bottleneck is finding the
                                               definition among filler names
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
from collections import defaultdict
from pathlib import Path

W4 = Path(__file__).resolve().parent
PROJECT = W4.parent
sys.path.insert(0, str(PROJECT / "week3"))
sys.path.insert(0, str(PROJECT / "week1"))
import w3_core as core  # noqa: E402

CANDIDATE = re.compile(r"^n\d{6}$")


def parse_candidates(code: str) -> tuple[str, str]:
    """The last three lines are chain A, chain B and the query; return A and B names."""
    lines = code.rstrip("\n").splitlines()
    if len(lines) < 3:
        raise ValueError("program is too short")
    a = lines[-3].split()[0]
    b = lines[-2].split()[0]
    return a, b


def rename_candidates(code: str, a: str, b: str, letter_a: str, letter_b: str) -> str:
    """Replace only the two candidate identifiers, keeping their 6-digit suffix."""
    for name in (a, b):
        if not CANDIDATE.match(name):
            raise ValueError(
                f"candidate {name!r} is not n-prefixed; run this on the paired data, "
                "where both candidate chains are n<salt><index> identifiers.")
    mapping = {a: letter_a + a[1:], b: letter_b + b[1:]}
    return re.sub(r"\bn\d{6}\b", lambda m: mapping.get(m.group(0), m.group(0)), code)


def check_rename(row: dict, code: str, renamed: str, tok) -> tuple[list[int], list[int], int]:
    """Assert the rename is semantically and positionally a pure 3-token change.

    Returns (original ids, renamed ids, token position of the remote digit).
    """
    from dataset import interpret  # restricted interpreter, no exec

    answer = int(row["answer"])
    if interpret(code) != answer or interpret(renamed) != answer:
        raise AssertionError(f"{row['id']}: renaming changed the program's answer")
    old, pos = core.encode_prompt(tok, core.build_prompt(tok, code, "completion"))
    new, new_pos = core.encode_prompt(tok, core.build_prompt(tok, renamed, "completion"))
    if pos != new_pos:
        raise AssertionError(f"{row['id']}: token offsets changed")
    diff = sum(i != j for i, j in zip(old, new))
    if diff != 3:
        raise AssertionError(f"{row['id']}: {diff} token ids differ, expected 3")
    remote, = core.span_token_positions(pos, 0, [row["mutated_span"]])[0]
    if old[remote] != new[remote]:
        raise AssertionError(f"{row['id']}: the remote definition digit changed")
    return old, new, remote


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--data-dir", type=Path, default=W4 / "data")
    ap.add_argument("--split", default="paired_train",
                    help="train split keeps the frozen test numbers untouched")
    ap.add_argument("--distances", type=int, nargs="+", default=[450])
    ap.add_argument("--bases", type=int, default=16, help="base programs to sample")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--dtype", default="bfloat16", choices=["bfloat16", "float16", "float32"])
    ap.add_argument("--attn", default="sdpa", choices=["sdpa", "eager"])
    ap.add_argument("--out", type=Path, default=None)
    a = ap.parse_args()

    import torch
    from transformers import AutoModelForCausalLM

    from w3_run import digit_scores

    rows_all = [r for r in core.load_split(a.split, a.data_dir)
                if r["distance_target"] in a.distances]
    by_distance: dict[int, list[str]] = {}
    for r in rows_all:
        by_distance.setdefault(int(r["distance_target"]), [])
        if r["base_program_id"] not in by_distance[int(r["distance_target"])]:
            by_distance[int(r["distance_target"])].append(r["base_program_id"])
    picked_by_distance: dict[int, list[str]] = {}
    for dist in a.distances:
        bases = sorted(by_distance.get(dist, []))
        if not bases:
            raise SystemExit(f"no base programs at distance {dist}")
        k = min(a.bases, len(bases))
        # a fresh Random(seed) per distance reproduces the earlier one-distance runs
        picked_by_distance[dist] = random.Random(a.seed).sample(bases, k)
    picked_set = {b for v in picked_by_distance.values() for b in v}
    rows = [r for r in rows_all if r["base_program_id"] in picked_set]
    expected = 4 * len(picked_set)
    if len(rows) != expected:
        raise AssertionError(f"expected {expected} instances, got {len(rows)}")
    answers = {(r["base_program_id"], r["twin"], r["variant"]): int(r["answer"]) for r in rows}

    tok = core.load_tokenizer()
    digits = core.digit_ids(tok)
    cases = []
    for r in rows:
        cand_a, cand_b = parse_candidates(r["code"])
        # half the base programs (within each distance) get x first, half y first
        dist = int(r["distance_target"])
        order = picked_by_distance[dist]
        letters = ("x", "y") if order.index(r["base_program_id"]) < len(order) // 2 else ("y", "x")
        renamed = rename_candidates(r["code"], cand_a, cand_b, letters[0], letters[1])
        old, new, _ = check_rename(r, r["code"], renamed, tok)
        other_variant = "B" if r["variant"] == "A" else "A"
        cases.append((r, old, new,
                      answers[(r["base_program_id"], r["twin"], other_variant)]))

    torch.manual_seed(0)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    dtype = {"bfloat16": torch.bfloat16, "float16": torch.float16, "float32": torch.float32}[a.dtype]
    model = AutoModelForCausalLM.from_pretrained(
        a.model, dtype=dtype, attn_implementation=a.attn).to(device).eval()
    print(f"model {a.model} on {device}; {len(cases)} instances, "
          f"{len(cases) // 2} twin pairs, distances {a.distances}", flush=True)

    pairs: dict[str, dict[str, list[bool]]] = {s: defaultdict(list) for s in ("original", "renamed")}
    per_case = []
    with torch.inference_mode():
        for r, old, new, other_answer in cases:
            mask = core.mask_full(len(old), device)
            rec = {"id": r["id"], "base_program_id": r["base_program_id"],
                   "distance": int(r["distance_target"]),
                   "pair_id": r["pair_id"], "twin": int(r["twin"]), "variant": r["variant"],
                   "gold": int(r["answer"]), "other_candidate": int(other_answer)}
            for label, ids in (("original", old), ("renamed", new)):
                probs, _, _ = digit_scores(model, ids, mask, device, digits)
                pred = int(probs.argmax())
                key = label + "_pred"
                rec[key] = pred
                pairs[label][r["pair_id"]].append(pred == int(r["answer"]))
            per_case.append(rec)

    both = {}
    for label, groups in pairs.items():
        both[label] = {pid for pid, ok in groups.items() if all(ok)}

    def summarize(cases_d: list[dict]) -> dict:
        out = {}
        for label in ("original", "renamed"):
            groups: dict[str, list[bool]] = defaultdict(list)
            correct = 0
            other = 0
            for c in cases_d:
                ok = c[f"{label}_pred"] == c["gold"]
                groups[c["pair_id"]].append(ok)
                correct += int(ok)
                other += int(c[f"{label}_pred"] == c["other_candidate"])
            out[label] = {
                "instances": len(cases_d),
                "single_correct": correct,
                "pair_both_correct": sum(1 for v in groups.values() if all(v)),
                "pair_total": len(groups),
                "other_candidate_hits": other,
            }
        return out

    by_distance = {}
    for dist in sorted({int(c["distance"]) for c in per_case}):
        cases_d = [c for c in per_case if int(c["distance"]) == dist]
        by_distance[str(dist)] = summarize(cases_d)

    report = {
        "model": a.model, "device": device, "split": a.split, "distances": a.distances,
        "bases_per_distance": {str(d): len(v) for d, v in picked_by_distance.items()},
        "seed": a.seed, "instances": len(cases), "pairs": len(pairs["original"]),
        "conditions": summarize(per_case),
        "by_distance": by_distance,
        "both_newly_correct": sorted(both["renamed"] - both["original"]),
        "both_lost": sorted(both["original"] - both["renamed"]),
        "other_candidate_chance": round(len(cases) / 10.0, 1),
        "per_case": per_case,
    }

    for label in ("original", "renamed"):
        c = report["conditions"][label]
        print(f"{label:8}  single {c['single_correct']}/{c['instances']}  "
              f"pairs {c['pair_both_correct']}/{c['pair_total']}  "
              f"other-candidate {c['other_candidate_hits']}/{c['instances']}")
    print(f"other-candidate chance ~{report['other_candidate_chance']}/{len(cases)}")
    print("both newly correct:", len(report["both_newly_correct"]),
          " both lost:", len(report["both_lost"]))
    for dist, entry in report["by_distance"].items():
        o, rn = entry["original"], entry["renamed"]
        print(f"  distance {dist}: original single {o['single_correct']}/{o['instances']} "
              f"pairs {o['pair_both_correct']}/{o['pair_total']}  ->  renamed "
              f"single {rn['single_correct']}/{rn['instances']} "
              f"pairs {rn['pair_both_correct']}/{rn['pair_total']}")
    if report["both_newly_correct"]:
        print("  e.g.", ", ".join(report["both_newly_correct"][:5]))

    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        with a.out.open("w", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(report, indent=2) + "\n")
        print("wrote", a.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
