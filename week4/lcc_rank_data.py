"""Build automatic ranking samples from the internal split of LCC test.

A row is kept only when the target is a whole-line copy of a context line, so the
label is automatic (all full-line locations are positives). Candidates come from
the prefix-only lexical pool (last 64 Qwen tokens). Rows are grouped by shared
normalized 20-line shingles (union-find) and split by group hash, so near-duplicate
blocks cannot cross train/val/test. The dev 30 sample and previous results/lcc_rank_data
groups are excluded by default; pass --no-exclude for a quick probe. The earlier
2,000-row run used only a first-40-line hash; see docs/lcc/history/LCC_Ranker_2000_Audit.md.

LCC's train split has empty gt fields, so it cannot provide labels. Use the test
split (default); it is independent of the 30 validation dev samples.

    cd week4
    python lcc_rank_data.py --n 400 --split test --no-exclude --out results/lcc_rank_data_quick
    python lcc_rank_data.py --n 10000 --split test --start 0 --batch 100 --sleep 2 --out results/lcc_rank_data_v2
    python lcc_rank_data.py --n 10000 --split test --start 0 --batch 100 --sleep 2 --out results/lcc_rank_data_v3 --exclude-data results/lcc_rank_data_v2

--n is the number of rows scanned (not the number kept). Rows are fetched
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


def split_for(src: str, val_pct: int = 10, test_pct: int = 10) -> str:
    h = int(src, 16) % 100
    train_end = 100 - val_pct - test_pct
    if h < train_end:
        return "train"
    if h < train_end + val_pct:
        return "val"
    return "test"


def normalized_lines(lines: list[str]) -> list[str]:
    out = []
    for line in lines:
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        out.append(s)
    return out


def shingles(lines: list[str], k: int) -> set[str]:
    norm = normalized_lines(lines)
    if not norm:
        return set()
    if len(norm) < k:
        return {hashlib.sha256("\n".join(norm).encode("utf-8")).hexdigest()}
    return {hashlib.sha256("\n".join(norm[i:i + k]).encode("utf-8")).hexdigest()
            for i in range(len(norm) - k + 1)}


def load_exclusions(sample_path: Path, data_dir: Path, k: int) -> set[str]:
    ex: set[str] = set()
    if sample_path.exists():
        for line in sample_path.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            if r.get("context"):
                ex |= shingles(r["context"].splitlines(), k)
    if data_dir.exists():
        for name in ("train.jsonl", "val.jsonl", "test.jsonl"):
            path = data_dir / name
            if not path.exists():
                continue
            for line in path.read_text(encoding="utf-8").splitlines():
                r = json.loads(line)
                if r.get("context"):
                    ex |= shingles(r["context"].splitlines(), k)
    return ex


def union_groups(records: list[dict]) -> list[str]:
    n = len(records)
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    first: dict[str, int] = {}
    for i, rec in enumerate(records):
        for h in rec["shingles"]:
            if h in first:
                union(i, first[h])
            else:
                first[h] = i
    groups: dict[int, list[dict]] = {}
    for i, rec in enumerate(records):
        groups.setdefault(find(i), []).append(rec)
    ids = {}
    for root, recs in groups.items():
        allsh = set()
        for r in recs:
            allsh |= r["shingles"]
        gid = hashlib.sha256("|".join(sorted(allsh)).encode("utf-8")).hexdigest()[:16]
        for r in recs:
            ids[id(r)] = gid
    return [ids[id(r)] for r in records]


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
    ap.add_argument("--out", type=Path, default=W4 / "results" / "lcc_rank_data_v2")
    ap.add_argument("--batch", type=int, default=50)
    ap.add_argument("--sleep", type=float, default=0.5)
    ap.add_argument("--retries", type=int, default=6)
    ap.add_argument("--start", type=int, default=None)
    ap.add_argument("--shingle", type=int, default=20)
    ap.add_argument("--val-pct", type=int, default=10)
    ap.add_argument("--test-pct", type=int, default=10)
    ap.add_argument("--exclude-sample", type=Path,
                    default=W4 / "results" / "lcc_sample_30" / "sample.jsonl")
    ap.add_argument("--exclude-data", type=Path, default=W4 / "results" / "lcc_rank_data")
    ap.add_argument("--no-exclude", action="store_true")
    a = ap.parse_args()

    if not a.no_exclude and a.out.resolve() == a.exclude_data.resolve():
        raise SystemExit("--out and --exclude-data must differ; use --no-exclude only for a probe")
    if a.split == "train":
        raise SystemExit("LCC train split has empty gt; use --split test")
    if a.val_pct < 0 or a.test_pct < 0 or a.val_pct + a.test_pct >= 100:
        raise SystemExit("--val-pct/--test-pct must be >= 0 and sum to < 100")
    if not a.no_exclude:
        old_ok = a.exclude_data.exists() and any(
            (a.exclude_data / f"{s}.jsonl").exists() for s in ("train", "val", "test"))
        if not old_ok:
            raise SystemExit(
                f"formal run needs exclusion data at {a.exclude_data}; "
                "rebuild it from the committed manifest with: "
                f"python lcc_rank_restore.py --manifest {W4 / 'manifests' / 'lcc' / 'LCC_Ranker_2000_Manifest.json'} "
                f"--out {a.exclude_data}  (or use --no-exclude for a probe). "
                f"If the manifest is missing, generate it in the lab with "
                f"python lcc_rank_manifest.py --data {a.exclude_data}")
        if not a.exclude_sample.exists():
            raise SystemExit(
                f"formal run needs the dev exclusion sample at {a.exclude_sample}; "
                "generate it with: python lcc_sample.py --n 30 --seed 20261207 "
                f"--out {a.exclude_sample.parent}  (or use --no-exclude for a probe)")

    tok = core.load_tokenizer()
    excluded = set() if a.no_exclude else load_exclusions(
        a.exclude_sample, a.exclude_data, a.shingle)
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
    records = []
    fetched = 0
    nonempty_gt = 0
    full_line = 0
    excluded_rows = 0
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
            hs = shingles(lines, a.shingle)
            if excluded and (hs & excluded):
                excluded_rows += 1
                continue
            src = source_id(lines)
            rec = {"source": src, "index": idx, "gt": gt, "context": ctx,
                   "local_lines": sorted(i + 1 for i in local),
                   "candidates": [i + 1 for i in cand],
                   "labels": [1 if i in set(accept) else 0 for i in cand],
                   "shingles": hs}
            records.append(rec)
            if len(records) % 10 == 0:
                print(f"  kept {len(records)} ({fetched} fetched, {excluded_rows} excluded)",
                      flush=True)
        time.sleep(a.sleep)

    print("fetched", fetched, "nonempty_gt", nonempty_gt, "full_line", full_line,
          "kept", len(records), "excluded_by_used_groups", excluded_rows)
    if fetched and nonempty_gt == 0:
        raise SystemExit(f"split {a.split!r} has no nonempty gt; use --split test")
    if not records:
        raise SystemExit("no copyable rows kept; increase --n or scan another window")

    group_ids = union_groups(records)
    buckets = {"train": [], "val": [], "test": []}
    for rec, gid in zip(records, group_ids):
        rec["group"] = gid
        del rec["shingles"]
        buckets[split_for(gid, a.val_pct, a.test_pct)].append(rec)

    for name, rows in buckets.items():
        path = a.out / f"{name}.jsonl"
        path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
                        encoding="utf-8", newline="\n")
        print(name, len(rows), "rows", len({r["group"] for r in rows}), "groups ->", path)
    print("total", len(records), "rows", len(set(group_ids)), "shingle groups",
          "from", fetched, "fetched rows; scanned", end - start)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
