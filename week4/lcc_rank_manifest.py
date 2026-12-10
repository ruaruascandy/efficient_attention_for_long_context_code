"""Write the index/hash manifest for the 295-row 2,000-scan exclusion set.

    cd week4
    python lcc_rank_manifest.py --data results/lcc_rank_data \
      --out manifests/lcc/LCC_Ranker_2000_Manifest.json

The manifest is committed; clean checkouts use it to rebuild the local exclusion
data with lcc_rank_restore.py. The old split used the first-40-line hash, so this
is a data-recovery manifest, not the new shingle split.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=Path("results") / "lcc_rank_data")
    ap.add_argument("--out", type=Path, default=None,
                    help="default: <data>/manifest.json; the archive requires explicit --out")
    ap.add_argument("--force", action="store_true",
                    help="allow writing the formal archive from a quick/trial or partial run")
    a = ap.parse_args()
    rows = []
    for split in ("train", "val", "test"):
        path = a.data / f"{split}.jsonl"
        if not path.exists():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            rows.append({
                "index": r["index"],
                "split": split,
                "source": r.get("source", ""),
                "context_sha256": sha(r["context"]),
                "gt_sha256": sha(r["gt"]),
            })
    if not rows:
        raise SystemExit(f"no rows under {a.data}")
    if a.out is None:
        a.out = a.data / "manifest.json"
    formal = (Path(__file__).resolve().parent / "manifests" / "lcc" / "LCC_Ranker_2000_Manifest.json").resolve()
    trial = any(x in a.data.name.lower() for x in ("quick", "trial", "smoke"))
    if a.out.resolve() == formal and not a.force:
        if trial:
            raise SystemExit("refusing to overwrite the formal 295-row manifest from a "
                             "quick/trial run; use --force or a separate --out")
        if len(rows) != 295:
            raise SystemExit(f"refusing to overwrite formal manifest with {len(rows)} rows; "
                             "use --force or a separate --out")
    rows.sort(key=lambda x: x["index"])
    manifest = {
        "dataset": "microsoft/LCC_python",
        "config": "default",
        "split": "test",
        "source": str(a.data),
        "n": len(rows),
        "scan_start": min(r["index"] for r in rows),
        "scan_end": max(r["index"] for r in rows),
        "split_note": "historical first-40-line-hash split; not the new shingle split",
        "rows": rows,
    }
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                     encoding="utf-8", newline="\n")
    print("wrote", a.out, "rows", len(rows), "scan", manifest["scan_start"], manifest["scan_end"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
