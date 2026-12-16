"""Harder two-hop, query-switched synthetic task for Week-5 cross-task validation.

Each base program has two remote definitions in one chain and two local
continuation branches:

    n<...> = d                         # remote definition A
    ... fillers ...
    n<...> = n<...> + p                # remote definition B (second hop)
    ... fillers ...
    n<...> = n<...> + q                # local chain A
    n<...> = n<...> - r                # local chain B
    result = n<...>                     # query A or query B

The query switches between the two local chains; both query variants need both
remote definitions.  Twin programs differ in exactly one digit of definition A
and therefore have different answers.  Remote evidence is two lines (a two-hop
cone), unlike the one-line remote evidence of Week 4's paired task.

Limitation: query A and query B require the same two remote definitions; this
task studies multi-hop remote evidence and sink geometry, not query-conditioned
selection of different remote evidence groups (left to Week 6).

The generator's ``--filler-prefix n`` gives uniform naming; ``d`` marks filler
identifiers only, mirroring the Week-4 n/d contrast.  Distances are measured in
Qwen tokens from the readout to the nearest remote evidence (definition B).
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

from w5_common import W5, core, encode_ids, write_json, write_jsonl

MAX_INDEX = 999


def name_for(salt: int, idx: int) -> str:
    if idx > MAX_INDEX:
        raise AssertionError(f"identifier index {idx} does not fit the 3-digit scheme")
    return f"n{int(salt):03d}{int(idx):03d}"


def make_values(rng: random.Random) -> tuple[int, int, int, int, int]:
    d0 = rng.randint(3, 5)
    p = rng.randint(1, 2)
    q = rng.randint(1, 2)
    r = rng.randint(1, 2)
    return d0, p, q, r, d0 - 1


def assemble(seed: int, salt: int, values: tuple[int, int, int, int],
             prefix_n: int, gap1_n: int, gap2_n: int, variant: str,
             filler_prefix: str = "n") -> tuple[str, dict]:
    """Build one program. Values are (d, p, q, r); variant is A or B."""
    if filler_prefix not in ("n", "d"):
        raise ValueError(f"unsupported filler prefix: {filler_prefix!r}")
    if variant not in ("A", "B"):
        raise ValueError(variant)
    rng = random.Random(f"w5h-fillers-{seed}")
    d, p, q, r = values
    idx = 0
    parts: list[str] = []

    def position() -> int:
        return len("".join(parts).encode())

    def filler_line() -> None:
        nonlocal idx
        parts.append(f"{filler_prefix}{int(salt):03d}{idx:03d} = {rng.randint(0, 9)}\n")
        idx += 1

    for _ in range(prefix_n):
        filler_line()
    na = name_for(salt, idx); idx += 1
    nd_a_line = f"{na} = {d}\n"
    a_start = position()
    parts.append(nd_a_line)
    for _ in range(gap1_n):
        filler_line()
    nb = name_for(salt, idx); idx += 1
    nd_b_line = f"{nb} = {na} + {p}\n"
    b_start = position()
    parts.append(nd_b_line)
    for _ in range(gap2_n):
        filler_line()
    ca = name_for(salt, idx); idx += 1
    cb = name_for(salt, idx); idx += 1
    chain_a_line = f"{ca} = {nb} + {q}\n"
    chain_b_line = f"{cb} = {nb} - {r}\n"
    ca_start = position()
    parts.append(chain_a_line)
    cb_start = position()
    parts.append(chain_b_line)
    query_line = f"result = {ca}\n" if variant == "A" else f"result = {cb}\n"
    parts.append(query_line)
    code = "".join(parts)
    digit_off = len(f"{na} = ".encode())
    return code, {
        "a": [a_start, a_start + len(nd_a_line.rstrip("\n").encode())],
        "b": [b_start, b_start + len(nd_b_line.rstrip("\n").encode())],
        "chain_a": [ca_start, ca_start + len(chain_a_line.rstrip("\n").encode())],
        "chain_b": [cb_start, cb_start + len(chain_b_line.rstrip("\n").encode())],
        "digit_a": [a_start + digit_off, a_start + digit_off + 1],
        "chain": ([ca_start, ca_start + len(chain_a_line.rstrip("\n").encode())]
                  if variant == "A" else
                  [cb_start, cb_start + len(chain_b_line.rstrip("\n").encode())]),
    }


def gold_gap(tok, code: str, span: list[int]) -> int:
    prompt = core.build_prompt(tok, code, "completion")
    ids, offsets = core.encode_prompt(tok, prompt)
    hits = [t for ts in core.span_token_positions(offsets, prompt.code_start, [span])
            for t in ts]
    if not hits:
        raise AssertionError("evidence span maps to no token")
    return len(ids) - 1 - min(hits)


def tokens_per_filler(tok, seed: int, salt: int, values, prefix_n: int, gap1_n: int,
                      filler_prefix: str) -> float:
    def code_with(k: int) -> str:
        return assemble(seed, salt, values, prefix_n, gap1_n, k, "A", filler_prefix)[0]

    n0 = len(encode_ids(tok, code_with(0)))
    n12 = len(encode_ids(tok, code_with(12)))
    return max(1.0, (n12 - n0) / 12.0)


def fit_gap(tok, seed: int, salt: int, values, prefix_n: int, gap1_n: int,
            target: int, filler_prefix: str) -> tuple[int, int, str, dict]:
    per = tokens_per_filler(tok, seed, salt, values, prefix_n, gap1_n, filler_prefix)
    gap_n = max(1, round(target / per))
    best = None
    for _ in range(8):
        code, spans = assemble(seed, salt, values, prefix_n, gap1_n, gap_n, "A", filler_prefix)
        got = gold_gap(tok, code, spans["b"])
        if best is None or abs(got - target) < abs(best[0] - target):
            best = (got, gap_n, code, spans)
        if abs(got - target) <= max(6, 0.01 * target):
            break
        gap_n = max(1, gap_n + round((target - got) / per))
    got, gap_n, code, spans = best
    return gap_n, got, code, spans


def build_base(seed: int, distance: int, tok, filler_prefix: str = "n") -> dict:
    rng_names = random.Random(f"w5h-names-{seed}")
    rng_vals = random.Random(f"w5h-values-{seed}")
    salt = rng_names.randint(0, 999)
    d0, p, q, r, d1 = make_values(rng_vals)
    prefix_n = rng_vals.randint(1, 20)
    gap1_n = rng_vals.randint(1, 20)
    gap2_n, _, _, _ = fit_gap(tok, seed, salt, (d0, p, q, r), prefix_n, gap1_n,
                              distance, filler_prefix)
    instances = []
    for twin, d in enumerate((d0, d1)):
        for variant in ("A", "B"):
            code, spans = assemble(seed, salt, (d, p, q, r), prefix_n, gap1_n,
                                   gap2_n, variant, filler_prefix)
            answer = (d + p + q) if variant == "A" else (d + p - r)
            dist_tokens = gold_gap(tok, code, spans["b"])
            far_tokens = gold_gap(tok, code, spans["a"])
            instances.append({
                "id": f"w5h_d{distance}_b{seed % 100000:05d}_q{variant}_t{twin}",
                "base_program_id": f"w5h_d{distance}_b{seed % 100000:05d}",
                "pair_id": f"w5h_d{distance}_b{seed % 100000:05d}_q{variant}",
                "twin": twin, "variant": variant, "seed": seed, "salt": salt,
                "distance_target": distance, "distance_tokens": dist_tokens,
                "far_evidence_tokens": far_tokens,
                "prefix_lines": prefix_n, "gap1_lines": gap1_n, "gap2_lines": gap2_n,
                "values": [d0, p, q, r, d1], "d_value": d,
                "code": code, "target": "result", "answer": answer,
                "byte_length": len(code.encode()),
                "gold_static_spans": [list(spans["a"]), list(spans["b"])],
                "evidence_spans": [list(spans["a"]), list(spans["b"]),
                                   list(spans["chain_a"]), list(spans["chain_b"])],
                "mutated_span": list(spans["digit_a"]),
                "family": "hard_chain2", "hops": 2, "split": None,
            })
    return {"base_program_id": instances[0]["base_program_id"], "seed": seed,
            "salt": salt, "distance_target": distance,
            "values": [d0, p, q, r, d1], "instances": instances}


def generate_rows(distances: list[int], per_distance: int, train_frac: float, tok,
                  filler_prefix: str = "n") -> tuple[list[dict], list[dict]]:
    bases, rows = [], []
    for distance in distances:
        for i in range(per_distance):
            seed = distance * 1_000_000 + 500_000 + i
            base = build_base(seed, distance, tok, filler_prefix=filler_prefix)
            split = "train" if i < round(per_distance * train_frac) else "test"
            for inst in base["instances"]:
                inst["split"] = split
            bases.append(base)
            rows.extend(base["instances"])
    return bases, rows


def validate(rows: list[dict], tok=None, interpret=None) -> None:
    if interpret is None:
        from dataset import interpret as _interpret
        interpret = _interpret
    by_pair: dict[str, list[dict]] = {}
    for row in rows:
        by_pair.setdefault(row["pair_id"], []).append(row)
    for pid, pair in by_pair.items():
        if len(pair) != 2:
            raise AssertionError(f"{pid}: expected 2 twins, got {len(pair)}")
        t0, t1 = sorted(pair, key=lambda x: x["twin"])
        if t0["answer"] == t1["answer"]:
            raise AssertionError(f"{pid}: twin answers are equal")
        c0, c1 = t0["code"], t1["code"]
        if len(c0) != len(c1):
            raise AssertionError(f"{pid}: twin byte lengths differ")
        diff = [k for k, (x, y) in enumerate(zip(c0, c1)) if x != y]
        if len(diff) != 1 or not c0[diff[0]].isdigit() or not c1[diff[0]].isdigit():
            raise AssertionError(f"{pid}: twins differ in {len(diff)} bytes")
    for row in rows:
        if int(interpret(row["code"])) != int(row["answer"]):
            raise AssertionError(f"{row['id']}: interpreter label mismatch")
        if not 0 <= int(row["answer"]) <= 9:
            raise AssertionError(f"{row['id']}: answer out of 0..9")
    split_of_base: dict[str, set[str]] = {}
    for row in rows:
        split_of_base.setdefault(row["base_program_id"], set()).add(row["split"])
    if any(len(s) != 1 for s in split_of_base.values()):
        raise AssertionError("base programs straddle splits")
    if tok is not None:
        by_base: dict[str, list[dict]] = {}
        for row in rows:
            by_base.setdefault(row["base_program_id"], []).append(row)
        for bid, inst in by_base.items():
            lengths = {len(encode_ids(tok, x["code"])) for x in inst}
            if len(lengths) != 1:
                raise AssertionError(f"{bid}: token lengths differ {sorted(lengths)}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--distances", type=int, nargs="+", default=[450, 1646, 4051])
    ap.add_argument("--per-distance", type=int, default=60)
    ap.add_argument("--train-frac", type=float, default=0.5)
    ap.add_argument("--filler-prefix", default="n", choices=["n", "d"])
    ap.add_argument("--out", type=Path, default=W5 / "data_hard")
    a = ap.parse_args()
    if not 0.0 < a.train_frac < 1.0:
        raise SystemExit("--train-frac must be in (0, 1)")
    tok = core.load_tokenizer()
    core.digit_ids(tok)
    bases, rows = generate_rows(a.distances, a.per_distance, a.train_frac, tok,
                                filler_prefix=a.filler_prefix)
    validate(rows, tok)
    a.out.mkdir(parents=True, exist_ok=True)
    for split in ("train", "test"):
        write_jsonl(a.out / f"hard_{split}.jsonl", [r for r in rows if r["split"] == split])
    write_jsonl(a.out / "hard_all.jsonl", rows)
    manifest = {
        "generator": "week5/w5_hard.py", "distances": a.distances,
        "per_distance": a.per_distance, "train_frac": a.train_frac,
        "base_programs": len(bases), "instances": len(rows),
        "instances_per_split": {s: sum(r["split"] == s for r in rows) for s in ("train", "test")},
        "bases_per_split": {s: len({r["base_program_id"] for r in rows if r["split"] == s})
                            for s in ("train", "test")},
        "design": "two-hop remote definitions; query switches local chain; twins differ by one digit",
        "filler_prefix": a.filler_prefix, "hops": 2,
        "distance_measure": "Qwen tokens from readout to first token of nearest remote evidence (definition B)",
        "tokenizer": "week3/_ref/tokenizer",
    }
    write_json(a.out / "manifest.json", manifest)
    for distance in a.distances:
        sel = [r for r in rows if r["distance_target"] == distance]
        gaps = sorted(r["distance_tokens"] for r in sel)
        far = sorted(r["far_evidence_tokens"] for r in sel)
        toks = sorted(len(encode_ids(tok, r["code"])) for r in sel)
        print(f"distance={distance:5d} bases={a.per_distance:3d} instances={len(sel):4d} "
              f"near_gap={gaps[0]}-{gaps[-1]} far_gap={far[0]}-{far[-1]} "
              f"code_tokens={toks[0]}-{toks[-1]}")
    print(f"wrote {a.out}/hard_{{train,test,all}}.jsonl  "
          f"bases={manifest['bases_per_split']} instances={manifest['instances']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
