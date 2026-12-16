"""Non-copy dependency benchmark for real-code evidence selection.

The benchmark is built only from human-reviewed LCC rows whose target is not a
whole-line copy of context and whose reviewed evidence includes at least one
remote line.  Contexts are kept out of the committed manifest (only hashes and
line-level labels are stored); evaluation joins the manifest with a local
``sample.jsonl``.

Subcommands:
  sample  create a blind annotation worksheet from the LCC validation/test split
  build   convert reviewed annotations into a benchmark manifest
  audit   verify a manifest against its sample and (optional) annotation CSV

Examples (from week5/):
  python w5_dep_bench.py build --sample ../week4/results/lcc_sample_30/sample.jsonl \
      --csv ../week4/annotations/lcc/LCC_Sample_Verification_ZH.csv \
      --out manifests/lcc/W5_Dependency_Benchmark_Dev.json \
      --out-jsonl results/w5_dep_bench_dev.jsonl --source lcc_validation
  python w5_dep_bench.py sample --n 100 --split test --seed 20261216 \
      --out-dir results/w5_dep_sample_100
  python w5_dep_bench.py audit --manifest manifests/lcc/W5_Dependency_Benchmark_Dev.json \
      --sample ../week4/results/lcc_sample_30/sample.jsonl
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import sys
import time
from pathlib import Path

from w5_common import W4, W5, read_jsonl, relpath, sha256_text, write_json, write_jsonl
import w5_candidates as W5C
import w3_core as core
import lcc_coverage as C
import lcc_rank_data as R4
import lcc_sample as S4

ANNOTATION_FIELDS = [
    "index", "target", "context_lines", "target_chars",
    "precheck_copyable", "precheck_docstring", "precheck_analyzer",
    "verdict_target_ok", "verdict_target_type", "verdict_copyable",
    "evidence_lines", "evidence_note", "reviewer", "date",
]


def load_annotations(path: Path) -> dict[int, dict]:
    with Path(path).open(encoding="utf-8-sig", newline="") as fh:
        return {int(r["index"]): r for r in csv.DictReader(fh)}


def is_copyable(target: str, lines: list[str]) -> bool:
    t = target.strip()
    return bool(t) and any(line.strip() == t for line in lines)


def looks_docstring(target: str) -> bool:
    s = target.strip()
    return s.startswith('"""') or s.startswith("'''") or s in ('"""', "'''")


def reviewed_dependency_verdict(verdict: dict) -> tuple[bool, str]:
    if verdict.get("verdict_target_ok", "").strip().lower() != "yes":
        return False, "target_not_ok"
    if verdict.get("verdict_copyable", "").strip().lower() != "no":
        return False, "copyable"
    if not C.parse_evidence(verdict.get("evidence_lines", "")):
        return False, "no_evidence"
    return True, "ok"


def build_manifest(sample_rows: list[dict], annotations: dict[int, dict], tok,
                   local_tokens: int = 64, name: str = "W5 LCC non-copy dependency benchmark",
                   source: str = "lcc_validation") -> dict:
    rows = []
    reasons: dict[str, int] = {}
    for row in sample_rows:
        idx = int(row["index"])
        ctx, gt = row["context"], row["gt"]
        lines = ctx.splitlines()
        verdict = annotations.get(idx)
        if verdict is None:
            reasons["not_reviewed"] = reasons.get("not_reviewed", 0) + 1
            continue
        ok, why = reviewed_dependency_verdict(verdict)
        if not ok:
            reasons[why] = reasons.get(why, 0) + 1
            continue
        evidence = [i for i in C.parse_evidence(verdict["evidence_lines"])
                    if 1 <= i <= len(lines)]
        if not evidence:
            reasons["evidence_out_of_range"] = reasons.get("evidence_out_of_range", 0) + 1
            continue
        if is_copyable(gt, lines):
            reasons["copyable_detected"] = reasons.get("copyable_detected", 0) + 1
            continue
        local = C.local_window(tok, lines, local_tokens)
        remote = [i - 1 for i in evidence if (i - 1) not in local]
        if not remote:
            reasons["no_remote_evidence"] = reasons.get("no_remote_evidence", 0) + 1
            continue
        prep = W5C.prepare_context(tok, ctx, local_tokens)
        pool = set(prep["candidates"])
        remote_set = set(remote)
        rows.append({
            "index": idx,
            "context_sha256": sha256_text(ctx),
            "gt_sha256": sha256_text(gt),
            "target_lines": len(gt.splitlines()),
            "target_chars": len(gt),
            "copyable": False,
            "target_type": verdict.get("verdict_target_type", "").strip(),
            "evidence_lines": evidence,
            "remote_evidence_lines": sorted(i + 1 for i in remote),
            "local_lines": sorted(i + 1 for i in local),
            "evidence_note": verdict.get("evidence_note", "").strip(),
            "reviewer": verdict.get("reviewer", "").strip(),
            "date": verdict.get("date", "").strip(),
            "v2_pool_size": len(prep["candidates"]),
            "v2_pool_contains_remote_evidence": bool(remote_set & pool),
            "v2_pool_remote_evidence_hits": len(remote_set & pool),
        })
        reasons["ok"] = reasons.get("ok", 0) + 1
    return {
        "name": name, "source": source, "local_tokens": int(local_tokens),
        "n": len(rows), "counts": reasons, "rows": rows,
    }


def merge_benchmark(manifest: dict, sample_rows: list[dict]) -> list[dict]:
    by_index = {int(r["index"]): r for r in sample_rows}
    out = []
    for meta in manifest["rows"]:
        idx = int(meta["index"])
        row = by_index.get(idx)
        if row is None:
            raise ValueError(f"benchmark index {idx} missing from sample")
        if sha256_text(row["context"]) != meta["context_sha256"]:
            raise ValueError(f"context hash mismatch at index {idx}")
        if sha256_text(row["gt"]) != meta["gt_sha256"]:
            raise ValueError(f"gt hash mismatch at index {idx}")
        out.append({**meta, "context": row["context"], "gt": row["gt"]})
    return out


def audit_manifest(manifest: dict, sample_rows: list[dict],
                   annotations: dict[int, dict] | None = None,
                   tok=None, local_tokens: int | None = None) -> dict:
    errors = []
    by_index = {int(r["index"]): r for r in sample_rows}
    seen = set()
    local_tokens = int(local_tokens if local_tokens is not None else manifest.get("local_tokens", 64))
    for meta in manifest.get("rows", []):
        idx = int(meta["index"])
        if idx in seen:
            errors.append(f"duplicate index {idx}")
        seen.add(idx)
        row = by_index.get(idx)
        if row is None:
            errors.append(f"index {idx}: missing sample row")
            continue
        ctx, gt = row["context"], row["gt"]
        if sha256_text(ctx) != meta.get("context_sha256"):
            errors.append(f"index {idx}: context hash mismatch")
        if sha256_text(gt) != meta.get("gt_sha256"):
            errors.append(f"index {idx}: gt hash mismatch")
        lines = ctx.splitlines()
        if is_copyable(gt, lines):
            errors.append(f"index {idx}: target is a full-line copy")
        ev = [int(x) for x in meta.get("evidence_lines", [])]
        if not ev:
            errors.append(f"index {idx}: empty evidence_lines")
        if any(x < 1 or x > len(lines) for x in ev):
            errors.append(f"index {idx}: evidence line out of range")
        if annotations is not None:
            verdict = annotations.get(idx)
            if verdict is None:
                errors.append(f"index {idx}: no annotation row")
            else:
                ok, why = reviewed_dependency_verdict(verdict)
                if not ok:
                    errors.append(f"index {idx}: annotation verdict {why}")
                if C.parse_evidence(verdict.get("evidence_lines", "")) != ev:
                    errors.append(f"index {idx}: evidence differs from annotation CSV")
        if tok is not None:
            local = C.local_window(tok, lines, local_tokens)
            if not any((x - 1) not in local for x in ev):
                errors.append(f"index {idx}: no remote evidence under local_tokens={local_tokens}")
    return {"ok": not errors, "n": len(manifest.get("rows", [])),
            "errors": errors, "n_sample": len(sample_rows)}


def worksheet_row(row: dict) -> dict:
    ctx, gt = row["context"], row["gt"]
    lines = ctx.splitlines()
    try:
        import week2_mvp as w2

        w2.analyze(ctx)
        analyzer = "ok"
    except Exception as exc:  # noqa: BLE001
        analyzer = f"{type(exc).__name__}: {str(exc)[:90]}"
    return {
        "index": row["index"],
        "target": gt,
        "context_lines": len(lines),
        "target_chars": len(gt),
        "precheck_copyable": "yes" if is_copyable(gt, lines) else "no",
        "precheck_docstring": "yes" if looks_docstring(gt) else "no",
        "precheck_analyzer": analyzer,
        "verdict_target_ok": "", "verdict_target_type": "", "verdict_copyable": "",
        "evidence_lines": "", "evidence_note": "", "reviewer": "", "date": "",
    }


def cmd_build(a) -> int:
    tok = core.load_tokenizer()
    sample = read_jsonl(a.sample)
    annotations = load_annotations(a.csv)
    manifest = build_manifest(sample, annotations, tok, a.local_tokens, a.name, a.source)
    audit = audit_manifest(manifest, sample, annotations, tok, a.local_tokens)
    if not audit["ok"]:
        print(json.dumps(audit, ensure_ascii=False, indent=2), file=sys.stderr)
        return 1
    write_json(a.out, manifest)
    if a.out_jsonl:
        write_jsonl(a.out_jsonl, merge_benchmark(manifest, sample))
    print(json.dumps({"n": manifest["n"], "counts": manifest["counts"],
                      "out": str(a.out)}, ensure_ascii=False, indent=2))
    return 0


def cmd_audit(a) -> int:
    manifest = json.loads(a.manifest.read_text(encoding="utf-8"))
    sample = read_jsonl(a.sample)
    annotations = load_annotations(a.csv) if a.csv else None
    tok = core.load_tokenizer()
    result = audit_manifest(manifest, sample, annotations, tok, a.local_tokens)
    write_json(a.out, result)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["ok"] else 1


def cmd_sample(a) -> int:
    tok = core.load_tokenizer()
    excluded_indices: set[int] = set()
    excluded_shingles: set[str] = set()
    if not a.no_exclude and a.exclude_sample.exists():
        for row in read_jsonl(a.exclude_sample):
            excluded_indices.add(int(row["index"]))
            if row.get("context"):
                excluded_shingles |= R4.shingles(row["context"].splitlines(), a.shingle)
    elif not a.no_exclude:
        print(f"warning: exclusion sample missing: {a.exclude_sample}", file=sys.stderr)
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
    start = rng.randrange(0, max(1, n_rows - a.scan)) if a.start is None else int(a.start)
    end = min(n_rows, start + a.scan)
    rows: list[dict] = []
    fetched = scanned = 0
    for off in range(start, end, a.batch):
        batch = R4.fetch_rows(off, min(a.batch, end - off), a.split, a.retries)
        fetched += len(batch)
        for rel, row in enumerate(batch):
            idx = off + rel
            scanned += 1
            gt, ctx = row.get("gt", ""), row.get("context", "")
            if not gt.strip() or is_copyable(gt, ctx.splitlines()):
                continue
            if idx in excluded_indices:
                continue
            if excluded_shingles and (R4.shingles(ctx.splitlines(), a.shingle) & excluded_shingles):
                continue
            prep = W5C.prepare_context(tok, ctx, 64)
            if not prep["candidates"]:
                continue
            if a.skip_docstring and looks_docstring(gt):
                continue
            rows.append({"index": idx, "gt": gt, "context": ctx})
            if len(rows) % 10 == 0:
                print(f"  collected {len(rows)} ({scanned} scanned, {fetched} fetched)", flush=True)
            if len(rows) >= a.n:
                break
        time.sleep(a.sleep)
        if len(rows) >= a.n:
            break
    if not rows:
        raise SystemExit("no non-copy rows collected; increase --scan or change --split")
    a.out_dir.mkdir(parents=True, exist_ok=True)
    write_jsonl(a.out_dir / "sample.jsonl", rows)
    with (a.out_dir / "worksheet.csv").open("w", newline="", encoding="utf-8") as fh:
        wr = csv.DictWriter(fh, fieldnames=ANNOTATION_FIELDS)
        wr.writeheader()
        for row in rows:
            wr.writerow(worksheet_row(row))
    manifest = {
        "dataset": S4.DATASET, "config": S4.CONFIG, "split": a.split,
        "seed": a.seed, "requested": a.n, "collected": len(rows),
        "scan_start": start, "scan_end": end, "scanned": scanned,
        "shingle": a.shingle, "skip_docstring": a.skip_docstring,
        "indices": [r["index"] for r in rows],
        "sha256": [sha256_text(r["context"]) for r in rows],
        "gt_sha256": [sha256_text(r["gt"]) for r in rows],
        "exclude_sample": relpath(a.exclude_sample),
    }
    write_json(a.out_dir / "manifest.json", manifest)
    print(f"wrote {len(rows)} rows -> {a.out_dir}; fill worksheet.csv, then run build")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    b = sub.add_parser("build")
    b.add_argument("--sample", type=Path, required=True)
    b.add_argument("--csv", type=Path, required=True)
    b.add_argument("--out", type=Path, required=True)
    b.add_argument("--out-jsonl", type=Path, default=None)
    b.add_argument("--source", default="lcc_validation")
    b.add_argument("--name", default="W5 LCC non-copy dependency benchmark")
    b.add_argument("--local-tokens", type=int, default=64)
    b.set_defaults(func=cmd_build)

    au = sub.add_parser("audit")
    au.add_argument("--manifest", type=Path, required=True)
    au.add_argument("--sample", type=Path, required=True)
    au.add_argument("--csv", type=Path, default=None)
    au.add_argument("--out", type=Path, default=W5 / "results" / "w5_dep_audit.json")
    au.add_argument("--local-tokens", type=int, default=None)
    au.set_defaults(func=cmd_audit)

    s = sub.add_parser("sample")
    s.add_argument("--n", type=int, default=100)
    s.add_argument("--scan", type=int, default=1000)
    s.add_argument("--split", default="test")
    s.add_argument("--seed", type=int, default=20261216)
    s.add_argument("--start", type=int, default=None)
    s.add_argument("--batch", type=int, default=100)
    s.add_argument("--sleep", type=float, default=1.0)
    s.add_argument("--retries", type=int, default=6)
    s.add_argument("--shingle", type=int, default=20)
    s.add_argument("--skip-docstring", action="store_true")
    s.add_argument("--no-exclude", action="store_true")
    s.add_argument("--exclude-sample", type=Path,
                   default=W4 / "results" / "lcc_sample_30" / "sample.jsonl")
    s.add_argument("--out-dir", type=Path, default=W5 / "results" / "w5_dep_sample")
    s.set_defaults(func=cmd_sample)

    a = ap.parse_args()
    return int(a.func(a))


if __name__ == "__main__":
    raise SystemExit(main())
