# Expanded LCC Set: Oracle70 and 3B/7B Baseline Experiment Configuration

This document records the evaluation entrypoints, deduplication audit, and frozen
experiment configuration following the 30 dev + 70 annotate + 200 test expansion.
The original 30-row dev set remains unchanged (`week4/results/lcc_sample_30`), and its
earlier results continue to serve as a development diagnostic reference.

## 1. Data and Deduplication Audit (2026-12-18)

The final 70 manual annotations have been placed at:

```text
week5/annotations/lcc/LCC_Oracle70_Annotations_EN.csv   # Official annotations, English notes
week5/annotations/lcc/LCC_Oracle70_Annotations_ZH.csv   # Chinese-note version
```

Deduplication and annotation-integrity check:

```bash
cd week5
python w5_lcc_audit.py --out manifests/lcc/LCC_Expand_Audit.json
```

The audit script checks indices, contexts, targets, 20-line shingles, manifest hashes,
annotation IDs and evidence line bounds, `copyable` consistency, and EN/ZH label
consistency. Current results:

- dev 30 / annotate 70 / test 200 are pairwise disjoint, and `selected_270 = annotate_70 + test_200`;
- No duplicate index, duplicate context, duplicate target, or 20-line shingle overlap within or across subsets;
- All 70 annotations have `verdict_target_ok=yes`: 68 `code`, 2 `docstring`;
- `copyable`: 16 `yes` / 54 `no`; `evidence_strength`: 16 `strong`, 36 `partial`, 16 `copy`, 2 `docstring`;
- Every one of the 68 non-docstring rows has at least one annotated evidence line; both docstring rows have empty evidence;
- All evidence lines fall within the context line range; all label fields match identically between the EN and ZH files.
- The audit also runs the same tokenizer precheck as the evaluator: `encode(ctx+gt) == encode(ctx)+encode(gt)`,
  `remote_map` line count matching the context line count, and total tokens ≤ 12,288; dev 30, annotate 70,
  and test 200 all pass (no boundary mismatch or mapping mismatch).
- File hashing normalizes CRLF/CR to LF, so `file_sha256` matches across Windows and Linux checkouts.

Audit report: [`manifests/lcc/LCC_Expand_Audit.json`](../manifests/lcc/LCC_Expand_Audit.json).

## 2. Evaluator Changes

`w5_lcc_eval_v2.py` now supports:

- Optional annotations: `--no-annotations` for the unannotated Test 200 split; `--require-annotations` for Oracle70;
- Annotated rows retain the full 31 conditions; unannotated rows automatically omit `oracle_lines`, keeping the 29 annotation-free conditions;
- Pre-evaluation checks for duplicate index/context, failing fast on duplicates rather than wasting GPU time;
- `--condition-include` / `--condition-exclude` regex filtering on `condition_label`;
- `--preflight-only` / `--preflight-out`: CPU-only preflight without loading the model, using the exact same row-admission and condition-construction logic as full evaluation; exits non-zero immediately if any row is skipped or any condition error occurs;
- `--random-seeds`: passes random-control seeds from configuration instead of relying on function defaults;
- Per-item outputs additionally record `annotated`, `target_type`, `evidence_strength`, and `evidence_lines`;
- Metrics record `n_annotated`, `n_unannotated`, condition filters, and protocol variant.

`w5_reaggregate.py` adds `--no-annotations` / `--allow-missing-annotations`:
for Test 200 it outputs only the `all` subset; for Oracle70 it continues to output
`all`, `remote`, `noncopy_code`, `copy`, and `docstring` based on annotations, and
appends `strength_strong` / `strength_partial` / `strength_copy` / `strength_docstring`
subsets grouped by `evidence_strength`.

## 3. Frozen Experiment Configuration

Configuration file: [`configs/lcc_expand_v1.json`](../configs/lcc_expand_v1.json) (`config_id=lcc_expand_v1`).

Shared settings (identical for 3B and 7B):

| Item | Value |
|---|---|
| tokenizer | bundled Qwen tokenizer |
| dtype / attention | bfloat16 / sdpa |
| local window | 64 tokens (fixed prefix; remote positions `[4, cut)`) |
| methods | lexical_v2, distance, learned |
| budgets | 64, 128 |
| variants | fwd_first4, fwd |
| score | teacher-forced NLL |
| max tokens | 12,288 |
| ranker | `results/lcc_ranker_w5.json` |
| random seeds | 11, 29, 47 |
| audit inputs | `audit_required_files` lists the 4 local `sample.jsonl` files (dev 30 plus the 3 new splits), annotations, and manifests |

Two fixed stages:

| Stage | Data | Annotations | Conditions | Records per model |
|---|---|---|---:|---:|
| `oracle70` | annotate 70 | EN annotations | 31 (incl. 2 `oracle_lines`) | 70 × 31 = 2,170 |
| `baseline_test200` | test 200 | None | 29 (no oracle) | 200 × 29 = 5,800 |

`oracle70` includes all 31 conditions, providing baselines, selectors,
pinned/recent/random controls, and oracle references on the 70 annotated rows;
`baseline_test200` is the independent unannotated test set. The earlier v2 results on
dev 30 (`results/revision_20261216_215803/lcc_3b`, `lcc_7b`) remain the development-set
reference and are not re-run.

## 4. Lab Run Commands

By default, the audit reads four `sample.jsonl` files: dev 30, plus `annotate_70`,
`test_200`, and `selected_270`. The latter three have been pushed with `week5` and are
available in the lab via `git pull`; dev 30 is the earlier local Week 4 sample (still
not committed to the repository). The audit also reads the `week4` annotations/manifest,
both Oracle70 annotation files, and the new manifests; all of these paths are listed in
`audit_required_files` in `configs/lcc_expand_v1.json`. If dev 30 is missing, restore
it and verify its hashes following [LCC_EXPANSION_EN.md](LCC_EXPANSION_EN.md); to skip
the audit for now, pass `--skip-audit` (the runner still performs stage preflight
checks). Do not point `RUN` at an old results directory.

```bash
source "$HOME/venv-week3/bin/activate"
cd "$HOME/proj/efficient_attention_for_long_context_code/week5"
git pull --ff-only origin week5
git rev-parse --short HEAD
python -m unittest -q test_week5

export M3="$HOME/models/qwen25coder3b"
export M7="/scratch/$USER/models/qwen25coder7b"
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
export RUN="results/expand_$(date +%Y%m%d_%H%M%S)"
mkdir -p "$RUN"

# Audit + dry-run (does not load any model)
python w5_lcc_audit.py --out "$RUN/audit_report.json"
python w5_expand_runner.py --run-dir "$RUN" --dry-run --skip-audit

# Optional: standalone CPU preflight (the runner automatically runs the same preflight)
python w5_lcc_eval_v2.py --model "$M3" \
  --sample results/lcc_expand/selected_270/annotate_70/sample.jsonl \
  --annotations annotations/lcc/LCC_Oracle70_Annotations_EN.csv \
  --require-annotations --out "$RUN/_preflight_unused" \
  --preflight-only --preflight-out "$RUN/preflight_oracle70_manual.json"
python w5_lcc_eval_v2.py --model "$M3" \
  --sample results/lcc_expand/selected_270/test_200/sample.jsonl \
  --no-annotations --out "$RUN/_preflight_unused" \
  --preflight-only --preflight-out "$RUN/preflight_test200_manual.json"

# Run Oracle70 first (3B + 7B); both stages can also be run together
python w5_expand_runner.py --run-dir "$RUN" --models 3b 7b --stage oracle70

# Frozen 3B / 7B baseline evaluation (Test 200)
python w5_expand_runner.py --run-dir "$RUN" --models 3b 7b --stage baseline_test200

# Or run everything sequentially in one pass (recommended under tmux/nohup)
python w5_expand_runner.py --run-dir "$RUN" --models 3b 7b --stage all \
  > "$RUN/runner_stdout.log" 2>&1
tail -f "$RUN/runner_stdout.log"
```

The runner will:

- Write the audit output to `$RUN/audit_report.json` (without modifying the git-tracked
  `manifests/lcc/LCC_Expand_Audit.json`), requiring `status=ok` and `file_sha256`
  matching the committed reference audit; CSV/JSON line-ending differences on Linux will
  not cause false mismatches;
- Run `w5_lcc_eval_v2.py --preflight-only` for each stage before touching the GPU:
  if any `tokenization_boundary_mismatch`, `remote_map` line-count mismatch, annotation
  error, or skipped row occurs, it exits immediately instead of failing at finalization
  after the GPU run finishes;
- Lock the configuration file and write `$RUN/run_manifest.json` (containing config hash,
  git commit, model paths, package versions, commands, audit, and preflight metadata);
  across multiple staged invocations, prior sessions are preserved under `history` in
  `run_manifest.json` without overwriting one another;
- Verify the instance count, condition count, and per-item record count for every run
  (Oracle70: 2,170; Test 200: 5,800);
- Automatically run `w5_reaggregate.py` to generate `reports/summary_by_subset.csv` and
  `reports/paired_nll.csv`;
- Skip already completed outputs; reuse completed evaluations that have not yet been
  re-aggregated and generate the missing reports; partial outputs require a fresh `RUN`
  directory or an explicit `--force`;
- If `per_item.csv` finished writing completely but `metrics.json` / `summary.csv`
  failed during finalization, re-running the runner automatically invokes
  `w5_lcc_eval_v2.py --finalize-only` to rebuild metadata and summaries **without
  re-running the model** (the record count in `per_item.csv` must equal the expected
  total).

Output structure:

```text
$RUN/
  oracle70_3b/       {per_item.csv,summary.csv,metrics.json,run.log,reports/}
  oracle70_7b/
  baseline_test200_3b/
  baseline_test200_7b/
  audit_report.json
  audit.log
  preflight_oracle70.json
  preflight_baseline_test200.json
  run_manifest.json
```

If the lab model paths differ from the default `M3` / `M7`, override them with
`--model-path 3b=/path/to/model --model-path 7b=/path/to/model`; `--model-path` is a
generic interface, so adding new model keys in the future does not require changing
runner flag abbreviations.

## 5. Where to Run

Both the 3B and 7B Oracle70 and baseline experiments should be run on the lab machine;
no model inference is performed locally. The three `sample.jsonl` files (`annotate_70`,
`test_200`, `selected_270`) have been pushed with `week5`; if dev 30's
`week4/results/lcc_sample_30/sample.jsonl` is missing in the lab, restore it first and
verify its manifest hash per [LCC_EXPANSION_EN.md](LCC_EXPANSION_EN.md). If you only
want to skip the audit, pass `--skip-audit` to the runner (the pre-GPU stage preflight
will still execute).
