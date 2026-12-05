"""Week-4 paired counterfactual data.

Each base program is a one-hop arithmetic task with one remote definition:

    vqkzb = 4            <- the only remote number (the gold evidence)
    <filler lines>       <- random count before / after, identical bytes per twin
    vmhdx = vqkzb + 2    <- chain A: used by query A, visible in a 64-token window
    vjwsq = vqkzb - 1    <- chain B: decoy here, used by query B
    result = vmhdx       <- query variant A (variant B: result = vjwsq)

A twin pair is byte-identical except for the single digit in the definition line.
The two twins therefore have different answers while every visible name, every
filler line and the whole layout stay the same. A model that cannot read the
remote digit cannot answer both twins correctly.

Names are random letters only: they do not carry the seed, the step or the
value, so the Week-3 naming shortcut (name = seed % 100000 + step) is gone.
Fillers are generated from a separate RNG stream from the values.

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

LETTERS = "abcdefghijklmnopqrstuvwxyz"
DISTANCES_DEFAULT = [450, 1646, 4051]


# ---------------------------------------------------------------- program pieces
def fresh_name(rng: random.Random, used: set[str]) -> str:
    while True:
        name = "v" + "".join(rng.choices(LETTERS, k=5))
        if name not in used:
            used.add(name)
            return name


def filler(rng: random.Random, used: set[str]) -> str:
    """One irrelevant assignment. Its name is random letters, never a value."""
    name = fresh_name(rng, used)
    return f"{name} = {rng.randint(0, 9)}\n"


def make_values(rng: random.Random) -> tuple[int, int, int, int]:
    """Return (d0, p, q, d1): twin answers are (d+p, d+p-1) and (d-q, d-q-1)."""
    d0 = rng.randint(3, 6)
    p = rng.randint(1, 2)
    q = rng.randint(1, 2)
    d1 = d0 - 1
    return d0, p, q, d1


def assemble(seed: int, names: dict[str, str], values: tuple[int, ...],
             prefix_n: int, gap_n: int, variant: str) -> tuple[str, dict]:
    """Build one code string and the spans needed downstream.

    The layout is:
        prefix fillers | definition | gap fillers | chain A | chain B | query
    """
    rng = random.Random(f"fillers-{seed}")
    used: set[str] = set(names.values())
    d, p, q = values
    nd, na, nb = names["nd"], names["na"], names["nb"]
    parts: list[str] = []
    for _ in range(prefix_n):
        parts.append(filler(rng, used))
    d_line = f"{nd} = {d}\n"
    d_start = len("".join(parts).encode())
    parts.append(d_line)
    for _ in range(gap_n):
        parts.append(filler(rng, used))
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


def tokens_per_filler(tok, seed: int, names: dict[str, str], a: tuple[int, ...],
                      prefix_n: int = 1) -> float:
    """Average Qwen tokens added by one filler line, measured with 12 lines."""
    def code_with(k: int) -> str:
        rng = random.Random(f"fillers-{seed}")
        used = set(names.values())
        parts = []
        for _ in range(prefix_n):
            parts.append(filler(rng, used))
        parts.append(f"{names['nd']} = {a[0]}\n")
        for _ in range(k):
            parts.append(filler(rng, used))
        parts += [f"{names['na']} = {names['nd']} + 1\n",
                  f"{names['nb']} = {names['nd']} - 1\n",
                  f"result = {names['na']}\n"]
        return "".join(parts)

    n0 = len(tok.encode(code_with(0), add_special_tokens=False))
    n12 = len(tok.encode(code_with(12), add_special_tokens=False))
    return max(1.0, (n12 - n0) / 12.0)


def fit_gap(tok, seed: int, names: dict[str, str], values: tuple[int, ...],
            prefix_n: int, target: int, variant: str) -> tuple[int, int, str, dict]:
    """Choose the gap-line count whose measured token gap is closest to target."""
    per = tokens_per_filler(tok, seed, names, values, prefix_n)
    gap_n = max(1, round(target / per))
    best = None
    for _ in range(7):
        code, spans = assemble(seed, names, values, prefix_n, gap_n, variant)
        got = gold_gap(tok, code, spans["d"])
        if best is None or abs(got - target) < abs(best[0] - target):
            best = (got, gap_n, code, spans)
        if abs(got - target) <= max(6, 0.01 * target):
            break
        gap_n = max(1, gap_n + round((target - got) / per))
    got, gap_n, code, spans = best
    return gap_n, got, code, spans


# ------------------------------------------------------------------------- one base
def build_base(seed: int, distance: int, tok) -> dict:
    rng_names = random.Random(f"names-{seed}")
    rng_vals = random.Random(f"values-{seed}")
    used = {"result"}
    nd = fresh_name(rng_names, used)

    def same_shape(name_a: str, name_b: str) -> bool:
        """The two query variants must tokenize to the same length in context."""
        chain_a = len(tok.encode(f"{name_a} = q + 1"))
        chain_b = len(tok.encode(f"{name_b} = q - 1"))
        query_a = len(tok.encode(f"result = {name_a}"))
        query_b = len(tok.encode(f"result = {name_b}"))
        return chain_a == chain_b and query_a == query_b

    for _ in range(200):  # names whose lines are the same token length keep A and B aligned
        na = fresh_name(rng_names, used)
        nb = fresh_name(rng_names, used)
        if same_shape(na, nb):
            break
        used.discard(na)
        used.discard(nb)
    names = {"nd": nd, "na": na, "nb": nb}
    d0, p, q, d1 = make_values(rng_vals)
    prefix_n = rng_vals.randint(1, 40)

    # Calibrate once on variant A, twin 0; the twin swaps one digit, so the
    # token geometry is identical.
    gap_n, _, _, _ = fit_gap(tok, seed, names, (d0, p, q), prefix_n, distance, "A")

    instances = []
    for twin, d in enumerate((d0, d1)):
        for variant in ("A", "B"):
            code, spans = assemble(seed, names, (d, p, q), prefix_n, gap_n, variant)
            gap = gold_gap(tok, code, spans["d"])
            answer = (d + p) if variant == "A" else (d - q)
            instances.append({
                "id": f"w4_d{distance}_b{seed % 100000:05d}_q{variant}_t{twin}",
                "base_program_id": f"w4_d{distance}_b{seed % 100000:05d}",
                "pair_id": f"w4_d{distance}_b{seed % 100000:05d}_q{variant}",
                "twin": twin,
                "variant": variant,
                "seed": seed,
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
        "distance_target": distance,
        "names": names,
        "values": [d0, p, q, d1],
        "instances": instances,
    }


def write_jsonl(path: Path, rows: list[dict]) -> None:
    # newline="\n" keeps the checked-in bytes identical on Windows and Linux
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(json.dumps(r, sort_keys=True) + "\n")


# --------------------------------------------------------------------------- driver
def generate_rows(distances: list[int], per_distance: int, train_frac: float, tok) -> tuple[list[dict], list[dict]]:
    """Build every base program and instance, assigning splits by base program."""
    bases, rows = [], []
    for distance in distances:
        for i in range(per_distance):
            seed = distance * 1_000_000 + i
            base = build_base(seed, distance, tok)
            split = "train" if i < round(per_distance * train_frac) else "test"
            for inst in base["instances"]:
                inst["split"] = split
            bases.append(base)
            rows.extend(base["instances"])
    return bases, rows


def validate(rows: list[dict]) -> None:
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


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--distances", type=int, nargs="+", default=DISTANCES_DEFAULT)
    ap.add_argument("--per-distance", type=int, default=60,
                    help="base programs per distance; 4 instances each (2 twins x 2 queries)")
    ap.add_argument("--train-frac", type=float, default=0.5)
    ap.add_argument("--out", type=Path, default=W4 / "data")
    a = ap.parse_args()

    if not 0.0 < a.train_frac < 1.0:
        raise SystemExit("--train-frac must be in (0, 1)")
    tok = core.load_tokenizer()
    core.digit_ids(tok)  # fail early if the readout surface is broken

    bases, rows = generate_rows(a.distances, a.per_distance, a.train_frac, tok)
    validate(rows)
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
        "tokenizer": "week3/_ref/tokenizer",
    }
    with (a.out / "manifest.json").open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(manifest, indent=2) + "\n")

    for distance in a.distances:
        sel = [r for r in rows if r["distance_target"] == distance]
        gaps = sorted(r["distance_tokens"] for r in sel)
        toks = sorted(len(tok.encode(r["code"], add_special_tokens=False)) for r in sel)
        print(f"distance={distance:5d} bases={a.per_distance:3d} instances={len(sel):4d} "
              f"gap={gaps[0]}-{gaps[-1]} (median {gaps[len(gaps) // 2]}) "
              f"code_tokens={toks[0]}-{toks[-1]}")
    print(f"wrote {a.out}/paired_{{train,test,all}}.jsonl  "
          f"bases={manifest['bases_per_split']} instances={manifest['instances']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
