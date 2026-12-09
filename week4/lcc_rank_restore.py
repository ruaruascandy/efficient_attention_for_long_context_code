"""Rebuild the 295-row 2,000-scan exclusion set from its committed manifest.

    cd week4
    python lcc_rank_restore.py --manifest manifests/lcc/LCC_Ranker_2000_Manifest.json --out results/lcc_rank_data

This fetches the old index range from the official LCC test split, verifies the
context/gt hashes, rebuilds the lexical candidates and labels, and writes train/val/test
in the historical split. It is the clean-checkout recovery path; the data itself is
local and is not committed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import time
from pathlib import Path

import lcc_rank_data as D
import lcc_coverage as C
import w3_core as core


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", type=Path, default=Path("manifests/lcc/LCC_Ranker_2000_Manifest.json"))
    ap.add_argument("--out", type=Path, default=Path("results") / "lcc_rank_data")
    ap.add_argument("--batch", type=int, default=100)
    ap.add_argument("--sleep", type=float, default=1.0)
    ap.add_argument("--retries", type=int, default=6)
    a = ap.parse_args()

    manifest = json.loads(a.manifest.read_text(encoding="utf-8"))
    wanted = {r["index"]: r for r in manifest["rows"]}
    start, end = manifest["scan_start"], manifest["scan_end"] + 1
    tok = core.load_tokenizer()
    buckets = {"train": [], "val": [], "test": []}
    seen = 0
    for off in range(start, end, a.batch):
        batch = D.fetch_rows(off, min(a.batch, end - off), manifest["split"], a.retries)
        for rel, row in enumerate(batch):
            idx = off + rel
            if idx not in wanted:
                continue
            meta = wanted[idx]
            gt, ctx = row["gt"], row["context"]
            if sha(ctx) != meta["context_sha256"] or sha(gt) != meta["gt_sha256"]:
                raise SystemExit(f"hash mismatch at index {idx}")
            lines = ctx.splitlines()
            local = C.local_window(tok, lines, 64)
            names = C.prefix_names(tok, ctx, 64)
            cand = [i for i in C.lexical_candidates(ctx, names) if i not in local]
            accept = [i for i, ln in enumerate(lines)
                      if ln.strip() == gt.strip() and i not in local]
            rec = {"source": meta.get("source", ""), "index": idx, "gt": gt, "context": ctx,
                   "local_lines": sorted(i + 1 for i in local),
                   "candidates": [i + 1 for i in cand],
                   "labels": [1 if i in set(accept) else 0 for i in cand]}
            buckets[meta["split"]].append(rec)
            seen += 1
            if seen % 20 == 0:
                print(f"  restored {seen}/{len(wanted)}", flush=True)
        time.sleep(a.sleep)

    if seen != len(wanted):
        raise SystemExit(f"restored {seen} of {len(wanted)} rows")
    a.out.mkdir(parents=True, exist_ok=True)
    for name, rows in buckets.items():
        path = a.out / f"{name}.jsonl"
        path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
                        encoding="utf-8", newline="\n")
        print(name, len(rows), "->", path)
    print("restored", seen, "rows")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
