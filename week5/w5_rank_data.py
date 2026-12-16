"""Rebuild the Week-5 candidate pool on the Week-4 ranking split.

Week 4 already extracted whole-line copy completions from the LCC test split
(1,273 rows: 873 train / 201 val / 199 test).  Week 5's exact-identifier
candidate pool is a strict subset of the Week-4 substring pool, so excluding
the Week-4 data and rescanning the same split leaves zero usable rows.  This
script therefore **reuses the Week-4 row split** and only rebuilds the Week-5
candidates and labels on those same contexts.

Policy:
  * train/val: keep a row only if the Week-5 pool contains at least one
    positive (whole-line copy) and at least one negative candidate;
  * test: keep every source test row, including rows whose correct evidence is
    not in the Week-5 pool.  Those rows keep ``acceptable_lines`` and count as
    misses in final evaluation, so the original Week-4 test denominator is
    preserved;
  * groups and splits are inherited unchanged from the Week-4 data.

This is a re-test/diagnostic split that was already observed in Week 4, not a
new independent test set.

    cd week5
    python w5_rank_data.py \
      --week4-data ../week4/results/lcc_rank_data_v2 \
      --out results/lcc_rank_data_w5

``--week4-data`` must contain ``train.jsonl``, ``val.jsonl`` and ``test.jsonl``
in the format written by Week 4's ``lcc_rank_data.py`` (context, gt, index,
source, group, ...).  Legacy network-scan flags from older Week-5 commands are
accepted but ignored in this reuse mode.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from w5_common import W4, W5, read_jsonl, relpath, write_json, write_jsonl
import w5_candidates as W5C
import w3_core as core

SPLITS = ("train", "val", "test")


def _acceptable_lines(gt: str, lines: list[str], local: set[int]) -> list[int]:
    """All remote full-line copy locations (0-based line indices)."""
    target = gt.strip()
    if not target:
        return []
    return sorted(i for i, line in enumerate(lines)
                  if line.strip() == target and i not in local)


def rebuild_rows(source_rows: list[dict], split: str, tok,
                 local_tokens: int = 64) -> tuple[list[dict], dict]:
    """Rebuild Week-5 candidates/labels for one inherited Week-4 split."""
    out = []
    counts = {"input": len(source_rows), "kept": 0,
              "no_positive_in_pool": 0, "no_negative_candidate": 0,
              "no_acceptable_lines": 0, "pool_covered": 0}
    for row in source_rows:
        ctx = row.get("context", "")
        gt = row.get("gt", "")
        lines = ctx.splitlines()
        prep = W5C.prepare_context(tok, ctx, local_tokens)
        local = set(prep["local_lines"])
        acceptable_all = _acceptable_lines(gt, lines, local)
        cand = prep["candidates"]
        cand_set = set(cand)
        labels = [1 if i in set(acceptable_all) else 0 for i in cand]
        has_pos = any(labels)
        has_neg = any(y == 0 for y in labels)
        # These counters are row properties for every split, including test rows
        # that are retained in the denominator despite a pool miss.
        if not has_pos:
            counts["no_positive_in_pool"] += 1
        if not has_neg:
            counts["no_negative_candidate"] += 1
        if not acceptable_all:
            counts["no_acceptable_lines"] += 1
        if acceptable_all and cand_set & set(acceptable_all):
            counts["pool_covered"] += 1

        if split in ("train", "val") and not (has_pos and has_neg):
            continue

        # Test keeps every source row; train/val keep qualifying rows.
        counts["kept"] += 1
        rec = {
            "source": row.get("source", ""),
            "index": int(row["index"]),
            "gt": gt,
            "context": ctx,
            "split": split,
            "group": row.get("group", ""),
            "local_lines": sorted(i + 1 for i in local),
            "candidates": [i + 1 for i in cand],
            "labels": labels,
            # Ground truth independent of whether the evidence enters the pool:
            # this is what keeps non-covered test rows in the final denominator.
            "acceptable_lines": [i + 1 for i in acceptable_all],
            "candidate_version": "v2_exact",
            "local_tokens": int(local_tokens),
        }
        out.append(rec)
    return out, counts


def _legacy_scan_args(ap: argparse.ArgumentParser) -> None:
    """Accept old Week-5 scan flags without using them (Week-4 reuse mode)."""
    for flag, kwargs in (
        ("--n", {"type": int}), ("--seed", {"type": int}),
        ("--split", {"default": "test"}), ("--start", {"type": int}),
        ("--batch", {"type": int}), ("--sleep", {"type": float}),
        ("--retries", {"type": int}), ("--val-pct", {"type": int}),
        ("--test-pct", {"type": int}), ("--shingle", {"type": int}),
        ("--input-jsonl", {"type": Path}), ("--no-exclude", {"action": "store_true"}),
        ("--allow-missing-exclude", {"action": "store_true"}),
    ):
        ap.add_argument(flag, help=argparse.SUPPRESS, **kwargs)
    ap.add_argument("--exclude-sample", type=Path, help=argparse.SUPPRESS)
    ap.add_argument("--exclude-data", type=Path, nargs="*", help=argparse.SUPPRESS)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--week4-data", type=Path,
                    default=W4 / "results" / "lcc_rank_data_v2",
                    help="Week-4 lcc_rank_data_v2 directory containing train/val/test.jsonl")
    ap.add_argument("--out", type=Path, default=W5 / "results" / "lcc_rank_data_w5")
    ap.add_argument("--local-tokens", type=int, default=64)
    _legacy_scan_args(ap)
    a = ap.parse_args()

    missing = [s for s in SPLITS if not (a.week4_data / f"{s}.jsonl").exists()]
    if missing:
        raise SystemExit(
            f"Week-4 ranking split missing {', '.join(missing)} under {a.week4_data}; "
            "Week 5 reuses the Week-4 split and no longer rescans the LCC split. "
            "Copy/generate Week-4 results/lcc_rank_data_v2 (873/201/199 rows) first.")

    tok = core.load_tokenizer()
    a.out.mkdir(parents=True, exist_ok=True)
    manifest = {
        "source": "Week-4 lcc_rank_data_v2 split (reused, not resplit)",
        "week4_data": relpath(a.week4_data),
        "candidate_version": "v2_exact",
        "local_tokens": int(a.local_tokens),
        "policy": {
            "train_val": "keep only rows with >=1 v2-positive and >=1 v2-negative candidate",
            "test": "keep every Week-4 test row; out-of-pool evidence counts as a miss",
            "splits": "inherited unchanged from Week 4",
        },
        "count_note": ("no_positive_in_pool / no_negative_candidate count rows in every "
                       "split, including kept test rows; kept is the output row count."),
        "reuse_note": ("The Week-4 split was already observed; Week-5 test metrics on this "
                       "split are re-test/diagnostic, not a new independent test set."),
        "counts": {},
    }
    for split in SPLITS:
        source_rows = read_jsonl(a.week4_data / f"{split}.jsonl")
        rows, counts = rebuild_rows(source_rows, split, tok, a.local_tokens)
        write_jsonl(a.out / f"{split}.jsonl", rows)
        manifest["counts"][split] = counts
        print(f"{split}: input {counts['input']} kept {counts['kept']} "
              f"no-positive-in-pool {counts['no_positive_in_pool']} "
              f"no-negative {counts['no_negative_candidate']} "
              f"pool-covered {counts['pool_covered']}", flush=True)
    write_json(a.out / "manifest.json", manifest)
    print("wrote", a.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
