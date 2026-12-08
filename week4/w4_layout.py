"""Four-layout paired data with equal actual prompt length.

Every base program appears at four definition positions (window, ~450, ~1646,
~4051 tokens from the readout). The definition line is moved by replacing a
different independent filler line, so the total prompt token count stays fixed
within a base. Two query variants and two numeric twins are kept. The n/d
parallel naming marks filler lines with d; the definition and chains stay n.

    python w4_layout.py --bases 3 --seed-base 1 --out data_layout_dev --split-name dev
    python w4_layout.py --bases 90 --seed-base 20261208 --out data_layout_n --filler-prefix n
    python w4_layout.py --bases 90 --seed-base 20261208 --out data_layout_d --filler-prefix d
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
from pathlib import Path

W4 = Path(__file__).resolve().parent
PROJECT = W4.parent
sys.path.insert(0, str(PROJECT / "week3"))
import w3_core as core  # noqa: E402

TARGETS = (32, 450, 1646, 4051)
LABELS = ("window", "450", "1646", "4051")
MAX_INDEX = 999


def name_for(salt: int, idx: int) -> str:
    if idx > MAX_INDEX:
        raise AssertionError(f"identifier index {idx} does not fit 3 digits")
    return f"n{int(salt):03d}{int(idx):03d}"


def make_values(rng: random.Random):
    d0 = rng.randint(3, 6)
    p = rng.randint(1, 2)
    q = rng.randint(1, 2)
    return d0, p, q, d0 - 1


def build_code(n_fillers: int, k: int, salt: int, filler_prefix: str,
               filler_names: list[str], filler_values: list[int],
               nd: str, na: str, nb: str, d: int, p: int, q: int, variant: str):
    parts: list[str] = []
    d_start = d_end = -1
    for i in range(n_fillers):
        if i == k:
            line = f"{nd}={d}\n"
            d_start = len("".join(parts).encode())
            parts.append(line)
            d_end = d_start + len(line.rstrip("\n").encode())
        else:
            parts.append(f"{filler_names[i]}={filler_values[i]}\n")
    a_start = len("".join(parts).encode())
    a_line = f"{na}={nd}+{p}\n"
    parts.append(a_line)
    b_start = len("".join(parts).encode())
    b_line = f"{nb}={nd}-{q}\n"
    parts.append(b_line)
    parts.append(f"result={na}\n" if variant == "A" else f"result={nb}\n")
    code = "".join(parts)
    digit_off = len(f"{nd}=".encode())
    spans = {
        "d": [d_start, d_end],
        "digit": [d_start + digit_off, d_start + digit_off + 1],
        "a": [a_start, a_start + len(a_line.rstrip("\n").encode())],
        "b": [b_start, b_start + len(b_line.rstrip("\n").encode())],
        "chain": [a_start, a_start + len(a_line.rstrip("\n").encode())] if variant == "A"
        else [b_start, b_start + len(b_line.rstrip("\n").encode())],
    }
    return code, spans


def prompt_ids(tok, code: str):
    prompt = core.build_prompt(tok, code, "completion")
    ids, offsets = core.encode_prompt(tok, prompt)
    return prompt, ids, offsets


def gold_gap(tok, code: str, span: list[int]) -> int:
    prompt, ids, offsets = prompt_ids(tok, code)
    hits = [t for ts in core.span_token_positions(offsets, prompt.code_start, [span]) for t in ts]
    if not hits:
        raise AssertionError("definition span maps to no token")
    return len(ids) - 1 - min(hits)


def choose_n(tok, seed: int, salt: int, filler_prefix: str, target: int,
             filler_names: list[str], filler_values: list[int]) -> int:
    # First order estimate, then exact small search around it.
    per = max(1, len(tok.encode(f"{filler_prefix}{salt:03d}000=0\n", add_special_tokens=False)))
    trial = 1
    _, ids1, _ = prompt_ids(tok, build_code(trial, trial - 1, salt, filler_prefix,
                                            filler_names[:trial], filler_values[:trial],
                                            name_for(salt, trial), name_for(salt, trial + 1),
                                            name_for(salt, trial + 2), 4, 1, 1, "A")[0])
    estimate = max(1, round((target - len(ids1)) / per) + trial)
    best = None
    for n in range(max(2, estimate - 12), min(MAX_INDEX - 3, estimate + 13) + 1):
        code, _ = build_code(n, n - 1, salt, filler_prefix,
                             filler_names[:n], filler_values[:n],
                             name_for(salt, n), name_for(salt, n + 1),
                             name_for(salt, n + 2), 4, 1, 1, "A")
        _, ids, _ = prompt_ids(tok, code)
        diff = abs(len(ids) - target)
        if best is None or diff < best[0]:
            best = (diff, n, len(ids))
    if best is None:
        raise AssertionError("could not calibrate filler count")
    return best[1]


def choose_slot(tok, n: int, salt: int, filler_prefix: str,
                filler_names: list[str], filler_values: list[int],
                d: int, p: int, q: int, target: int) -> tuple[int, int]:
    # Minimum gap is the definition in the last filler slot.
    def gap(k):
        code, spans = build_code(n, k, salt, filler_prefix, filler_names, filler_values,
                                 name_for(salt, n), name_for(salt, n + 1),
                                 name_for(salt, n + 2), d, p, q, "A")
        return gold_gap(tok, code, spans["d"])
    minimum = gap(n - 1)
    per = max(1, len(tok.encode(f"{filler_prefix}{salt:03d}000=0\n", add_special_tokens=False)))
    est = n - 1 - max(0, round((target - minimum) / per))
    best = None
    for k in range(max(0, min(n - 1, est - 16)), min(n - 1, est + 16) + 1):
        g = gap(k)
        diff = abs(g - target)
        if best is None or diff < best[0]:
            best = (diff, k, g)
    return best[1], best[2]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--bases", type=int, default=90)
    ap.add_argument("--seed-base", type=int, default=20261208)
    ap.add_argument("--target-tokens", type=int, default=4300)
    ap.add_argument("--filler-prefix", default="n", choices=["n", "d"])
    ap.add_argument("--out", type=Path, default=W4 / "data_layout_n")
    ap.add_argument("--split-name", default="test")
    a = ap.parse_args()

    tok = core.load_tokenizer()
    core.digit_ids(tok)
    rows = []
    bases = []
    for bi in range(a.bases):
        seed = a.seed_base + bi
        rng_names = random.Random(f"layout-names-{seed}")
        rng_vals = random.Random(f"layout-values-{seed}")
        salt = rng_names.randint(0, 999)
        d0, p, q, d1 = make_values(rng_vals)
        # Filler names/values are identical across all four layouts and both twins.
        max_names = MAX_INDEX - 4
        n_fillers = 400  # temporary, recalibrated below
        filler_names = [f"{a.filler_prefix}{salt:03d}{i:03d}" for i in range(max_names)]
        filler_values = [rng_vals.randint(0, 9) for _ in range(max_names)]
        n_fillers = choose_n(tok, seed, salt, a.filler_prefix, a.target_tokens,
                             filler_names, filler_values)
        nd = name_for(salt, n_fillers)
        na = name_for(salt, n_fillers + 1)
        nb = name_for(salt, n_fillers + 2)
        positions = []
        for label, target in zip(LABELS, TARGETS):
            k, actual = choose_slot(tok, n_fillers, salt, a.filler_prefix,
                                    filler_names, filler_values, d0, p, q, target)
            positions.append((label, target, k, actual))
        base_id = f"layout_b{bi:03d}"
        bases.append({"base_id": base_id, "seed": seed, "salt": salt,
                      "n_fillers": n_fillers, "values": [d0, p, q, d1],
                      "positions": [{"label": l, "target": t, "slot": k, "actual": g}
                                    for l, t, k, g in positions]})
        for twin, d in enumerate((d0, d1)):
            for variant in ("A", "B"):
                for label, target, k, actual_target in positions:
                    code, spans = build_code(n_fillers, k, salt, a.filler_prefix,
                                             filler_names, filler_values, nd, na, nb,
                                             d, p, q, variant)
                    prompt, ids, _ = prompt_ids(tok, code)
                    actual = len(ids) - 1 - min(
                        t for ts in core.span_token_positions(
                            core.encode_prompt(tok, prompt)[1], prompt.code_start, [spans["d"]])
                        for t in ts)
                    answer = (d + p) if variant == "A" else (d - q)
                    rows.append({
                        "id": f"{base_id}_{label}_q{variant}_t{twin}",
                        "base_program_id": base_id,
                        "pair_id": f"{base_id}_q{variant}_p{label}",
                        "twin": twin, "variant": variant, "split": a.split_name,
                        "family": "layout", "group": label,
                        "position": label, "distance_target": target,
                        "distance_tokens": actual, "naming": a.filler_prefix,
                        "seed": seed, "salt": salt, "n_fillers": n_fillers,
                        "d_value": d, "p": p, "q": q,
                        "code": code, "target": "result", "answer": answer,
                        "byte_length": len(code.encode()),
                        "gold_static_spans": [list(spans["d"])],
                        "evidence_spans": [list(spans["d"]), list(spans["chain"])],
                        "mutated_span": list(spans["digit"]),
                        "n_tokens": len(ids),
                    })
    # Exact same actual prompt token count across the four layouts of a base.
    by_base = {}
    for r in rows:
        by_base.setdefault(r["base_program_id"], []).append(r)
    for bid, rs in by_base.items():
        lengths = {r["n_tokens"] for r in rs}
        if len(lengths) != 1:
            raise AssertionError(f"{bid}: layouts tokenize to different lengths {sorted(lengths)}")
    # Twin codes differ in exactly one digit; answers differ.
    by_pair = {}
    for r in rows:
        by_pair.setdefault(r["pair_id"], []).append(r)
    for pid, rs in by_pair.items():
        if len(rs) != 2:
            raise AssertionError(f"{pid}: expected 2 twins")
        a0, a1 = sorted(rs, key=lambda r: r["twin"])
        if a0["answer"] == a1["answer"]:
            raise AssertionError(f"{pid}: twin answers equal")
        diff = [k for k, (x, y) in enumerate(zip(a0["code"], a1["code"])) if x != y]
        if len(diff) != 1 or not a0["code"][diff[0]].isdigit() or not a1["code"][diff[0]].isdigit():
            raise AssertionError(f"{pid}: twins differ in {len(diff)} bytes")

    a.out.mkdir(parents=True, exist_ok=True)
    for split in (a.split_name,):
        path = a.out / f"layout_{split}.jsonl"
        path.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in rows),
                        encoding="utf-8", newline="\n")
    data_path = a.out / f"layout_{a.split_name}.jsonl"
    manifest = {
        "generator": "week4/w4_layout.py",
        "naming": a.filler_prefix,
        "seed_base": a.seed_base,
        "bases": a.bases,
        "target_tokens": a.target_tokens,
        "targets": list(TARGETS),
        "rows": len(rows),
        "token_range": [min(r["n_tokens"] for r in rows), max(r["n_tokens"] for r in rows)],
        "distance_range": [min(r["distance_tokens"] for r in rows),
                           max(r["distance_tokens"] for r in rows)],
        "layout_file": data_path.name,
        "layout_sha256": hashlib.sha256(data_path.read_bytes()).hexdigest(),
        "bases_meta": bases,
    }
    (a.out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n",
                                         encoding="utf-8", newline="\n")
    print("wrote", len(rows), "rows", a.out)
    print("tokens", manifest["token_range"], "distances", manifest["distance_range"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
