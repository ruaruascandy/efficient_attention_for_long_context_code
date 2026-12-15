"""Export the fixed-seed LCC sample as one readable folder per item.

    python lcc_export_readable.py

Input:  results/lcc_sample_30/sample.jsonl (machine format; do not read by hand)
Output: results/lcc_readable/
        README.md                 index with links and precheck flags
        item_XX_index_NNNN/
            context.py            full context, real newlines
            context_numbered.txt  same, with 1-based line numbers
            target.txt            the next line
            review.md             per-item fill-in form

The script is committed; the bundle itself stays under results/ (gitignored).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

W4 = Path(__file__).resolve().parent
PROJECT = W4.parent
sys.path.insert(0, str(PROJECT / "week2" / "selection"))
sys.path.insert(0, str(PROJECT / "week3"))
import week2_mvp as w2  # noqa: E402

BT = chr(96)
FENCE = BT * 3
DOCSTRING = {3713, 5088}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", type=Path, default=W4 / "results" / "lcc_sample_30" / "sample.jsonl")
    ap.add_argument("--out", type=Path, default=W4 / "results" / "lcc_readable")
    a = ap.parse_args()

    rows = [json.loads(line) for line in a.sample.read_text(encoding="utf-8").splitlines()]
    digest = hashlib.sha256(a.sample.read_bytes()).hexdigest()
    a.out.mkdir(parents=True, exist_ok=True)
    index = []
    for i, r in enumerate(rows, 1):
        idx, gt, ctx = r["index"], r["gt"], r["context"]
        folder = a.out / f"item_{i:02d}_index_{idx}"
        folder.mkdir(exist_ok=True)
        ctx_text = ctx if ctx.endswith("\n") else ctx + "\n"
        (folder / "context.py").write_text(ctx_text, encoding="utf-8")
        (folder / "target.txt").write_text(gt, encoding="utf-8")
        numbered = "\n".join(f"{n:4d} | {line}" for n, line in enumerate(ctx.splitlines(), 1))
        (folder / "context_numbered.txt").write_text(numbered + "\n", encoding="utf-8")
        target_stripped = gt.strip()
        copyable = bool(target_stripped) and any(
            line.strip() == target_stripped for line in ctx.splitlines())
        substring = bool(target_stripped) and target_stripped in ctx
        try:
            w2.analyze(ctx)
            ana = "parsed"
        except Exception as exc:  # noqa: BLE001 - record the reason
            ana = f"{type(exc).__name__}: {str(exc)[:70]}"
        target = gt.rstrip("\n").replace("\n", "\\n")
        short = target if len(target) <= 90 else target[:87] + "..."
        review = [
            f"# Item {i:02d} - LCC validation index {idx}", "",
            f"- context: `context.py` ({len(ctx.splitlines())} lines); "
            f"numbered copy: `context_numbered.txt`",
            f"- target: `target.txt`",
            f"- precheck copyable (full line): `{'yes' if copyable else 'no'}`",
            f"- precheck substring (not counted as copy): `{'yes' if substring else 'no'}`",
            f"- precheck docstring: `{'yes' if idx in DOCSTRING else 'no'}`",
            f"- week2 analyzer: `{ana}`", "",
            "## Target", "", FENCE + "python", gt.rstrip("\n"), FENCE, "",
            "## Fill-in (copy to the CSV row with this index)", "",
            "- verdict_target_ok: ",
            "- verdict_target_type: ",
            "- verdict_copyable: ",
            "- evidence_lines (1-based, e.g. 12-18;44): ",
            "- evidence_note: ",
            "- reviewer: ",
            "- date: ",
        ]
        (folder / "review.md").write_text("\n".join(review) + "\n", encoding="utf-8")
        index.append((i, idx, short, len(ctx.splitlines()), copyable, ana, folder.name))

    lines = [
        "# LCC-Python 30-sample readable review bundle", "",
        f"Source: `{a.sample.as_posix()}` ({digest}).", "",
        "Do not read sample.jsonl by hand; use the folders below. Each folder has "
        "`context.py` (full context), `context_numbered.txt` (1-based line numbers), "
        "`target.txt` and `review.md` (fill-in form).", "",
        "Record the verdicts in `annotations/lcc/LCC_Sample_Verification_ZH.csv` (or in each review.md and "
        "copy them over). Evidence line numbers refer to `context.py` / "
        "`context_numbered.txt`, 1-based.", "",
        "| # | index | target (truncated) | ctx lines | copy full | analyzer | folder |",
        "|---:|---:|---|---:|---|---|---|",
    ]
    for i, idx, short, nlines, copyable, ana, folder in index:
        lines.append(f"| {i} | {idx} | `{short}` | {nlines} | "
                     f"{'yes' if copyable else 'no'} | {ana[:45]} | [{folder}]({folder}/context.py) |")
    (a.out / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("wrote", a.out, "items", len(index))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
