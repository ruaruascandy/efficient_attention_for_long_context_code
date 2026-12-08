"""Build automatic ranking samples from independent LCC training files.

A row is kept only when the target is a whole-line copy of a context line, so the
label is automatic (all full-line locations are positives). Candidates come from
the prefix-only lexical pool (last 64 Qwen tokens); the train/val/test split is by
a source hash of the first 40 context lines, so the same file/source is never on
both sides.

    cd week4
    python lcc_rank_data.py --n 400
    python lcc_rank_data.py --n 800 --seed 20261207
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


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=400)
    ap.add_argument("--seed", type=int, default=20261207)
    ap.add_argument("--split", default="train")
    ap.add_argument("--out", type=Path, default=W4 / "results" / "lcc_rank_data")
    a = ap.parse_args()

    tok = core.load_tokenizer()
    a.out.mkdir(parents=True, exist_ok=True)
    size = S.get_json(f"{S.BASE}/size?dataset={S.DATASET.replace('/', '%2F')}&config={S.CONFIG}&split={a.split}")
    entry = next(x for x in size["size"]["splits"] if x["split"] == a.split)
    n_rows = int(entry["num_rows"])
    rng = random.Random(a.seed)
    indices = sorted(rng.sample(range(n_rows), min(a.n, n_rows)))
    buckets = {"train": [], "val": [], "test": []}
    seen = 0
    for k, idx in enumerate(indices):
        row = S.get_row(idx, a.split)
        gt, ctx = row["gt"], row["context"]
        lines = ctx.splitlines()
        if not gt.strip() or gt.strip() not in [ln.strip() for ln in lines]:
            continue
        local = C.local_window(tok, lines, 64)
        names = C.prefix_names(tok, ctx, 64)
        cand = [i for i in C.lexical_candidates(ctx, names) if i not in local]
        accept = [i for i, ln in enumerate(lines)
                  if ln.strip() == gt.strip() and i not in local]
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
            print(f"  kept {seen} ({(k + 1)}/{len(indices)})", flush=True)
        time.sleep(0.15)

    for name, rows in buckets.items():
        path = a.out / f"{name}.jsonl"
        path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
                        encoding="utf-8", newline="\n")
        print(name, len(rows), "->", path)
    print("total kept", sum(len(v) for v in buckets.values()), "from", len(indices), "fetched")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
