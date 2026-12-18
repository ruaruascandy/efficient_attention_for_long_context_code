"""Audit the expanded LCC split for deduplication and annotation integrity.

Checks:
  * dev30 / annotate70 / test200 are disjoint and selected270 = annotate70 + test200;
  * no duplicate indices, exact/normalised contexts, 20-line shingles or target lines;
  * each manifest matches the local sample file (indices + context SHA-256);
  * Oracle70 annotations cover all 70 rows, use valid labels and in-range evidence;
  * EN and ZH annotations agree on every label/evidence field.
  * evaluator admission checks pass: encode(ctx+gt)==encode(ctx)+encode(gt),
    remote_map line count, and the 12,288-token limit (CPU only).

The raw LCC contexts are local and ignored by git; this report contains only
indices, counts, LF-normalised hashes and issue descriptions.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
from collections import Counter, defaultdict
from pathlib import Path

from w5_common import W4, W5, core, read_jsonl, relpath, sha256_text, write_json
import lcc_coverage as C
import lcc_rank_data as R4


def read_csv(path: Path) -> list[dict]:
    raw = Path(path).read_bytes()
    text = None
    for enc in ("utf-8-sig", "gb18030"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        raise ValueError(f"cannot decode CSV: {path}")
    return list(csv.DictReader(io.StringIO(text, newline="")))


def _sha_file(path: Path) -> str | None:
    if not path.exists():
        return None
    import hashlib
    h = hashlib.sha256()
    # Canonicalise CRLF/CR to LF so Windows and Linux checkouts hash the same.
    raw = path.read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    h.update(raw)
    return h.hexdigest()


def _tokenization_check(rows: list[dict], tok, window: int = 64,
                        max_tokens: int = 12288) -> dict:
    """Match the evaluator's row-admission checks before any GPU work."""
    import w5_lcc_eval_v2 as L2

    errors = []
    totals = []
    for row in rows:
        idx = int(row["index"])
        ctx, gt = row["context"], row["gt"]
        lines = ctx.splitlines()
        try:
            ctx_ids, tgt_ids, boundary = L2.split_target(tok, ctx, gt)
            if not ctx_ids or not tgt_ids:
                errors.append(f"index {idx}: empty context or target")
                continue
            total = len(ctx_ids) + len(tgt_ids)
            totals.append(total)
            if boundary:
                errors.append(f"index {idx}: tokenization boundary mismatch "
                              "(encode(ctx+gt) != encode(ctx)+encode(gt))")
            if max_tokens and total > max_tokens:
                errors.append(f"index {idx}: {total} tokens > max_tokens={max_tokens}")
            remote = L2.remote_map(tok, ctx, len(ctx_ids), window)
            if len(remote) != len(lines):
                errors.append(f"index {idx}: remote_map lines {len(remote)} "
                              f"!= context lines {len(lines)}")
        except Exception as exc:  # noqa: BLE001
            errors.append(f"index {idx}: {type(exc).__name__}: {exc}")
    return {
        "n": len(rows), "window": window, "max_tokens": max_tokens,
        "errors": errors,
        "total_tokens": {"min": min(totals) if totals else None,
                         "max": max(totals) if totals else None},
    }


def norm_context(text: str) -> str:
    return "\n".join(line.rstrip() for line in text.splitlines())


def _dedup_checks(rows: list[dict], shingle_lines: int) -> dict:
    by_index = defaultdict(list)
    by_ctx = defaultdict(list)
    by_norm = defaultdict(list)
    by_tgt = defaultdict(list)
    first_shingle = {}
    near_pairs = set()
    for pos, row in enumerate(rows):
        idx = int(row["index"])
        by_index[idx].append(pos)
        ctx = row["context"]
        by_ctx[sha256_text(ctx)].append(idx)
        by_norm[sha256_text(norm_context(ctx))].append(idx)
        by_tgt[sha256_text(str(row["gt"]).strip())].append(idx)
        shingles = R4.shingles(ctx.splitlines(), shingle_lines)
        for h in shingles:
            if h in first_shingle:
                near_pairs.add((first_shingle[h], idx))
            else:
                first_shingle[h] = idx
    dup_index = {str(k): v for k, v in by_index.items() if len(v) > 1}
    dup_ctx = [v for v in by_ctx.values() if len(v) > 1]
    dup_norm = [v for v in by_norm.values() if len(v) > 1]
    dup_tgt = [v for v in by_tgt.values() if len(v) > 1]
    return {
        "n": len(rows),
        "unique_indices": len(by_index),
        "duplicate_indices": dup_index,
        "duplicate_exact_contexts": dup_ctx,
        "duplicate_normalised_contexts": dup_norm,
        "duplicate_targets": dup_tgt,
        "near_duplicate_20line_pairs": sorted((int(a), int(b)) for a, b in near_pairs),
        "_ctx_hashes": set(by_ctx),
        "_norm_hashes": set(by_norm),
        "_target_hashes": set(by_tgt),
        "_shingles": set(first_shingle),
    }


def _without_internal(d: dict) -> dict:
    return {k: v for k, v in d.items() if not k.startswith("_")}


def _cross_overlap(a: dict, b: dict) -> dict:
    return {
        "index_overlap": sum(1 for i in a["_indices"] & b["_indices"]),
        "exact_context_overlap": len(a["_ctx_hashes"] & b["_ctx_hashes"]),
        "normalised_context_overlap": len(a["_norm_hashes"] & b["_norm_hashes"]),
        "target_overlap": len(a["_target_hashes"] & b["_target_hashes"]),
        "shingle_overlap": len(a["_shingles"] & b["_shingles"]),
    }


def _with_index_sets(rows: list[dict], checks: dict) -> dict:
    checks["_indices"] = {int(r["index"]) for r in rows}
    return checks


def _manifest_check(rows: list[dict], path: Path) -> dict:
    if not path.exists():
        return {"path": relpath(path), "error": "missing manifest"}
    m = json.loads(path.read_text(encoding="utf-8"))
    indices = [int(r["index"]) for r in rows]
    hashes = [sha256_text(r["context"]) for r in rows]
    issues = []
    if list(m.get("indices", [])) != indices:
        issues.append("manifest indices do not exactly match sample order")
    if list(m.get("sha256", [])) != hashes:
        issues.append("manifest context hashes do not match sample")
    if int(m.get("n", -1)) != len(rows):
        issues.append(f"manifest n={m.get('n')} vs rows={len(rows)}")
    return {"path": relpath(path), "manifest_n": m.get("n"),
            "issues": issues}


def _annotation_check(rows: list[dict], path: Path) -> dict:
    ann_rows = read_csv(path)
    ann = {}
    errors = []
    warnings = []
    for a in ann_rows:
        idx = int(a["index"])
        if idx in ann:
            errors.append(f"duplicate annotation index {idx}")
        ann[idx] = a
    row_by_idx = {int(r["index"]): r for r in rows}
    missing = sorted(set(row_by_idx) - set(ann))
    extra = sorted(set(ann) - set(row_by_idx))
    if missing:
        errors.append(f"missing annotations for indices {missing}")
    if extra:
        errors.append(f"annotations for unknown indices {extra}")
    labels = {k: Counter() for k in
              ("verdict_target_ok", "verdict_target_type", "verdict_copyable",
               "evidence_strength")}
    empty_evidence = []
    for idx, a in ann.items():
        row = row_by_idx.get(idx)
        if row is None:
            continue
        for key in labels:
            val = str(a.get(key, "")).strip()
            if val:
                labels[key][val] += 1
        if a.get("target", "").rstrip("\n") != row["gt"].rstrip("\n"):
            errors.append(f"index {idx}: annotation target differs from sample gt")
        if str(a.get("context_lines", "")).strip() not in ("", str(len(row["context"].splitlines()))):
            warnings.append(f"index {idx}: context_lines metadata differs")
        try:
            ev = list(C.parse_evidence(str(a.get("evidence_lines", ""))))
        except Exception as exc:  # noqa: BLE001
            errors.append(f"index {idx}: cannot parse evidence_lines: {exc}")
            continue
        nlines = len(row["context"].splitlines())
        bad = [x for x in ev if x < 1 or x > nlines]
        if bad:
            errors.append(f"index {idx}: evidence out of range {bad} (context has {nlines} lines)")
        ok = str(a.get("verdict_target_ok", "")).strip().lower()
        kind = str(a.get("verdict_target_type", "")).strip().lower()
        copy = str(a.get("verdict_copyable", "")).strip().lower()
        if ok not in ("yes", "no"):
            errors.append(f"index {idx}: invalid verdict_target_ok={ok!r}")
        if kind not in ("code", "docstring"):
            errors.append(f"index {idx}: invalid verdict_target_type={kind!r}")
        if copy not in ("yes", "no"):
            errors.append(f"index {idx}: invalid verdict_copyable={copy!r}")
        if not ev:
            empty_evidence.append(idx)
            if kind == "code":
                warnings.append(f"index {idx}: code row has empty evidence_lines")
        if copy == "yes" and ev:
            target = row["gt"].strip()
            context_lines = row["context"].splitlines()
            target_lines = {i + 1 for i, line in enumerate(context_lines)
                            if line.strip() == target}
            if not (set(ev) & target_lines):
                warnings.append(f"index {idx}: copyable=yes but evidence does not include target line")
    return {
        "path": relpath(path),
        "n_annotations": len(ann_rows),
        "missing_indices": missing,
        "extra_indices": extra,
        "labels": {k: dict(v) for k, v in labels.items()},
        "empty_evidence_indices": empty_evidence,
        "errors": errors,
        "warnings": warnings,
    }


def _translation_check(en_path: Path, zh_path: Path) -> dict:
    en = {int(r["index"]): r for r in read_csv(en_path)}
    zh = {int(r["index"]): r for r in read_csv(zh_path)}
    keys = ("verdict_target_ok", "verdict_target_type", "verdict_copyable",
            "evidence_lines", "evidence_strength", "reviewer", "date")
    diffs = []
    for idx in sorted(set(en) | set(zh)):
        if idx not in en or idx not in zh:
            diffs.append({"index": idx, "difference": "missing in one language"})
            continue
        changed = {k: {"en": en[idx].get(k, ""), "zh": zh[idx].get(k, "")}
                   for k in keys if en[idx].get(k, "").strip() != zh[idx].get(k, "").strip()}
        if changed:
            diffs.append({"index": idx, "fields": changed})
    return {"en": relpath(en_path), "zh": relpath(zh_path),
            "rows_en": len(en), "rows_zh": len(zh),
            "label_differences": diffs}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path,
                    default=W5 / "results" / "lcc_expand" / "selected_270")
    ap.add_argument("--dev-sample", type=Path,
                    default=W4 / "results" / "lcc_sample_30" / "sample.jsonl")
    ap.add_argument("--dev-manifest", type=Path,
                    default=W4 / "manifests" / "lcc" / "LCC_Sample_Manifest.json")
    ap.add_argument("--dev-annotations", type=Path,
                    default=W4 / "annotations" / "lcc" / "LCC_Sample_Verification_ZH.csv")
    ap.add_argument("--annotations-en", type=Path,
                    default=W5 / "annotations" / "lcc" / "LCC_Oracle70_Annotations_EN.csv")
    ap.add_argument("--annotations-zh", type=Path,
                    default=W5 / "annotations" / "lcc" / "LCC_Oracle70_Annotations_ZH.csv")
    ap.add_argument("--annotate-manifest", type=Path,
                    default=W5 / "manifests" / "lcc" / "LCC_Expand_Annotate70_Manifest.json")
    ap.add_argument("--test-manifest", type=Path,
                    default=W5 / "manifests" / "lcc" / "LCC_Expand_Test200_Manifest.json")
    ap.add_argument("--selected-manifest", type=Path,
                    default=W5 / "manifests" / "lcc" / "LCC_Expand_Selected270_Manifest.json")
    ap.add_argument("--out", type=Path,
                    default=W5 / "manifests" / "lcc" / "LCC_Expand_Audit.json")
    ap.add_argument("--shingle-lines", type=int, default=20)
    ap.add_argument("--skip-tokenization", action="store_true")
    a = ap.parse_args()

    required = [
        a.dev_sample, a.dev_annotations, a.dev_manifest,
        a.root / "annotate_70" / "sample.jsonl",
        a.root / "test_200" / "sample.jsonl",
        a.root / "selected_270" / "sample.jsonl",
        a.annotations_en, a.annotations_zh,
        a.annotate_manifest, a.test_manifest, a.selected_manifest,
    ]
    missing = [str(p) for p in required if not p.exists()]
    if missing:
        raise SystemExit("audit input file(s) missing:\n  " + "\n  ".join(missing))

    datasets = {
        "dev_30": read_jsonl(a.dev_sample),
        "annotate_70": read_jsonl(a.root / "annotate_70" / "sample.jsonl"),
        "test_200": read_jsonl(a.root / "test_200" / "sample.jsonl"),
        "selected_270": read_jsonl(a.root / "selected_270" / "sample.jsonl"),
    }
    checks = {}
    for name, rows in datasets.items():
        checks[name] = _with_index_sets(
            rows, _dedup_checks(rows, a.shingle_lines))
    row_maps = {name: {int(r["index"]) for r in rows}
                for name, rows in datasets.items()}
    errors = []
    warnings = []
    for name, c in checks.items():
        for label in ("duplicate_indices", "duplicate_exact_contexts",
                      "duplicate_normalised_contexts",
                      "near_duplicate_20line_pairs"):
            if c[label]:
                errors.append(f"{name}: {label} = {c[label]}")
        if c["duplicate_targets"]:
            warnings.append(f"{name}: duplicate target hashes in groups {c['duplicate_targets']}")
    # Required disjointness.
    for left, right in (("dev_30", "annotate_70"), ("dev_30", "test_200"),
                        ("dev_30", "selected_270"),
                        ("annotate_70", "test_200")):
        overlap = _cross_overlap(checks[left], checks[right])
        for key, val in overlap.items():
            if val:
                errors.append(f"{left} vs {right}: {key} = {val}")
    expected_union = row_maps["annotate_70"] | row_maps["test_200"]
    if row_maps["selected_270"] != expected_union:
        errors.append("selected_270 is not exactly annotate_70 union test_200")
    if row_maps["annotate_70"] & row_maps["test_200"]:
        errors.append("annotate_70 and test_200 share indices")

    manifests = {
        "dev_30": _manifest_check(datasets["dev_30"], a.dev_manifest),
        "annotate_70": _manifest_check(datasets["annotate_70"], a.annotate_manifest),
        "test_200": _manifest_check(datasets["test_200"], a.test_manifest),
        "selected_270": _manifest_check(datasets["selected_270"], a.selected_manifest),
    }
    for name, m in manifests.items():
        if m.get("error"):
            errors.append(f"{name}: {m['error']}")
        for issue in m.get("issues", []):
            errors.append(f"{name} manifest: {issue}")

    anns = {
        "dev_30": _annotation_check(datasets["dev_30"], a.dev_annotations),
        "annotate_70": _annotation_check(datasets["annotate_70"], a.annotations_en),
    }
    for name, ann in anns.items():
        errors.extend(f"{name} annotations: {x}" for x in ann["errors"])
        warnings.extend(f"{name} annotations: {x}" for x in ann["warnings"])
    translation = _translation_check(a.annotations_en, a.annotations_zh)
    for diff in translation["label_differences"]:
        errors.append(f"EN/ZH annotation labels differ: {diff}")

    tokenization = {}
    if not a.skip_tokenization:
        tok = core.load_tokenizer()
        for name in ("dev_30", "annotate_70", "test_200"):
            check = _tokenization_check(datasets[name], tok)
            tokenization[name] = check
            errors.extend(f"{name} evaluator preflight: {x}" for x in check["errors"])

    report = {
        "status": "ok" if not errors else "failed",
        "root": relpath(a.root),
        "shingle_lines": a.shingle_lines,
        "file_sha256": {
            "dev_sample": _sha_file(a.dev_sample),
            "annotate_sample": _sha_file(a.root / "annotate_70" / "sample.jsonl"),
            "test_sample": _sha_file(a.root / "test_200" / "sample.jsonl"),
            "selected_sample": _sha_file(a.root / "selected_270" / "sample.jsonl"),
            "annotations_en": _sha_file(a.annotations_en),
            "annotations_zh": _sha_file(a.annotations_zh),
        },
        "splits": {name: _without_internal(c) for name, c in checks.items()},
        "cross_overlaps": {
            "dev_30__annotate_70": _cross_overlap(checks["dev_30"], checks["annotate_70"]),
            "dev_30__test_200": _cross_overlap(checks["dev_30"], checks["test_200"]),
            "annotate_70__test_200": _cross_overlap(checks["annotate_70"], checks["test_200"]),
            "selected_270__annotate_70_plus_test_200": {
                "index_union_equals_selected": row_maps["selected_270"] == expected_union,
            },
        },
        "manifests": manifests,
        "annotations": anns,
        "annotations_translation": translation,
        "evaluator_compatibility": tokenization,
        "errors": errors,
        "warnings": warnings,
    }
    write_json(a.out, report)
    print(json.dumps({
        "status": report["status"],
        "rows": {k: len(v) for k, v in datasets.items()},
        "errors": errors,
        "warnings": warnings,
        "out": str(a.out),
    }, ensure_ascii=False, indent=2))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
