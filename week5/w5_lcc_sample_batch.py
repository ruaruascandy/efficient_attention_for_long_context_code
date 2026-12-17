"""Batch-prefetch wrapper around week4/lcc_sample.py.

The original ``lcc_sample.py`` requests one LCC row per HTTP call; sampling 500
rows in quick succession can hit the datasets-server HTTP 429 limit.  This
wrapper keeps the exact Week-4 sampling logic/output format (it calls the
original ``lcc_sample.main`` after prefetching the sampled rows through the
batched ``/rows`` endpoint).  ``--manifest-out`` is required so the original
30-row manifest cannot be overwritten accidentally.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
import time
from pathlib import Path

W5 = Path(__file__).resolve().parent
PROJECT = W5.parent
if str(PROJECT / "week4") not in sys.path:
    sys.path.insert(0, str(PROJECT / "week4"))
if str(PROJECT / "week2" / "selection") not in sys.path:
    sys.path.insert(0, str(PROJECT / "week2" / "selection"))
if str(PROJECT / "week3") not in sys.path:
    sys.path.insert(0, str(PROJECT / "week3"))
import lcc_sample as S  # noqa: E402


def fetch_batch(offset: int, length: int, split: str, retries: int = 8) -> list[dict]:
    url = (f"{S.BASE}/rows?dataset={S.DATASET.replace('/', '%2F')}"
           f"&config={S.CONFIG}&split={split}&offset={offset}&length={length}")
    last = ""
    for attempt in range(retries):
        try:
            data = S.get_json(url)
            rows = [x["row"] for x in data.get("rows", [])]
            if len(rows) == length:
                return rows
            last = f"short response {len(rows)}/{length}"
        except Exception as exc:  # noqa: BLE001
            last = f"{type(exc).__name__}: {exc}"
        time.sleep(min(60.0, 4.0 * (attempt + 1)))
    raise RuntimeError(f"batch fetch failed at offset {offset}: {last}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="validation")
    ap.add_argument("--n", type=int, default=500)
    ap.add_argument("--seed", type=int, default=20261217)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--manifest-out", type=Path, required=True)
    ap.add_argument("--batch", type=int, default=100)
    a = ap.parse_args()

    size = S.get_json(f"{S.BASE}/size?dataset={S.DATASET.replace('/', '%2F')}"
                      f"&config={S.CONFIG}&split={a.split}")
    entry = next(x for x in size["size"]["splits"] if x["split"] == a.split)
    n_rows = int(entry["num_rows"])
    indices = sorted(random.Random(a.seed).sample(range(n_rows), a.n))
    needed = set(indices)
    cache: dict[int, dict] = {}
    for offset in range(0, n_rows, a.batch):
        end = min(n_rows, offset + a.batch)
        if not (needed & set(range(offset, end))):
            continue
        rows = fetch_batch(offset, end - offset, a.split)
        for rel, row in enumerate(rows):
            idx = offset + rel
            if idx in needed:
                cache[idx] = row
        print(f"  prefetched through {end}/{n_rows} ({len(cache)}/{a.n} needed)", flush=True)
        time.sleep(0.25)
    if len(cache) != len(indices):
        raise RuntimeError(f"prefetched {len(cache)} rows for {len(indices)} indices")

    def cached_get_row(idx: int, split: str) -> dict:
        if idx not in cache:
            raise RuntimeError(f"sampled index {idx} was not prefetched")
        return cache[idx]

    original_get_row = S.get_row
    original_sleep = S.time.sleep
    S.get_row = cached_get_row
    S.time.sleep = lambda _seconds: None
    try:
        sys.argv = [
            "lcc_sample.py", "--split", a.split, "--n", str(a.n),
            "--seed", str(a.seed), "--out", str(a.out),
            "--manifest-out", str(a.manifest_out),
        ]
        return int(S.main())
    finally:
        S.get_row = original_get_row
        S.time.sleep = original_sleep


if __name__ == "__main__":
    raise SystemExit(main())
