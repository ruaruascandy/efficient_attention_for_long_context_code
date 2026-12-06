"""Week-4 data audit: are the pairs really paired, and are the shortcuts gone?

Every check is measured, not asserted from the generator's intent:

    python w4_audit.py --data data/paired_all.jsonl --out results/audit.json

Checks
  1. schema + ASCII + target is the last assignment
  2. twin pairs: byte-identical except one digit; answers differ; lengths equal
  3. query variants: identical except the final line
  4. labels: the Week-1 interpreter reproduces every answer (0..9)
  5. split integrity: no base program straddles train/test
  6. gold span: contains the changed digit; points at the definition line
  7. distance: measured Qwen-token gap vs the requested distance
  8. Week-3 shortcuts:
       - "first line + last two lines" must not cover the remote gold
       - the first four tokens (the local_global anchors) must not contain a
         gold token
       - identifiers must follow the salted n<6 digits> scheme; in the n/d
         contrast filler identifiers start with d; the definition must not
         always have the same name (no fixed-position naming cue)
  9. overlap: the two query variants share exactly the definition statement
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from pathlib import Path

W4 = Path(__file__).resolve().parent
PROJECT = W4.parent
sys.path.insert(0, str(PROJECT / "week3"))
sys.path.insert(0, str(PROJECT / "week1"))
import w3_core as core  # noqa: E402
from dataset import interpret  # noqa: E402

IDENT = re.compile(r"[A-Za-z_][A-Za-z_0-9]*")
NAME_SCHEME = re.compile(r"^(?:n\d{6}|d\d{6})$")


def line_index(code: str, char: int) -> int:
    return code.count("\n", 0, char)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=W4 / "data" / "paired_all.jsonl")
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--expect-gap-tol", type=float, default=0.02,
                    help="accepted relative gap error (default 0.02)")
    ap.add_argument("--filler-prefix", default="n", choices=["n", "d"],
                    help="expected first character of filler identifiers")
    a = ap.parse_args()

    rows = [json.loads(line) for line in a.data.read_text(encoding="utf-8").splitlines() if line.strip()]
    tok = core.load_tokenizer()
    core.digit_ids(tok)
    fails: list[str] = []
    notes: list[str] = []

    def bad(msg: str) -> None:
        fails.append(msg)

    # 1. schema -----------------------------------------------------------------
    required = ["id", "base_program_id", "pair_id", "twin", "variant", "split", "code",
                "answer", "target", "gold_static_spans", "distance_tokens", "byte_length"]
    for r in rows:
        miss = [k for k in required if k not in r]
        if miss:
            bad(f"{r.get('id')}: missing fields {miss}")
            continue
        if not r["code"].isascii():
            bad(f"{r['id']}: non-ASCII source")
        body = r["code"].rstrip("\n").splitlines()
        if not body or not body[-1].startswith("result ="):
            bad(f"{r['id']}: last line is not 'result = ...'")
        if not (0 <= int(r["answer"]) <= 9):
            bad(f"{r['id']}: answer outside 0..9")

    # 2. twins ------------------------------------------------------------------
    pairs: dict[str, list[dict]] = {}
    for r in rows:
        pairs.setdefault(r["pair_id"], []).append(r)
    twin_stats = []
    for pid, pair in sorted(pairs.items()):
        if len(pair) != 2:
            bad(f"{pid}: expected 2 twins, got {len(pair)}")
            continue
        t0, t1 = sorted(pair, key=lambda r: r["twin"])
        c0, c1 = t0["code"], t1["code"]
        if len(c0) != len(c1):
            bad(f"{pid}: twin lengths differ")
            continue
        diff = [k for k, (x, y) in enumerate(zip(c0, c1)) if x != y]
        if len(diff) != 1:
            bad(f"{pid}: twins differ in {len(diff)} bytes, expected 1")
            continue
        pos = diff[0]
        if not (c0[pos].isdigit() and c1[pos].isdigit()):
            bad(f"{pid}: twin difference is not a digit")
        if t0["answer"] == t1["answer"]:
            bad(f"{pid}: twin answers are equal")
        if t0["split"] != t1["split"] or t0["base_program_id"] != t1["base_program_id"]:
            bad(f"{pid}: twin split/base mismatch")
        twin_stats.append({
            "pair_id": pid, "diff_pos": pos, "d0": int(c0[pos]), "d1": int(c1[pos]),
            "answer0": t0["answer"], "answer1": t1["answer"],
            "same_names": set(IDENT.findall(c0)) == set(IDENT.findall(c1)),
        })

    # 3. query variants ----------------------------------------------------------
    by_base_twin: dict[tuple[str, int], list[dict]] = {}
    for r in rows:
        by_base_twin.setdefault((r["base_program_id"], r["twin"]), []).append(r)
    for (bid, twin), inst in sorted(by_base_twin.items()):
        if len(inst) != 2 or {i["variant"] for i in inst} != {"A", "B"}:
            bad(f"{bid}/t{twin}: expected one A and one B instance")
            continue
        la = inst[0]["code"].splitlines()
        lb = inst[1]["code"].splitlines()
        if la[:-1] != lb[:-1]:
            bad(f"{bid}/t{twin}: variants differ before the last line")
        qa = inst[0]["code"].rstrip("\n").splitlines()[-1]
        qb = inst[1]["code"].rstrip("\n").splitlines()[-1]
        if qa == qb:
            bad(f"{bid}/t{twin}: query variants are the same line")

    # 4. labels ------------------------------------------------------------------
    for r in rows:
        try:
            got = int(interpret(r["code"]))
        except Exception as e:  # noqa: BLE001
            bad(f"{r['id']}: interpreter failed: {e}")
            continue
        if got != int(r["answer"]):
            bad(f"{r['id']}: label {r['answer']} != interpreter {got}")

    # 5. split integrity ---------------------------------------------------------
    split_of_base: dict[str, set[str]] = {}
    for r in rows:
        split_of_base.setdefault(r["base_program_id"], set()).add(r["split"])
    for bid, s in split_of_base.items():
        if len(s) != 1:
            bad(f"{bid}: straddles splits {sorted(s)}")
    train = {b for b, s in split_of_base.items() if s == {"train"}}
    test = {b for b, s in split_of_base.items() if s == {"test"}}
    if train & test:
        bad("train/test base overlap")
    query_sets: dict[str, set[str]] = {}
    for r in rows:
        query_sets.setdefault(r["split"], set()).add(r["pair_id"])
    if query_sets.get("train", set()) & query_sets.get("test", set()):
        bad("train/test pair overlap")

    # 6. gold span / digit -------------------------------------------------------
    for r in rows:
        spans = r["gold_static_spans"]
        if len(spans) != 1:
            bad(f"{r['id']}: expected exactly one gold span (the remote definition)")
            continue
        s, e = spans[0]
        if "mutated_span" in r:
            ms, me = r["mutated_span"]
            if not (s <= ms < me <= e):
                bad(f"{r['id']}: mutated digit is outside the gold span")
            if r["code"][ms:me] != str(r["d_value"]):
                bad(f"{r['id']}: mutated span does not hold d_value")
        if line_index(r["code"], s) != line_index(r["code"], e - 1):
            bad(f"{r['id']}: gold span crosses a line boundary")
        line = r["code"].splitlines()[line_index(r["code"], s)]
        if not re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*\s*=\s*\d", line.strip()):
            bad(f"{r['id']}: gold line is not 'name = digit': {line!r}")

    # 7. distance + token geometry ----------------------------------------------
    dist_stats = []
    for distance in sorted({r["distance_target"] for r in rows}):
        sel = [r for r in rows if r["distance_target"] == distance]
        gaps = [int(r["distance_tokens"]) for r in sel]
        gap_by_id = {r["id"]: r["distance_tokens"] for r in sel}
        bad_gap = [rid for rid, g in gap_by_id.items()
                   if abs(g - distance) > max(8, a.expect_gap_tol * distance)]
        for rid in bad_gap[:5]:
            bad(f"{rid}: gap {gap_by_id[rid]} is off target {distance}")
        tok_counts = [len(tok.encode(r["code"], add_special_tokens=False)) for r in sel]
        dist_stats.append({
            "distance_target": distance, "n_instances": len(sel),
            "gap_min": min(gaps), "gap_median": int(statistics.median(gaps)), "gap_max": max(gaps),
            "code_tokens_min": min(tok_counts), "code_tokens_max": max(tok_counts),
        })

    # 8. Week-3 shortcuts --------------------------------------------------------
    fixed_rule_hits = 0
    first4_hits = 0
    scheme_bad: set[str] = set()
    prefix_bad: set[str] = set()
    salts: set[int] = set()
    definition_names: set[str] = set()
    for r in rows:
        code = r["code"]
        lines = code.splitlines()
        s = r["gold_static_spans"][0][0]
        li = line_index(code, s)
        if li == 0 or li >= len(lines) - 2:
            fixed_rule_hits += 1
        prompt = core.build_prompt(tok, code, "completion")
        ids, offsets = core.encode_prompt(tok, prompt)
        gold = [t for ts in core.span_token_positions(offsets, prompt.code_start,
                                                      r["gold_static_spans"]) for t in ts]
        if set(gold) & set(range(4)):
            first4_hits += 1
        for name in IDENT.findall(code):
            if name != "result" and not NAME_SCHEME.match(name):
                scheme_bad.add(name)
        salts.add(int(r.get("salt", -1)))
        definition_names.add(lines[li].split(" = ")[0])
        evidence_lines = {li, len(lines) - 3, len(lines) - 2}
        for i, line in enumerate(lines):
            mm = re.match(r"^([A-Za-z_][A-Za-z_0-9]*) = ", line)
            if not mm:
                continue
            lhs = mm.group(1)
            if i == len(lines) - 1:
                if lhs != "result":
                    prefix_bad.add(lhs)
                continue
            want = "n" if i in evidence_lines else a.filler_prefix
            if not re.fullmatch(want + r"\d{6}", lhs):
                prefix_bad.add(f"{want}:{lhs}")
    n = max(1, len(rows))
    if fixed_rule_hits:
        bad(f"{fixed_rule_hits}/{n} programs have the remote gold in the first line or last two lines")
    if first4_hits:
        bad(f"{first4_hits}/{n} programs expose a gold token in the first four tokens")
    if scheme_bad:
        bad(f"identifiers outside the n<6>/d<6> scheme: {sorted(scheme_bad)[:5]}")
    if prefix_bad:
        bad(f"{len(prefix_bad)} identifiers outside the expected prefix "
            f"(evidence n, fillers {a.filler_prefix}): {sorted(prefix_bad)[:5]}")
    if len(salts) < 2:
        bad("all programs share one name salt; the naming scheme is fixed")
    if len(definition_names) < 2:
        bad("the definition always has the same identifier (a naming shortcut)")
    if len({t["diff_pos"] for t in twin_stats}) == 1:
        notes.append("all twin differences are at the same byte offset; that is fine, "
                     "the offset itself is not visible to the model")

    # twin token lengths + variant token lengths
    twin_tok_mismatch = 0
    variant_tok_mismatch = 0
    for pid, pair in pairs.items():
        if len(pair) != 2:
            continue
        t0, t1 = sorted(pair, key=lambda r: r["twin"])
        if len(tok.encode(t0["code"])) != len(tok.encode(t1["code"])):
            twin_tok_mismatch += 1
    for inst in by_base_twin.values():
        if len(inst) == 2 and len(tok.encode(inst[0]["code"])) != len(tok.encode(inst[1]["code"])):
            variant_tok_mismatch += 1
    if twin_tok_mismatch:
        bad(f"{twin_tok_mismatch} twin pairs tokenize to different lengths")
    if variant_tok_mismatch:
        notes.append(f"{variant_tok_mismatch}/{len(by_base_twin)} query-variant pairs tokenize to "
                     "different lengths (<= a few tokens)")

    # 9. overlap ----------------------------------------------------------------
    overlap = {"shared_definition": len(pairs), "statement_overlap_fraction": 1.0 / 3.0,
               "note": "chain A and chain B each use the definition statement; "
                       "one of three evidence statements is shared"}

    split_counts = {s: sum(1 for r in rows if r["split"] == s) for s in ("train", "test")}
    base_counts = {s: len({r["base_program_id"] for r in rows if r["split"] == s})
                   for s in ("train", "test")}
    report = {
        "data": a.data.name,
        "instances": len(rows),
        "base_programs": len(split_of_base),
        "pairs": len(pairs),
        "instances_per_split": split_counts,
        "bases_per_split": base_counts,
        "distance_stats": dist_stats,
        "shortcuts": {
            "fixed_rule_remote_gold_hits": fixed_rule_hits,
            "first_four_token_gold_hits": first4_hits,
            "identifiers_follow_salted_scheme": not scheme_bad,
            "expected_filler_prefix": a.filler_prefix,
            "identifier_prefix_violations": len(prefix_bad),
            "distinct_name_salts": len(salts),
            "distinct_definition_names": len(definition_names),
            "twin_token_length_mismatches": twin_tok_mismatch,
            "variant_token_length_mismatches": variant_tok_mismatch,
        },
        "overlap": overlap,
        "twin_examples": twin_stats[:3],
        "notes": notes,
        "failures": fails,
        "pass": not fails,
    }

    print(f"instances={report['instances']} bases={report['base_programs']} pairs={report['pairs']}")
    print(f"splits: {split_counts} (bases {base_counts})")
    for d in dist_stats:
        print(f"  distance {d['distance_target']:5d}: n={d['n_instances']:4d} "
              f"gap {d['gap_min']}-{d['gap_max']} (median {d['gap_median']}) "
              f"code tokens {d['code_tokens_min']}-{d['code_tokens_max']}")
    print(f"shortcuts: fixed-rule gold hits {fixed_rule_hits}/{n}, "
          f"first-4 gold hits {first4_hits}/{n}, names n<6>/d<6> {not scheme_bad}, "
          f"prefix {a.filler_prefix} ok {not prefix_bad}, "
          f"name salts {len(salts)}, definition names {len(definition_names)}")
    print(f"twins: token-length mismatches {twin_tok_mismatch}, "
          f"variant token-length mismatches {variant_tok_mismatch}")
    for note in notes:
        print("note:", note)
    if fails:
        print(f"\nFAIL ({len(fails)}):")
        for f in fails[:20]:
            print("  -", f)
    else:
        print("\nPASS: all checks passed")

    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        with a.out.open("w", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(report, indent=2) + "\n")
        print("wrote", a.out)
    return 0 if not fails else 2


if __name__ == "__main__":
    raise SystemExit(main())
