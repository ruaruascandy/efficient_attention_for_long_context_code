"""Build Week-5 automatic ranking samples from the internal LCC test split.

Same task as Week 4's ``lcc_rank_data.py`` (target is a whole-line copy, so
labels are automatic), but candidates come from the Week-5 exact-identifier
pool.  Rows are grouped by shared normalized 20-line shingles (union-find) and
split by group hash.  The 30 reviewed dev rows and prior ranking datasets are
excluded by default.

    cd week5
    python w5_rank_data.py --n 10000 --split test --start 0 --batch 100 --sleep 2 \
      --out results/lcc_rank_data_w5
    python w5_rank_data.py --input-jsonl ../week4/results/lcc_sample_30/sample.jsonl \
      --no-exclude --out results/lcc_rank_data_probe

``--input-jsonl`` accepts rows with ``index``, ``gt`` and ``context`` and avoids
network access (useful for probes and tests).  ``--n`` is the number of rows
scanned, not the number kept.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
import time
from pathlib import Path

from w5_common import W4, W5, relpath, write_jsonl
import w5_candidates as W5C
import w3_core as core
import lcc_rank_data as R4
import lcc_sample as S4


def load_exclusions(sample_path: Path, data_dirs: list[Path], k: int) -> set[str]:
    ex: set[str] = set()
    if sample_path and sample_path.exists():
        for line in sample_path.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            if row.get("context"):
                ex |= R4.shingles(row["context"].splitlines(), k)
    for data_dir in data_dirs or []:
        if not data_dir.exists():
            continue
        for name in ("train.jsonl", "val.jsonl", "test.jsonl"):
            path = data_dir / name
            if not path.exists():
                continue
            for line in path.read_text(encoding="utf-8").splitlines():
                row = json.loads(line)
                if row.get("context"):
                    ex |= R4.shingles(row["context"].splitlines(), k)
    return ex


def record_from_row(row: dict, idx: int, tok, local_tokens: int = 64,
                    shingle: int = 20) -> tuple[dict | None, str]:
    gt, ctx = row.get("gt", ""), row.get("context", "")
    if not gt.strip():
        return None, "empty_gt"
    lines = ctx.splitlines()
    prep = W5C.prepare_context(tok, ctx, local_tokens)
    local = set(prep["local_lines"])
    full = [i for i, line in enumerate(lines) if line.strip() == gt.strip()]
    if not full:
        return None, "not_full_line_copy"
    accept = [i for i in full if i not in local]
    if not accept:
        return None, "copy_only_in_local_window"
    cand = prep["candidates"]
    pos = [i for i in accept if i in set(cand)]
    neg = [i for i in cand if i not in set(accept)]
    if not pos:
        return None, "positive_not_in_pool"
    if not neg:
        return None, "no_negative_candidate"
    hs = R4.shingles(lines, shingle)
    rec = {
        "source": R4.source_id(lines),
        "index": int(idx),
        "gt": gt,
        "context": ctx,
        "local_lines": sorted(i + 1 for i in local),
        "candidates": [i + 1 for i in cand],
        "labels": [1 if i in set(accept) else 0 for i in cand],
        "candidate_version": "v2_exact",
        "local_tokens": int(local_tokens),
        "shingles": hs,
    }
    return rec, "ok"


def _missing_exclusion_dirs(dirs: list[Path]) -> list[Path]:
    return [d for d in dirs if not (d.exists() and any(
        (d / f"{s}.jsonl").exists() for s in ("train", "val", "test")))]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=10000, help="number of rows to scan")
    ap.add_argument("--seed", type=int, default=20261216)
    ap.add_argument("--split", default="test", help="LCC split (test has gt labels)")
    ap.add_argument("--out", type=Path, default=W5 / "results" / "lcc_rank_data_w5")
    ap.add_argument("--batch", type=int, default=100)
    ap.add_argument("--sleep", type=float, default=2.0)
    ap.add_argument("--retries", type=int, default=6)
    ap.add_argument("--start", type=int, default=None)
    ap.add_argument("--shingle", type=int, default=20)
    ap.add_argument("--val-pct", type=int, default=10)
    ap.add_argument("--test-pct", type=int, default=10)
    ap.add_argument("--local-tokens", type=int, default=64)
    ap.add_argument("--input-jsonl", type=Path, default=None)
    ap.add_argument("--exclude-sample", type=Path,
                    default=W4 / "results" / "lcc_sample_30" / "sample.jsonl")
    ap.add_argument("--exclude-data", type=Path, nargs="*",
                    default=[W4 / "results" / "lcc_rank_data_v2",
                             W4 / "results" / "lcc_rank_data"])
    ap.add_argument("--no-exclude", action="store_true")
    ap.add_argument("--allow-missing-exclude", action="store_true")
    a = ap.parse_args()

    if a.split == "train" and not a.input_jsonl:
        raise SystemExit("LCC train split has empty gt; use --split test")
    if a.val_pct < 0 or a.test_pct < 0 or a.val_pct + a.test_pct >= 100:
        raise SystemExit("--val-pct/--test-pct must be >= 0 and sum to < 100")

    exclusion_dirs = list(a.exclude_data or [])
    if not a.no_exclude:
        if not a.input_jsonl:
            missing = _missing_exclusion_dirs(exclusion_dirs)
            if missing and not a.allow_missing_exclude:
                raise SystemExit(
                    "formal run needs exclusion data; missing: "
                    + ", ".join(str(x) for x in missing)
                    + " (pass --allow-missing-exclude or --no-exclude for a probe)")
        if not a.exclude_sample.exists():
            raise SystemExit(
                f"formal run needs the dev exclusion sample at {a.exclude_sample}; "
                "generate it with week4/lcc_sample.py or use --no-exclude for a probe")

    tok = core.load_tokenizer()
    excluded = set() if a.no_exclude else load_exclusions(
        a.exclude_sample, exclusion_dirs, a.shingle)

    records: list[dict] = []
    reasons: dict[str, int] = {}
    fetched = 0
    excluded_rows = 0
    scan_start = scan_end = 0
    if a.input_jsonl:
        rows = [json.loads(line) for line in a.input_jsonl.read_text(encoding="utf-8").splitlines()
                if line.strip()]
        rows = rows[: a.n] if a.n else rows
        scan_start, scan_end = 0, len(rows)
        for rel, row in enumerate(rows):
            idx = int(row.get("index", rel))
            fetched += 1
            if not a.no_exclude and row.get("context"):
                hs = R4.shingles(row["context"].splitlines(), a.shingle)
                if excluded and (hs & excluded):
                    excluded_rows += 1
                    continue
            rec, reason = record_from_row(row, idx, tok, a.local_tokens, a.shingle)
            reasons[reason] = reasons.get(reason, 0) + 1
            if rec is not None:
                records.append(rec)
    else:
        size_url = (f"{S4.BASE}/size?dataset={S4.DATASET.replace('/', '%2F')}"
                    f"&config={S4.CONFIG}&split={a.split}")
        size = None
        for attempt in range(a.retries):
            try:
                size = S4.get_json(size_url)
                break
            except Exception:  # noqa: BLE001
                time.sleep(min(60.0, 5.0 * (attempt + 1)))
        if size is None:
            raise SystemExit(f"size request failed after {a.retries} retries")
        entry = next(x for x in size["size"]["splits"] if x["split"] == a.split)
        n_rows = int(entry["num_rows"])
        rng = random.Random(a.seed)
        n_scan = min(a.n, n_rows)
        start = a.start if a.start is not None else rng.randrange(0, max(1, n_rows - n_scan))
        end = min(n_rows, start + n_scan)
        scan_start, scan_end = start, end
        for off in range(start, end, a.batch):
            batch = R4.fetch_rows(off, min(a.batch, end - off), a.split, a.retries)
            fetched += len(batch)
            for rel, row in enumerate(batch):
                idx = off + rel
                gt, ctx = row.get("gt", ""), row.get("context", "")
                if not gt.strip():
                    reasons["empty_gt"] = reasons.get("empty_gt", 0) + 1
                    continue
                if not a.no_exclude:
                    hs = R4.shingles(ctx.splitlines(), a.shingle)
                    if excluded and (hs & excluded):
                        excluded_rows += 1
                        continue
                rec, reason = record_from_row(row, idx, tok, a.local_tokens, a.shingle)
                reasons[reason] = reasons.get(reason, 0) + 1
                if rec is not None:
                    records.append(rec)
                if len(records) and len(records) % 10 == 0:
                    print(f"  kept {len(records)} ({fetched} fetched, "
                          f"{excluded_rows} excluded)", flush=True)
            time.sleep(a.sleep)

    print("fetched", fetched, "kept", len(records), "excluded_by_used_groups",
          excluded_rows, "reasons", reasons, flush=True)
    if not records:
        raise SystemExit("no copyable rows kept; increase --n or scan another window")

    group_ids = R4.union_groups(records)
    buckets: dict[str, list[dict]] = {"train": [], "val": [], "test": []}
    for rec, gid in zip(records, group_ids):
        rec["group"] = gid
        # Keep the shingle set only until the group is assigned.
        buckets[R4.split_for(gid, a.val_pct, a.test_pct)].append(rec)
    for rows in buckets.values():
        for rec in rows:
            rec.pop("shingles", None)

    a.out.mkdir(parents=True, exist_ok=True)
    for name, rows in buckets.items():
        write_jsonl(a.out / f"{name}.jsonl", rows)
        print(name, len(rows), "rows", len({r["group"] for r in rows}),
              "groups ->", a.out / f"{name}.jsonl")
    manifest = {
        "dataset": S4.DATASET, "config": S4.CONFIG, "split": a.split,
        "seed": a.seed, "scan_start": scan_start, "scan_end": scan_end,
        "fetched": fetched, "kept": len(records), "excluded_by_used_groups": excluded_rows,
        "reasons": reasons, "candidate_version": "v2_exact",
        "local_tokens": a.local_tokens, "shingle": a.shingle,
        "val_pct": a.val_pct, "test_pct": a.test_pct,
        "split_counts": {k: len(v) for k, v in buckets.items()},
        "split_groups": {k: len({r["group"] for r in v}) for k, v in buckets.items()},
        "exclusions": {
            "sample": relpath(a.exclude_sample),
            "data": [relpath(x) for x in exclusion_dirs],
            "enabled": not a.no_exclude,
        },
        "input_jsonl": relpath(a.input_jsonl) if a.input_jsonl else None,
    }
    (a.out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n",
                                         encoding="utf-8", newline="\n")
    print("wrote", a.out / "manifest.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
