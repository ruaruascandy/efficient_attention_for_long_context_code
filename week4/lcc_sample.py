"""Fixed-seed sample of the LCC-Python validation split, for manual review.

    python lcc_sample.py --n 30 --seed 20261207 --out results/lcc_sample_30

The script reads the public HuggingFace datasets-server (no token needed), samples
indices with random.Random(seed), fetches only those rows, and writes:

    sample.jsonl   one JSON per line: index, gt, context
    manifest.json  dataset, split, seed, n_rows, indices, per-row sha256
    review.md      summary + per-item sheet (target line, flags, short excerpts)

The review sheet is meant for a human check of the sampled items before any
automatic analyzer evaluation: is the target a real next line, is it blank or
copyable from the context, and does the Week-2 analyzer parse the context at all.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
import time
import urllib.request
from pathlib import Path

W4 = Path(__file__).resolve().parent
PROJECT = W4.parent
sys.path.insert(0, str(PROJECT / "week2" / "selection"))
sys.path.insert(0, str(PROJECT / "week3"))

DATASET = "microsoft/LCC_python"
CONFIG = "default"
BASE = "https://datasets-server.huggingface.co"
BT = chr(96)
FENCE = BT * 3


def get_json(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=60) as fh:
        return json.load(fh)


def get_row(idx: int, split: str) -> dict:
    url = (f"{BASE}/rows?dataset={DATASET.replace('/', '%2F')}&config={CONFIG}"
           f"&split={split}&offset={idx}&length=1")
    last = ""
    for attempt in range(5):
        try:
            data = get_json(url)
        except Exception as exc:  # noqa: BLE001 - retry transient API/network errors
            last = f"{type(exc).__name__}: {exc}"
            time.sleep(1.5 * (attempt + 1))
            continue
        rows = data.get("rows", [])
        if rows:
            return rows[0]["row"]
        last = str(data)[:200]
        time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"empty rows at validation index {idx}: {last}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="validation")
    ap.add_argument("--n", type=int, default=30)
    ap.add_argument("--seed", type=int, default=20261207)
    ap.add_argument("--out", type=Path, default=W4 / "results" / "lcc_sample_30")
    ap.add_argument("--manifest-out", type=Path, default=W4 / "manifests" / "lcc" / "LCC_Sample_Manifest.json")
    a = ap.parse_args()

    size = get_json(f"{BASE}/size?dataset={DATASET.replace('/', '%2F')}&config={CONFIG}&split={a.split}")
    entry = next(s for s in size["size"]["splits"] if s["split"] == a.split)
    n_rows = int(entry["num_rows"])
    rng = random.Random(a.seed)
    indices = sorted(rng.sample(range(n_rows), a.n))

    rows = []
    for k, idx in enumerate(indices):
        row = get_row(idx, a.split)
        rows.append({"index": idx, "gt": row["gt"], "context": row["context"]})
        if (k + 1) % 10 == 0:
            print(f"  fetched {k + 1}/{a.n}", flush=True)
        time.sleep(0.2)

    a.out.mkdir(parents=True, exist_ok=True)
    with (a.out / "sample.jsonl").open("w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")

    manifest = {"dataset": DATASET, "config": CONFIG, "split": a.split,
                "n_rows": n_rows, "seed": a.seed, "n": a.n, "indices": indices,
                "sha256": [hashlib.sha256(r["context"].encode("utf-8")).hexdigest() for r in rows]}
    manifest_text = json.dumps(manifest, indent=2) + "\n"
    with (a.out / "manifest.json").open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(manifest_text)
    a.manifest_out.parent.mkdir(parents=True, exist_ok=True)
    a.manifest_out.write_text(manifest_text, encoding="utf-8", newline="\n")

    import week2_mvp as w2
    flags = {"blank": 0, "copyable_full": 0, "copyable_substring": 0,
             "tail_copy": 0, "no_final_newline": 0, "multi_line_gt": 0,
             "analyzer_ok": 0, "analyzer_error": 0, "has_result_target": 0}
    lines = ["# LCC-Python validation sample - manual review sheet", "",
             f"Dataset: {DATASET}, split {a.split}, seed {a.seed}, "
             f"n_rows {n_rows}, n = {a.n}.", "",
             "Full contexts: sample.jsonl (local; not committed). Indices and hashes: "
             "manifest.json.", ""]
    sheet = []
    for r in rows:
        idx, gt, ctx = r["index"], r["gt"], r["context"]
        blank = not gt.strip()
        target_stripped = gt.strip()
        ctx_lines = ctx.splitlines()
        copyable = bool(target_stripped) and any(
            line.strip() == target_stripped for line in ctx_lines)
        substring = bool(target_stripped) and target_stripped in ctx
        tail = "\n".join(ctx.rstrip("\n").splitlines()[-5:])
        tail_copy = bool(target_stripped) and any(
            line.strip() == target_stripped for line in tail.splitlines())
        no_final = not ctx.endswith("\n")
        multi = "\n" in gt.strip()
        try:
            a2 = w2.analyze(ctx)
            analyzer = "ok"
            has_result = int(a2.target == "result")
            flags["analyzer_ok"] += 1
        except Exception as exc:  # noqa: BLE001 - we want the reason, not a crash
            analyzer = f"{type(exc).__name__}: {str(exc)[:90]}"
            has_result = 0
            flags["analyzer_error"] += 1
        flags["blank"] += int(blank)
        flags["copyable_full"] += int(copyable)
        flags["copyable_substring"] += int(substring)
        flags["tail_copy"] += int(tail_copy)
        flags["no_final_newline"] += int(no_final)
        flags["multi_line_gt"] += int(multi)
        flags["has_result_target"] += has_result
        target = gt.replace("\n", "\\n")
        if len(target) > 100:
            target = target[:97] + "..."
        sheet.append({"idx": idx, "target": target, "lines": len(ctx.splitlines()),
                      "chars": len(ctx), "blank": blank, "copyable": copyable,
                      "substring": substring, "tail_copy": tail_copy,
                      "no_final": no_final, "multi": multi,
                      "analyzer": analyzer})
    lines += ["## Summary", "", "| check | count |", "|---|---:|"]
    for k, v in flags.items():
        lines.append(f"| {k} | {v}/{a.n} |")
    lines += ["", "## Per-item sheet", "",
              "| # | index | gt (truncated) | ctx lines | flags | analyzer |",
              "|---:|---:|---|---:|---|---|"]
    for i, s in enumerate(sheet, 1):
        fs = []
        if s["blank"]: fs.append("blank")
        if s["copyable"]: fs.append("copyable_full")
        if s["substring"] and not s["copyable"]: fs.append("substring_only")
        if s["tail_copy"]: fs.append("tail_copy")
        if s["no_final"]: fs.append("no_final_newline")
        if s["multi"]: fs.append("multi_line")
        if s["analyzer"] != "ok": fs.append("analyzer_error")
        lines.append(f"| {i} | {s['idx']} | {BT}{s['target']}{BT} | {s['lines']} | "
                     f"{', '.join(fs) or 'none'} | {s['analyzer'][:60]} |")
    lines += ["", "## Excerpts (last 4 context lines, then the target)", ""]
    for i, r in enumerate(rows, 1):
        tail = r["context"].rstrip("\n").splitlines()[-4:]
        lines += [f"### {i}. index {r['index']}", FENCE + "python"]
        lines += tail + [">>> " + r["gt"].rstrip("\n")]
        lines += [FENCE, ""]
    (a.out / "review.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("wrote", a.out)
    print("flags", flags)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
