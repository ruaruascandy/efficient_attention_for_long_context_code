"""Build the transfer bundle for the lab machine (Week 4).

    python week4/make_bundle.py        ->  dist/week4_lab.tgz

Contents
    week4/                    code, docs, committed data (paired_*.jsonl, audit.json)
    week1/dataset.py          the restricted interpreter (label checks)
    week1/data/test.jsonl     readout gate + lab_check
    week1/data/validation.jsonl
    week3/w3_core.py          tokenizer, prompt, masks, statistics
    week3/w3_run.py           mask recipes + digit readout
    week3/w3_gate.py          readout gate
    week3/lab_check.py        4-D mask pass-through check
    week3/_ref/tokenizer/**   bundled Qwen tokenizer (offline)

Excluded: results, local weights (_ref/qwen*), __pycache__, test scratch dirs.
"""
from __future__ import annotations

import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "dist" / "week4_lab.tgz"

WEEK3_KEEP = {"w3_core.py", "w3_run.py", "w3_gate.py", "lab_check.py"}
WEEK1_KEEP = {"dataset.py", "data/test.jsonl", "data/validation.jsonl"}
WEEK2_KEEP = {"selection/week2_mvp.py"}
EXCLUDE_DIR_NAMES = {"__pycache__", "results", "results_smoke", "_pair_test_tmp",
                     "_sbx_probe", "data_smoke"}


def wanted_week4(rel: Path) -> bool:
    if any(part in EXCLUDE_DIR_NAMES for part in rel.parts):
        return False
    if rel.name in {"_err.txt"}:
        return False
    if "_ref" in rel.parts:  # no local weights inside week4 either
        return False
    return True


def main() -> int:
    files: list[tuple[Path, str]] = []
    for p in sorted((ROOT / "week4").rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(ROOT)
        if wanted_week4(rel):
            files.append((p, rel.as_posix()))

    for name in sorted(WEEK3_KEEP):
        p = ROOT / "week3" / name
        if not p.exists():
            print(f"missing required file: week3/{name}", file=sys.stderr)
            return 1
        files.append((p, f"week3/{name}"))
    for name in sorted(WEEK1_KEEP):
        p = ROOT / "week1" / name
        if not p.exists():
            print(f"missing required file: week1/{name}", file=sys.stderr)
            return 1
        files.append((p, f"week1/{name}"))
    for name in sorted(WEEK2_KEEP):
        p = ROOT / "week2" / name
        if not p.exists():
            print(f"missing required file: week2/{name}", file=sys.stderr)
            return 1
        files.append((p, f"week2/{name}"))

    tok_dir = ROOT / "week3" / "_ref" / "tokenizer"
    if not tok_dir.is_dir():
        print(f"missing tokenizer: {tok_dir}", file=sys.stderr)
        return 1
    for p in sorted(tok_dir.rglob("*")):
        if p.is_file():
            files.append((p, p.relative_to(ROOT).as_posix()))

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(OUT, "w:gz", format=tarfile.PAX_FORMAT) as tf:
        for path, arcname in files:
            info = tf.gettarinfo(str(path), arcname=arcname)
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            info.mode = 0o755 if arcname.endswith(".sh") else 0o644
            with path.open("rb") as fh:
                tf.addfile(info, fh)

    size = OUT.stat().st_size / 2**20
    print(f"{OUT}  {size:.1f} MB  {len(files)} files")
    with tarfile.open(OUT) as tf:
        names = tf.getnames()
        leaked = [n for n in names if "qwen" in n.lower()]
        mode = tf.getmember("week4/run_w4.sh").mode
    if leaked:
        print("weights leaked into bundle:", leaked[:3], file=sys.stderr)
        return 1
    print(f"run_w4.sh mode: {oct(mode)}   tokenizer files: {sum('_ref/tokenizer' in n for n in names)}")
    print(f"data files: {[n for n in names if n.endswith('.jsonl')][:6]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
