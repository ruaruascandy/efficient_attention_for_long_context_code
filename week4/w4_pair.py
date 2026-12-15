"""Week-4 paired counterfactual data.

Each base program is a one-hop arithmetic task with one remote definition:

    n482003 = 4            <- the only remote number (the gold evidence)
    n482004 = 6            <- filler line; d-prefixed only in the n/d contrast
    n482009 = n482003 + 2  <- chain A: used by query A, visible in a 64-token window
    n482010 = n482003 - 1  <- chain B: decoy here, used by query B
    result = n482009       <- query variant A (variant B: result = n482010)

A twin pair is byte-identical except for the single digit in the definition line.
The two twins therefore have different answers while every visible name, every
filler line and the whole layout stay the same. A model that cannot read the
remote digit cannot answer both twins correctly.

Naming. Every identifier is n<3-digit salt><3-digit index>, and the index is
shared: each generated assignment increments it once, filler or evidence. This
is the original uniform naming and the main baseline data (data/).

Two controlled naming contrasts are kept separate from that baseline:

  x/y  rename ONLY the two candidate chains (w4_bind.py). Answers "does
       separating the two candidates help?"
  n/d  run the generator with --filler-prefix d. Only the first character of
       filler identifiers changes and the numbering is untouched, so replacing
       that d with n reproduces the baseline code byte for byte (asserted in
       test_week4). Answers "does marking filler lines help locate the remote
       definition?"

Both contrasts are compared against the same original data, never against each
other. The salt comes from the *names* stream and the values from a separate
*values* stream, so a name never exposes the seed, the step or the digit.
Motivation: on 1.5B, marking fillers lifted single accuracy from 62.5% to 100%
(450-token gap) and 31% to 94% (4,051); the x/y contrast on 3B lifted twin-pair
accuracy from 12.5% to 31.3% (450), 6.3% to 40.6% (1646) and 18.8% to 28.1%
(4051). The definition's line position stays random.

Splits are made by base program: both twins and both query variants of a base
program always land in the same split (train or test).

    python w4_pair.py --distances 450 1646 4051 --per-distance 60 --out data
    python w4_pair.py --distances 450 --per-distance 3 --out data_smoke   # smoke

Outputs (in --out):
    paired_train.jsonl  paired_test.jsonl  paired_all.jsonl  manifest.json
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

W4 = Path(__file__).resolve().parent
PROJECT = W4.parent
sys.path.insert(0, str(PROJECT / "week3"))
import w3_core as core  # noqa: E402

DISTANCES_DEFAULT = [450, 1646, 4051]
MAX_INDEX = 999


# ---------------------------------------------------------------- program pieces
def name_for(salt: int, idx: int) -> str:
    """Structured, value-free identifier: n<3-digit salt><3-digit index>."""
    if idx > MAX_INDEX:
        raise AssertionError(f"identifier index {idx} does not fit the 3-digit scheme")
    return f"n{int(salt):03d}{int(idx):03d}"


def make_values(rng: random.Random) -> tuple[int, int, int, int]:
    """Return (d0, p, q, d1): twin answers are (d+p, d+p-1) and (d-q, d-q-1)."""
    d0 = rng.randint(3, 6)
    p = rng.randint(1, 2)
    q = rng.randint(1, 2)
    d1 = d0 - 1
    return d0, p, q, d1


def assemble(seed: int, salt: int, values: tuple[int, ...],
             prefix_n: int, gap_n: int, variant: str, filler_prefix: str = "n") -> tuple[str, dict]:
    """Build one code string and the spans needed downstream.

    The layout is:
        prefix fillers | definition | gap fillers | chain A | chain B | query
    Every identifier is <filler_prefix><3-digit salt><3-digit index>, and the
    index is shared: each generated assignment increments it once, filler or
    evidence. With filler_prefix="n" (default) this is exactly the original
    uniform naming. With filler_prefix="d" the fillers change only their first
    character; replacing that d back with n reproduces the original code byte
    for byte (asserted in test_week4). The definition's position stays random.
    """
    rng = random.Random(f"fillers-{seed}")
    d, p, q = values
    idx = 0
    parts: list[str] = []

    def filler_line() -> None:
        nonlocal idx
        parts.append(f"{filler_prefix}{int(salt):03d}{idx:03d} = {rng.randint(0, 9)}\n")
        idx += 1

    for _ in range(prefix_n):
        filler_line()
    nd = name_for(salt, idx)
    idx += 1
    d_line = f"{nd} = {d}\n"
    d_start = len("".join(parts).encode())
    parts.append(d_line)
    for _ in range(gap_n):
        filler_line()
    na = name_for(salt, idx)
    idx += 1
    nb = name_for(salt, idx)
    idx += 1
    a_line = f"{na} = {nd} + {p}\n"
    b_line = f"{nb} = {nd} - {q}\n"
    a_start = len("".join(parts).encode())
    parts.append(a_line)
    b_start = len("".join(parts).encode())
    parts.append(b_line)
    query = f"result = {na}\n" if variant == "A" else f"result = {nb}\n"
    parts.append(query)
    code = "".join(parts)

    d_span = [d_start, d_start + len(d_line.rstrip("\n").encode())]
    digit_off = len(f"{nd} = ".encode())
    spans = {
        "d": d_span,
        "digit": [d_start + digit_off, d_start + digit_off + 1],
        "chain": [a_start, a_start + len(a_line.rstrip("\n").encode())] if variant == "A"
        else [b_start, b_start + len(b_line.rstrip("\n").encode())],
        "a": [a_start, a_start + len(a_line.rstrip("\n").encode())],
        "b": [b_start, b_start + len(b_line.rstrip("\n").encode())],
    }
    return code, spans


# ------------------------------------------------------------------ token geometry
def gold_gap(tok, code: str, span: list[int]) -> int:
    """Readout gap in Qwen tokens: n-1 - first token of the span."""
    prompt = core.build_prompt(tok, code, "completion")
    ids, offsets = core.encode_prompt(tok, prompt)
    hits = [t for ts in core.span_token_positions(offsets, prompt.code_start, [span]) for t in ts]
    if not hits:
        raise AssertionError("gold span maps to no token")
    return len(ids) - 1 - min(hits)


def tokens_per_filler(tok, seed: int, salt: int, values: tuple[int, ...],
                      prefix_n: int = 1, filler_prefix: str = "n") -> float:
    """Average Qwen tokens added by one filler line, measured over 12 lines."""
    def code_with(k: int) -> str:
        return assemble(seed, salt, values, prefix_n, k, "A", filler_prefix=filler_prefix)[0]

    n0 = len(tok.encode(code_with(0), add_special_tokens=False))
    n12 = len(tok.encode(code_with(12), add_special_tokens=False))
    return max(1.0, (n12 - n0) / 12.0)


def fit_gap(tok, seed: int, salt: int, values: tuple[int, ...],
            prefix_n: int, target: int, variant: str, filler_prefix: str = "n") -> tuple[int, int, str, dict]:
    """Choose the gap-line count whose measured token gap is closest to target."""
    per = tokens_per_filler(tok, seed, salt, values, prefix_n, filler_prefix)
    gap_n = max(1, round(target / per))
    best = None
    for _ in range(7):
        code, spans = assemble(seed, salt, values, prefix_n, gap_n, variant,
                               filler_prefix=filler_prefix)
        got = gold_gap(tok, code, spans["d"])
        if best is None or abs(got - target) < abs(best[0] - target):
            best = (got, gap_n, code, spans)
        if abs(got - target) <= max(6, 0.01 * target):
            break
        gap_n = max(1, gap_n + round((target - got) / per))
    got, gap_n, code, spans = best
    return gap_n, got, code, spans


# ------------------------------------------------------------------------- one base
def build_base(seed: int, distance: int, tok, filler_prefix: str = "n") -> dict:
    rng_names = random.Random(f"names-{seed}")
    rng_vals = random.Random(f"values-{seed}")
    salt = rng_names.randint(0, 999)
    d0, p, q, d1 = make_values(rng_vals)
    prefix_n = rng_vals.randint(1, 40)

    # Calibrate once on variant A, twin 0; the twin swaps one digit, so the
    # token geometry is identical.
    # Calibrate the layout with the uniform names so both variants keep exactly
    # the same filler lines; the n/d contrast changes only the first character.
    gap_n, _, _, _ = fit_gap(tok, seed, salt, (d0, p, q), prefix_n, distance, "A")
    if filler_prefix not in ("n", "d"):
        raise ValueError(f"unsupported filler prefix: {filler_prefix!r}")

    instances = []
    for twin, d in enumerate((d0, d1)):
        for variant in ("A", "B"):
            code, spans = assemble(seed, salt, (d, p, q), prefix_n, gap_n, variant,
                                   filler_prefix=filler_prefix)
            gap = gold_gap(tok, code, spans["d"])
            answer = (d + p) if variant == "A" else (d - q)
            instances.append({
                "id": f"w4_d{distance}_b{seed % 100000:05d}_q{variant}_t{twin}",
                "base_program_id": f"w4_d{distance}_b{seed % 100000:05d}",
                "pair_id": f"w4_d{distance}_b{seed % 100000:05d}_q{variant}",
                "twin": twin,
                "variant": variant,
                "seed": seed,
                "salt": salt,
                "distance_target": distance,
                "distance_tokens": gap,
                "prefix_lines": prefix_n,
                "gap_lines": gap_n,
                "d_value": d,
                "code": code,
                "target": "result",
                "answer": answer,
                "byte_length": len(code.encode()),
                "gold_static_spans": [list(spans["d"])],
                "evidence_spans": [list(spans["d"]), list(spans["chain"])],
                "mutated_span": list(spans["digit"]),
                "family": "paired",
                "split": None,
            })
    return {
        "base_program_id": instances[0]["base_program_id"],
        "seed": seed,
        "salt": salt,
        "distance_target": distance,
        "values": [d0, p, q, d1],
        "instances": instances,
    }


def write_jsonl(path: Path, rows: list[dict]) -> None:
    # newline="\n" keeps the checked-in bytes identical on Windows and Linux
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(json.dumps(r, sort_keys=True) + "\n")


# --------------------------------------------------------------------------- driver
def generate_rows(distances: list[int], per_distance: int, train_frac: float, tok,
                  filler_prefix: str = "n") -> tuple[list[dict], list[dict]]:
    """Build every base program and instance, assigning splits by base program."""
    bases, rows = [], []
    for distance in distances:
        for i in range(per_distance):
            seed = distance * 1_000_000 + i
            base = build_base(seed, distance, tok, filler_prefix=filler_prefix)
            split = "train" if i < round(per_distance * train_frac) else "test"
            for inst in base["instances"]:
                inst["split"] = split
            bases.append(base)
            rows.extend(base["instances"])
    return bases, rows


def validate(rows: list[dict], tok=None) -> None:
    """Hard invariants: twins differ in exactly one digit; answers differ; splits disjoint."""
    by_pair: dict[str, list[dict]] = {}
    for r in rows:
        by_pair.setdefault(r["pair_id"], []).append(r)
    for pid, pair in by_pair.items():
        if len(pair) != 2:
            raise AssertionError(f"{pid}: expected 2 twins, got {len(pair)}")
        a0, a1 = sorted(pair, key=lambda r: r["twin"])
        if a0["answer"] == a1["answer"]:
            raise AssertionError(f"{pid}: twin answers are equal")
        c0, c1 = a0["code"], a1["code"]
        if len(c0) != len(c1):
            raise AssertionError(f"{pid}: twin byte lengths differ")
        diff = [k for k, (x, y) in enumerate(zip(c0, c1)) if x != y]
        if len(diff) != 1 or not c0[diff[0]].isdigit() or not c1[diff[0]].isdigit():
            raise AssertionError(f"{pid}: twins differ in {len(diff)} bytes, expected one digit")
    split_of_base: dict[str, set[str]] = {}
    for r in rows:
        split_of_base.setdefault(r["base_program_id"], set()).add(r["split"])
    bad = {b: s for b, s in split_of_base.items() if len(s) != 1}
    if bad:
        raise AssertionError(f"base programs straddle splits: {list(bad)[:3]}")
    if tok is not None:  # twins and query variants must be the same sequence length
        by_base: dict[str, list[dict]] = {}
        for r in rows:
            by_base.setdefault(r["base_program_id"], []).append(r)
        for bid, inst in by_base.items():
            lens = {len(tok.encode(r["code"], add_special_tokens=False)) for r in inst}
            if len(lens) != 1:
                raise AssertionError(f"{bid}: instances tokenize to different lengths {sorted(lens)}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--distances", type=int, nargs="+", default=DISTANCES_DEFAULT)
    ap.add_argument("--per-distance", type=int, default=60,
                    help="base programs per distance; 4 instances each (2 twins x 2 queries)")
    ap.add_argument("--train-frac", type=float, default=0.5)
    ap.add_argument("--filler-prefix", default="n", choices=["n", "d"],
                    help="n = uniform naming (main baseline); d = fillers marked, "
                         "same numbering (the n/d contrast)")
    ap.add_argument("--out", type=Path, default=W4 / "data")
    a = ap.parse_args()

    if not 0.0 < a.train_frac < 1.0:
        raise SystemExit("--train-frac must be in (0, 1)")
    tok = core.load_tokenizer()
    core.digit_ids(tok)  # fail early if the readout surface is broken

    bases, rows = generate_rows(a.distances, a.per_distance, a.train_frac, tok,
                                filler_prefix=a.filler_prefix)
    validate(rows, tok)
    split_of_base: dict[str, set[str]] = {}
    for r in rows:
        split_of_base.setdefault(r["base_program_id"], set()).add(r["split"])

    a.out.mkdir(parents=True, exist_ok=True)
    for split in ("train", "test"):
        write_jsonl(a.out / f"paired_{split}.jsonl", [r for r in rows if r["split"] == split])
    write_jsonl(a.out / "paired_all.jsonl", rows)

    manifest = {
        "generator": "week4/w4_pair.py",
        "distances": a.distances,
        "per_distance": a.per_distance,
        "train_frac": a.train_frac,
        "base_programs": len(bases),
        "instances": len(rows),
        "instances_per_split": {s: sum(r["split"] == s for r in rows) for s in ("train", "test")},
        "bases_per_split": {s: len({r["base_program_id"] for r in rows if r["split"] == s})
                            for s in ("train", "test")},
        "design": "1-hop; remote definition; twins differ by one digit; 2 query variants",
        "filler_prefix": a.filler_prefix,
        "naming": "n<3-digit salt><3-digit index> with a shared counter; "
                  "filler_prefix=d marks filler lines only",
        "tokenizer": "week3/_ref/tokenizer",
    }
    with (a.out / "manifest.json").open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(manifest, indent=2) + "\n")

    for distance in a.distances:
        sel = [r for r in rows if r["distance_target"] == distance]
        gaps = sorted(r["distance_tokens"] for r in sel)
        toks = sorted(len(tok.encode(r["code"], add_special_tokens=False)) for r in sel)
        salts = len({r["salt"] for r in sel})
        print(f"distance={distance:5d} bases={a.per_distance:3d} instances={len(sel):4d} "
              f"gap={gaps[0]}-{gaps[-1]} (median {gaps[len(gaps) // 2]}) "
              f"code_tokens={toks[0]}-{toks[-1]} salts={salts}")
    print(f"wrote {a.out}/paired_{{train,test,all}}.jsonl  "
          f"bases={manifest['bases_per_split']} instances={manifest['instances']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
