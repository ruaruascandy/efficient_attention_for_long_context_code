"""Build automatic ranking samples from independent LCC training files.

A row is kept only when the target is a whole-line copy of a context line, so the
label is automatic (all full-line locations are positives). Candidates come from
the prefix-only lexical pool (last 64 Qwen tokens); the train/val/test split is by
the hash of the first 40 context lines. This is not a near-duplicate grouping:
two 65-66 line shared blocks were found across splits in the first run, so the
next round should group by shared normalized shingles before splitting.

LCC's train split has empty gt fields, so it cannot provide labels. Use the test
split (default); it is independent of the 30 validation dev samples.

    cd week4
    python lcc_rank_data.py --n 400 --split test      # quick run, ~50 kept
    python lcc_rank_data.py --n 2000 --split test --start 7831 --batch 100 --sleep 2

--n is the number of train rows scanned (not the number kept). Rows are fetched
in contiguous batches from a random start to avoid one HTTP request per row and
the datasets-server 429 rate limit.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
import time
from pathlib import Path

W4 = Path(__file__).resolve().parent
sys.path.insert(0, str(W4))
import lcc_coverage as C  # noqa: E402
import lcc_sample as S  # noqa: E402
import w3_core as core  # noqa: E402


def source_id(lines: list[str]) -> str:
    return hashlib.sha256("\n".join(lines[:40]).encode("utf-8")).hexdigest()[:16]


def split_for(src: str) -> str:
    h = int(src, 16) % 10
    return "train" if h < 8 else ("val" if h == 8 else "test")


def fetch_rows(start: int, length: int, split: str, retries: int) -> list[dict]:
    url = (f"{S.BASE}/rows?dataset={S.DATASET.replace('/', '%2F')}&config={S.CONFIG}"
           f"&split={split}&offset={start}&length={length}")
    last = ""
    for attempt in range(retries):
        try:
            data = S.get_json(url)
            rows = [x["row"] for x in data.get("rows", [])]
            if len(rows) == length:
                return rows
            last = f"short response: {len(rows)}/{length}"
        except Exception as exc:  # noqa: BLE001
            last = f"{type(exc).__name__}: {exc}"
        time.sleep(min(60.0, 5.0 * (attempt + 1)))
    raise RuntimeError(f"batch fetch failed at offset {start}: {last}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=400, help="number of train rows to scan")
    ap.add_argument("--seed", type=int, default=20261207)
    ap.add_argument("--split", default="test",
                    help="LCC split with gt labels; train has empty gt, so default is test")
    ap.add_argument("--out", type=Path, default=W4 / "results" / "lcc_rank_data")
    ap.add_argument("--batch", type=int, default=50)
    ap.add_argument("--sleep", type=float, default=0.5)
    ap.add_argument("--retries", type=int, default=6)
    ap.add_argument("--start", type=int, default=None)
    a = ap.parse_args()

    if a.split == "train":
        raise SystemExit("LCC train split has empty gt; use --split test")
    tok = core.load_tokenizer()
    a.out.mkdir(parents=True, exist_ok=True)
    size_url = f"{S.BASE}/size?dataset={S.DATASET.replace('/', '%2F')}&config={S.CONFIG}&split={a.split}"
    size = None
    for attempt in range(a.retries):
        try:
            size = S.get_json(size_url)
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
    buckets = {"train": [], "val": [], "test": []}
    seen = 0
    fetched = 0
    nonempty_gt = 0
    full_line = 0
    for off in range(start, end, a.batch):
        rows_batch = fetch_rows(off, min(a.batch, end - off), a.split, a.retries)
        fetched += len(rows_batch)
        for rel, row in enumerate(rows_batch):
            idx = off + rel
            gt, ctx = row["gt"], row["context"]
            lines = ctx.splitlines()
            if gt.strip():
                nonempty_gt += 1
            full = [i for i, ln in enumerate(lines) if ln.strip() == gt.strip()] if gt.strip() else []
            if full:
                full_line += 1
            if not full:
                continue
            local = C.local_window(tok, lines, 64)
            names = C.prefix_names(tok, ctx, 64)
            cand = [i for i in C.lexical_candidates(ctx, names) if i not in local]
            accept = [i for i in full if i not in local]
            pos = [i for i in accept if i in set(cand)]
            neg = [i for i in cand if i not in set(accept)]
            if not pos or not neg:
                continue
            src = source_id(lines)
            rec = {"source": src, "index": idx, "gt": gt, "context": ctx,
                   "local_lines": sorted(i + 1 for i in local),
                   "candidates": [i + 1 for i in cand],
                   "labels": [1 if i in set(accept) else 0 for i in cand]}
            buckets[split_for(src)].append(rec)
            seen += 1
            if seen % 10 == 0:
                print(f"  kept {seen} ({fetched} fetched)", flush=True)
        time.sleep(a.sleep)

    print("fetched", fetched, "nonempty_gt", nonempty_gt, "full_line", full_line,
          "kept", sum(len(v) for v in buckets.values()))
    if fetched and nonempty_gt == 0:
        raise SystemExit(f"split {a.split!r} has no nonempty gt; use --split test")
    if sum(len(v) for v in buckets.values()) == 0:
        raise SystemExit("no copyable rows kept; increase --n or scan another window")

    for name, rows in buckets.items():
        path = a.out / f"{name}.jsonl"
        path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
                        encoding="utf-8", newline="\n")
        print(name, len(rows), "->", path)
    print("total kept", sum(len(v) for v in buckets.values()),
          "from", fetched, "fetched rows; scanned", end - start)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
