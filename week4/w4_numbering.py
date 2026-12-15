"""Build numbering-counterfactual layouts from an existing four-layout test set.

    python w4_numbering.py --source results/layout_test_n --numbering defslot \
        --out results/grid_b1/n/defslot
    python w4_numbering.py --source results/layout_test_d --numbering permuted \
        --out results/grid_b1/d/permuted

The source layout has one definition per base at four slots. This script only
renames identifiers (same 7-character width), then re-tokenizes and checks that
every corresponding row keeps the same slot, answer, prompt length and actual gap.

Numbering variants:
    original  copy the source rows (identity control)
    defslot   definition name = n<salt><slot>; the slot's old filler is omitted
    permuted  all numeric suffixes of the base are randomly permuted once; n/d
              prefixes are preserved
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import sys
from collections import defaultdict
from pathlib import Path

W4 = Path(__file__).resolve().parent
PROJECT = W4.parent
sys.path.insert(0, str(PROJECT / "week1"))
sys.path.insert(0, str(PROJECT / "week3"))
from dataset import interpret  # noqa: E402
import w3_core as core  # noqa: E402
import w4_analyzer  # noqa: E402

NAME = re.compile(r"(?<![A-Za-z0-9_])([nd])(\d{6})(?![A-Za-z0-9_])")
TOK = None


def load(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def definition_name(code: str, span: list[int]) -> tuple[str, int]:
    start = span[0]
    line = code[start:].split("\n", 1)[0]
    m = re.match(r"([nd]\d{6})=([0-9])\s*$", line)
    if not m:
        raise ValueError(f"unexpected definition line: {line!r}")
    return m.group(1), code[:start].count("\n")


def replace_name(code: str, old: str, new: str) -> str:
    if old == new:
        return code
    return re.sub(rf"(?<![A-Za-z0-9_]){re.escape(old)}(?![A-Za-z0-9_])", new, code)


def token_check(src: dict, code: str) -> dict:
    prompt = core.build_prompt(TOK, code, "completion")
    ids, offsets = core.encode_prompt(TOK, prompt)
    dspans = core.span_token_positions(offsets, prompt.code_start, src["gold_static_spans"])
    d_tokens = sorted({t for ts in dspans for t in ts})
    if not d_tokens:
        raise AssertionError(f"{src['id']}: definition has no tokens")
    gap = len(ids) - 1 - min(d_tokens)
    if len(ids) != int(src["n_tokens"]):
        raise AssertionError(f"{src['id']}: n_tokens {len(ids)} != {src['n_tokens']}")
    if gap != int(src["distance_tokens"]):
        raise AssertionError(f"{src['id']}: distance {gap} != {src['distance_tokens']}")
    return {"n_tokens": len(ids), "distance_tokens": gap, "gold_gap": gap}


def build_base(rows: list[dict], numbering: str, trial: int) -> tuple[list[dict], dict]:
    src = {r["id"]: r for r in rows}
    salt = int(rows[0]["salt"])
    n_fillers = int(rows[0]["n_fillers"])
    seed = int(rows[0]["seed"])
    suffixes = list(range(n_fillers + 3))
    mapping = {i: i for i in suffixes}
    if numbering == "permuted":
        rng = random.Random(f"numbering-{seed}-{salt}-{trial}")
        perm = suffixes[:]
        rng.shuffle(perm)
        if perm == suffixes:
            raise AssertionError("identity permutation")
        mapping = {i: perm[i] for i in suffixes}
    out: list[dict] = []
    for row in rows:
        code = row["code"]
        dspan = row["gold_static_spans"][0]
        old, slot = definition_name(code, dspan)
        if numbering == "original":
            new_code = code
            detail = {}
        elif numbering == "defslot":
            new = f"n{salt:03d}{slot:03d}"
            new_code = replace_name(code, old, new)
            detail = {"definition_from": old, "definition_to": new, "slot": slot}
        elif numbering == "permuted":
            def repl(m):
                prefix, digits = m.group(1), int(m.group(2))
                salt_part, idx = divmod(digits, 1000)
                return f"{prefix}{salt_part:03d}{mapping.get(idx, idx):03d}"
            new_code = NAME.sub(repl, code)
            detail = {"slot": slot}
        else:
            raise ValueError(f"unknown numbering: {numbering}")
        if len(new_code.encode()) != len(code.encode()):
            raise AssertionError(f"{row['id']}: byte length changed")
        _, new_slot = definition_name(new_code, dspan)
        if new_slot != slot:
            raise AssertionError(f"{row['id']}: slot changed {slot} -> {new_slot}")
        if numbering != "original" and new_code[dspan[0]:dspan[1]] == code[dspan[0]:dspan[1]]:
            raise AssertionError(f"{row['id']}: definition span unchanged")
        # Re-run both semantic checks on the renamed source, not just copy fields.
        if interpret(new_code) != int(row["answer"]):
            raise AssertionError(f"{row['id']}: interpreter answer changed")
        aud = w4_analyzer.analyzer_audit(new_code, row["gold_static_spans"])
        if not (aud["in_cone"] and aud["deepest"] and aud["unique"] and aud["block_subset"]):
            raise AssertionError(f"{row['id']}: analyzer audit failed {aud}")
        if aud["spans"] != [tuple(s) for s in row["gold_static_spans"]]:
            raise AssertionError(f"{row['id']}: analyzer spans changed {aud['spans']}")
        lhs = [line.split("=", 1)[0].strip() for line in new_code.splitlines()]
        if len(lhs) != len(set(lhs)):
            raise AssertionError(f"{row['id']}: duplicate definition after rename")
        rr = dict(row)
        rr["code"] = new_code
        rr["numbering"] = numbering
        rr["source_id"] = row["id"]
        rr["numbering_detail"] = detail
        rr.update(token_check(src[row["id"]], new_code))
        for key in ("base_program_id", "pair_id", "twin", "variant", "split",
                    "family", "group", "position", "distance_target", "answer",
                    "byte_length", "gold_static_spans", "evidence_spans", "mutated_span"):
            if rr[key] != row[key]:
                raise AssertionError(f"{row['id']}: {key} changed")
        out.append(rr)
    if len(out) != len(rows):
        raise AssertionError("row count changed")
    return out, {"trial": trial, "mapping": {str(k): v for k, v in mapping.items()}}


def transform_base(rows: list[dict], numbering: str) -> tuple[list[dict], dict]:
    if numbering != "permuted":
        return build_base(rows, numbering, 0)
    last = None
    for trial in range(100):
        try:
            return build_base(rows, numbering, trial)
        except AssertionError as exc:
            last = exc
    raise SystemExit(f"could not find a permutation preserving tokenization: {last}")


def main() -> int:
    global TOK
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, required=True,
                    help="directory containing layout_test.jsonl, or the JSONL file")
    ap.add_argument("--numbering", choices=["original", "defslot", "permuted"], required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()

    source = a.source / "layout_test.jsonl" if a.source.is_dir() else a.source
    if not source.exists():
        raise SystemExit(f"missing source: {source}")
    rows = load(source)
    if not rows:
        raise SystemExit("empty source")
    TOK = core.load_tokenizer()
    core.digit_ids(TOK)

    grouped = defaultdict(list)
    for r in rows:
        grouped[r["base_program_id"]].append(r)
    out_rows = []
    base_meta = []
    for bid in sorted(grouped):
        transformed, meta = transform_base(grouped[bid], a.numbering)
        out_rows.extend(transformed)
        meta["base_program_id"] = bid
        base_meta.append(meta)

    # Cross-variant invariants.
    by_id = {r["id"]: r for r in rows}
    for r in out_rows:
        s = by_id[r["id"]]
        if r["answer"] != s["answer"]:
            raise AssertionError(f"{r['id']}: answer changed")
        if int(r["n_tokens"]) != int(s["n_tokens"]):
            raise AssertionError(f"{r['id']}: token length changed")
        if int(r["distance_tokens"]) != int(s["distance_tokens"]):
            raise AssertionError(f"{r['id']}: distance changed")

    a.out.mkdir(parents=True, exist_ok=True)
    out_path = a.out / "layout_test.jsonl"
    out_path.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in out_rows),
                        encoding="utf-8", newline="\n")
    manifest = {
        "generator": "week4/w4_numbering.py",
        "source": str(source),
        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "numbering": a.numbering,
        "naming": rows[0].get("naming", ""),
        "rows": len(out_rows),
        "bases": len(grouped),
        "token_range": [min(r["n_tokens"] for r in out_rows), max(r["n_tokens"] for r in out_rows)],
        "distance_range": [min(r["distance_tokens"] for r in out_rows),
                           max(r["distance_tokens"] for r in out_rows)],
        "layout_file": out_path.name,
        "layout_sha256": hashlib.sha256(out_path.read_bytes()).hexdigest(),
        "bases_meta": base_meta,
        "checks": {"same_ids": True, "same_answers": True,
                   "same_token_lengths": True, "same_distances": True,
                   "same_slots": True},
    }
    (a.out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n",
                                         encoding="utf-8", newline="\n")
    print("wrote", len(out_rows), "rows", a.out)
    print("tokens", manifest["token_range"], "distances", manifest["distance_range"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
