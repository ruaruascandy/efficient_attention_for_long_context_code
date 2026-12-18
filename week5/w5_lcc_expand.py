"""Build an independent LCC expansion set from a 500-row candidate sample.

The candidate sample is created first with Week 4's ``lcc_sample.py`` and a
**new** ``--manifest-out`` (never the original 30-row manifest):

    cd week5
    python ../week4/lcc_sample.py --split validation --n 500 --seed 20261217 \
      --out results/lcc_expand/candidates_500 \
      --manifest-out manifests/lcc/LCC_Expand500_Manifest.json
    python w5_lcc_expand.py \
      --candidates results/lcc_expand/candidates_500/sample.jsonl \
      --candidate-manifest manifests/lcc/LCC_Expand500_Manifest.json \
      --out results/lcc_expand/selected_270 \
      --manifest-dir manifests/lcc

The original 30 reviewed rows are the dev set and are never rewritten.  This
script excludes them by index and context hash, removes duplicates/invalid
rows, checks Qwen token lengths, then deterministically selects 270 rows:
70 for human annotation (with the Week-4 review worksheet schema) and 200 as
an independent, unannotated test set.  All three sets are saved separately.
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import statistics
import sys
from collections import Counter
from pathlib import Path

from w5_common import (W4, W5, encode_ids, line_token_positions, read_jsonl,
                       relpath, sha256_text, write_json, write_jsonl)
import w5_dep_bench as D
import lcc_rank_data as R4
import w3_core as core


def norm_context(context: str) -> str:
    """Canonical context for duplicate detection (trailing spaces ignored)."""
    return "\n".join(line.rstrip() for line in context.splitlines())


def load_manifest(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def load_sample(path: Path) -> list[dict]:
    rows = read_jsonl(path)
    for row in rows:
        if not {"index", "gt", "context"} <= set(row):
            raise ValueError(f"candidate row missing index/gt/context in {path}")
    return rows


def write_sample(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        for row in rows:
            # Keep the same three fields/order as week4/lcc_sample.py output.
            fh.write(json.dumps({"index": int(row["index"]), "gt": row["gt"],
                                 "context": row["context"]},
                                ensure_ascii=False) + "\n")


def manifest_for(rows: list[dict], base: dict, role: str, selection_seed: int,
                 candidate_manifest: Path) -> dict:
    return {
        "dataset": base.get("dataset", "microsoft/LCC_python"),
        "config": base.get("config", "default"),
        "split": base.get("split", "validation"),
        "n_rows": base.get("n_rows"),
        "seed": base.get("seed"),
        "selection_seed": int(selection_seed),
        "n": len(rows),
        "indices": [int(r["index"]) for r in rows],
        "sha256": [sha256_text(r["context"]) for r in rows],
        "role": role,
        "candidate_manifest": relpath(candidate_manifest),
    }


def _lengths(tok, row: dict) -> tuple[int, int, int]:
    ctx_tokens = len(encode_ids(tok, row["context"]))
    tgt_tokens = len(encode_ids(tok, row["gt"]))
    return ctx_tokens, tgt_tokens, ctx_tokens + tgt_tokens


def _eval_token_checks(tok, row: dict) -> tuple[int, int, bool, bool]:
    """Checks matching w5_lcc_eval_v2 row admission (boundary + line map)."""
    ctx, gt = row["context"], row["gt"]
    ctx_ids = encode_ids(tok, ctx)
    tgt_ids = encode_ids(tok, gt)
    boundary_bad = encode_ids(tok, ctx + gt) != ctx_ids + tgt_ids
    mapping_bad = len(line_token_positions(tok, ctx)) != len(ctx.splitlines())
    return len(ctx_ids), len(tgt_ids), boundary_bad, mapping_bad


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidates", type=Path, required=True)
    ap.add_argument("--candidate-manifest", type=Path, required=True)
    ap.add_argument("--dev-manifest", type=Path,
                    default=W4 / "manifests" / "lcc" / "LCC_Sample_Manifest.json")
    ap.add_argument("--dev-sample", type=Path,
                    default=W4 / "results" / "lcc_sample_30" / "sample.jsonl")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--manifest-dir", type=Path, default=None)
    ap.add_argument("--n-annotate", type=int, default=70)
    ap.add_argument("--n-test", type=int, default=200)
    ap.add_argument("--selection-seed", type=int, default=20261217)
    ap.add_argument("--min-context-lines", type=int, default=20)
    ap.add_argument("--min-context-tokens", type=int, default=256)
    ap.add_argument("--max-total-tokens", type=int, default=12288)
    ap.add_argument("--max-target-chars", type=int, default=500)
    ap.add_argument("--max-target-tokens", type=int, default=256)
    ap.add_argument("--allow-multiline-target", action="store_true")
    ap.add_argument("--dedup-shingle-lines", type=int, default=20,
                    help="0 disables near-duplicate shingle checking; 20 = Week-4 style")
    a = ap.parse_args()

    if a.out.resolve() == a.dev_manifest.parent.resolve():
        raise SystemExit("refusing to write into the dev manifest directory")
    if a.candidate_manifest.resolve() == a.dev_manifest.resolve():
        raise SystemExit("candidate manifest must not equal the original dev manifest")
    if a.n_annotate < 0 or a.n_test < 0:
        raise SystemExit("negative selection counts")

    tok = core.load_tokenizer()
    candidate_manifest = load_manifest(a.candidate_manifest)
    dev_manifest = load_manifest(a.dev_manifest)
    rows = load_sample(a.candidates)
    if len(rows) != int(candidate_manifest.get("n", len(rows))):
        raise SystemExit("candidate sample/manifest row count mismatch")
    if [int(r["index"]) for r in rows] != [int(x) for x in candidate_manifest.get("indices", [])]:
        raise SystemExit("candidate sample/manifest index mismatch")
    cand_hashes = candidate_manifest.get("sha256", [])
    if cand_hashes and [sha256_text(r["context"]) for r in rows] != list(cand_hashes):
        raise SystemExit("candidate sample/manifest context hash mismatch")

    dev_indices = {int(x) for x in dev_manifest.get("indices", [])}
    dev_hashes = set(dev_manifest.get("sha256", []))
    dev_norm_hashes = set()
    dev_shingles = set()
    dev_rows = read_jsonl(a.dev_sample) if a.dev_sample and a.dev_sample.exists() else []
    for r in dev_rows:
        dev_norm_hashes.add(sha256_text(norm_context(r["context"])))
        if a.dedup_shingle_lines > 0:
            dev_shingles |= R4.shingles(r["context"].splitlines(), a.dedup_shingle_lines)
    if dev_rows and len(dev_rows) != len(dev_indices):
        # Still usable for hashes, but record the discrepancy below.
        pass

    seen_indices = set()
    seen_context_hashes = set()
    seen_norm_hashes = set()
    seen_shingles = set(dev_shingles)
    rejected = []
    qualified = []
    reasons = Counter()
    all_stats = {"context_tokens": [], "target_tokens": [], "total_tokens": [],
                 "context_lines": [], "target_chars": []}
    for row in rows:
        idx = int(row["index"])
        ctx, gt = row.get("context", ""), row.get("gt", "")
        ctx_hash = sha256_text(ctx)
        norm_hash = sha256_text(norm_context(ctx))
        reason = None
        ctx_lines = len(ctx.splitlines())
        ctx_tokens = tgt_tokens = total_tokens = None
        if not ctx.strip() or not str(gt).strip():
            reason = "empty_context_or_target"
        elif idx in dev_indices or ctx_hash in dev_hashes or norm_hash in dev_norm_hashes:
            reason = "dev_overlap"
        elif idx in seen_indices:
            reason = "duplicate_index"
        elif ctx_hash in seen_context_hashes or norm_hash in seen_norm_hashes:
            reason = "duplicate_context"
        else:
            ctx_tokens, tgt_tokens, boundary_bad, mapping_bad = _eval_token_checks(tok, row)
            total_tokens = ctx_tokens + tgt_tokens
            all_stats["context_tokens"].append(ctx_tokens)
            all_stats["target_tokens"].append(tgt_tokens)
            all_stats["total_tokens"].append(total_tokens)
            all_stats["context_lines"].append(ctx_lines)
            all_stats["target_chars"].append(len(gt))
            if not a.allow_multiline_target and len(str(gt).strip().splitlines()) != 1:
                reason = "multiline_target"
            elif ctx_lines < a.min_context_lines:
                reason = "context_too_short_lines"
            elif ctx_tokens < a.min_context_tokens:
                reason = "context_too_short_tokens"
            elif total_tokens > a.max_total_tokens:
                reason = "context_too_long_tokens"
            elif len(gt) > a.max_target_chars:
                reason = "target_too_long_chars"
            elif tgt_tokens > a.max_target_tokens:
                reason = "target_too_long_tokens"
            elif boundary_bad:
                reason = "tokenization_boundary_mismatch"
            elif mapping_bad:
                reason = "line_token_mapping_mismatch"
            elif a.dedup_shingle_lines > 0:
                hs = R4.shingles(ctx.splitlines(), a.dedup_shingle_lines)
                if hs & seen_shingles:
                    reason = "near_duplicate_context"
        if reason is not None:
            reasons[reason] += 1
            rejected.append({"index": idx, "reason": reason})
            continue
        # Accept only now, so duplicate checks see valid rows in candidate order.
        seen_indices.add(idx)
        seen_context_hashes.add(ctx_hash)
        seen_norm_hashes.add(norm_hash)
        if a.dedup_shingle_lines > 0:
            seen_shingles |= R4.shingles(ctx.splitlines(), a.dedup_shingle_lines)
        qualified.append(row)

    need = a.n_annotate + a.n_test
    if len(qualified) < need:
        raise SystemExit(
            f"only {len(qualified)} candidates passed filters, need {need}; "
            f"reasons={dict(reasons)}; relax a length/duplicate filter or sample more candidates")

    rng = random.Random(a.selection_seed)
    shuffled = list(qualified)
    rng.shuffle(shuffled)
    annotate = sorted(shuffled[:a.n_annotate], key=lambda r: int(r["index"]))
    test = sorted(shuffled[a.n_annotate:need], key=lambda r: int(r["index"]))
    selected = sorted(annotate + test, key=lambda r: int(r["index"]))
    # Assert the three sets are disjoint; the input 30 are never written to.
    ids = lambda xs: {int(r["index"]) for r in xs}
    assert ids(annotate).isdisjoint(ids(test))
    assert ids(selected).isdisjoint(dev_indices)
    assert len(selected) == need

    out = a.out
    out.mkdir(parents=True, exist_ok=False)
    write_sample(out / "annotate_70" / "sample.jsonl", annotate)
    write_sample(out / "test_200" / "sample.jsonl", test)
    write_sample(out / "selected_270" / "sample.jsonl", selected)

    def subset_manifest(rows_sel, role):
        m = manifest_for(rows_sel, candidate_manifest, role, a.selection_seed,
                         a.candidate_manifest)
        return m

    ann_manifest = subset_manifest(annotate, "annotate_70")
    test_manifest = subset_manifest(test, "test_200")
    sel_manifest = subset_manifest(selected, "selected_270")
    sel_manifest["parts"] = {
        "annotate_70": {"indices": [int(r["index"]) for r in annotate]},
        "test_200": {"indices": [int(r["index"]) for r in test]},
    }
    write_json(out / "annotate_70" / "manifest.json", ann_manifest)
    write_json(out / "test_200" / "manifest.json", test_manifest)
    write_json(out / "selected_270" / "manifest.json", sel_manifest)

    with (out / "annotate_70" / "worksheet.csv").open(
            "w", newline="", encoding="utf-8") as fh:
        wr = csv.DictWriter(fh, fieldnames=D.ANNOTATION_FIELDS)
        wr.writeheader()
        for row in annotate:
            wr.writerow(D.worksheet_row(row))

    def quart_summary(values):
        values = sorted(values)
        if not values:
            return {}
        return {"n": len(values), "min": values[0], "median": statistics.median(values),
                "max": values[-1]}

    selected_token_stats = {}
    for key in ("context_tokens", "target_tokens", "total_tokens",
                "context_lines", "target_chars"):
        vals = []
        for row in selected:
            ct, tt, total = _lengths(tok, row)
            vals.append({"context_tokens": ct, "target_tokens": tt,
                         "total_tokens": total,
                         "context_lines": len(row["context"].splitlines()),
                         "target_chars": len(row["gt"])}[key])
        selected_token_stats[key] = quart_summary(vals)

    report = {
        "generated_by": "week5/w5_lcc_expand.py",
        "candidate_manifest": relpath(a.candidate_manifest),
        "candidate_manifest_sha256": sha256_text(
            a.candidate_manifest.read_text(encoding="utf-8")),
        "dev_manifest": relpath(a.dev_manifest),
        "dev_manifest_sha256": sha256_text(a.dev_manifest.read_text(encoding="utf-8")),
        "dev_rows_available": len(dev_rows),
        "n_candidates": len(rows),
        "n_qualified": len(qualified),
        "n_selected": need,
        "n_annotate": len(annotate),
        "n_test": len(test),
        "selection_seed": a.selection_seed,
        "filters": {
            "min_context_lines": a.min_context_lines,
            "min_context_tokens": a.min_context_tokens,
            "max_total_tokens": a.max_total_tokens,
            "max_target_chars": a.max_target_chars,
            "max_target_tokens": a.max_target_tokens,
            "allow_multiline_target": a.allow_multiline_target,
            "dedup_shingle_lines": a.dedup_shingle_lines,
        },
        "rejected_by_reason": dict(sorted(reasons.items())),
        "n_rejected": len(rejected),
        "rejected": rejected,
        "qualified_unselected_indices": sorted(
            int(r["index"]) for r in qualified
            if int(r["index"]) not in ids(selected)),
        "token_stats": {k: quart_summary(v) for k, v in all_stats.items()},
        "selected_token_stats": selected_token_stats,
        "annotate_70_indices": [int(r["index"]) for r in annotate],
        "test_200_indices": [int(r["index"]) for r in test],
    }
    write_json(out / "filter_report.json", report)

    if a.manifest_dir:
        a.manifest_dir.mkdir(parents=True, exist_ok=True)
        write_json(a.manifest_dir / "LCC_Expand_Annotate70_Manifest.json", ann_manifest)
        write_json(a.manifest_dir / "LCC_Expand_Test200_Manifest.json", test_manifest)
        write_json(a.manifest_dir / "LCC_Expand_Selected270_Manifest.json", sel_manifest)
        combined = {
            "dataset": candidate_manifest.get("dataset", "microsoft/LCC_python"),
            "config": candidate_manifest.get("config", "default"),
            "split": candidate_manifest.get("split", "validation"),
            "n": 300,
            "parts": {
                "dev_30": {
                    "manifest": relpath(a.dev_manifest),
                    "indices": [int(x) for x in dev_manifest.get("indices", [])],
                    "sha256": list(dev_manifest.get("sha256", [])),
                },
                "annotate_70": {
                    "manifest": relpath(out / "annotate_70" / "manifest.json"),
                    "indices": [int(r["index"]) for r in annotate],
                    "sha256": [sha256_text(r["context"]) for r in annotate],
                },
                "test_200": {
                    "manifest": relpath(out / "test_200" / "manifest.json"),
                    "indices": [int(r["index"]) for r in test],
                    "sha256": [sha256_text(r["context"]) for r in test],
                },
            },
            "note": ("dev_30 is the original Week-4 reviewed set, kept unchanged; "
                     "annotate_70 and test_200 are disjoint independent samples."),
        }
        write_json(a.manifest_dir / "LCC_Expand300_Manifest.json", combined)
        write_json(a.manifest_dir / "LCC_Expand_FilterReport.json", report)

    print(json.dumps({
        "input": len(rows), "qualified": len(qualified), "selected": need,
        "annotate": len(annotate), "test": len(test),
        "rejected": dict(reasons), "out": str(out),
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
