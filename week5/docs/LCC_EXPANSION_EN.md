# LCC Dataset Expansion: 30 Dev + 70 Annotate + 200 Test

This expansion uses the fixed-seed sampling logic from `week4/lcc_sample.py` to draw
**500 candidate samples** from the LCC-Python validation split, then applies
deduplication, length, and validity filtering to select **270 new samples**:

| Subset | Count | Purpose | Overlaps with original dev? |
|---|---:|---|---|
| `week4/results/lcc_sample_30` | 30 | Original dev set (kept unchanged) | — |
| `results/lcc_expand/selected_270/annotate_70` | 70 | Manual annotation (evidence lines / copyable / target type) | No |
| `results/lcc_expand/selected_270/test_200` | 200 | Independent held-out test set; no manual annotation required | No |

**Important:** Always specify a new `--manifest-out` when sampling so you do not
overwrite `week4/manifests/lcc/LCC_Sample_Manifest.json` (the manifest for the
original 30 rows).

## 1. Drawing 500 Candidate Samples

```bash
cd week5
python ../week4/lcc_sample.py \
  --split validation \
  --n 500 \
  --seed 20261217 \
  --out results/lcc_expand/candidates_500 \
  --manifest-out manifests/lcc/LCC_Expand500_Manifest.json
```

`lcc_sample.py` queries datasets-server one row at a time; if you encounter HTTP 429
rate limits, use the batch-prefetching wrapper script implementing the same sampling
logic (internally it still calls `lcc_sample.main` and produces the same output format):

```bash
python w5_lcc_sample_batch.py \
  --split validation \
  --n 500 \
  --seed 20261217 \
  --out results/lcc_expand/candidates_500 \
  --manifest-out manifests/lcc/LCC_Expand500_Manifest.json
```

## 2. Filtering and Selecting 270 Samples

```bash
python w5_lcc_expand.py \
  --candidates results/lcc_expand/candidates_500/sample.jsonl \
  --candidate-manifest manifests/lcc/LCC_Expand500_Manifest.json \
  --dev-manifest ../week4/manifests/lcc/LCC_Sample_Manifest.json \
  --dev-sample ../week4/results/lcc_sample_30/sample.jsonl \
  --out results/lcc_expand/selected_270 \
  --manifest-dir manifests/lcc \
  --n-annotate 70 --n-test 200 \
  --selection-seed 20261217 \
  --dedup-shingle-lines 20
```

Default filtering criteria (all configurable in the script):

- Exclude the original 30 dev rows (by index, context SHA-256, and normalized context hash);
- Exclude duplicate indices, duplicate contexts, and 20-line shingle near-duplicates;
- Invalid samples: blank context/target, or multi-line target (unless explicitly allowed);
- Length checks: context ≥ 20 lines and ≥ 256 Qwen tokens; context + target ≤ 12,288 tokens; target ≤ 500 chars and ≤ 256 tokens.
- Evaluator-compatibility precheck: `encode(ctx+gt) == encode(ctx)+encode(gt)`, and the `remote_map` line count matches the context line count (matching the admission criteria of `w5_lcc_eval_v2.py`).

Actual filtering outcome for these 500 candidates:

```text
input                 500
rejected dev_overlap    1
rejected too_long       9
rejected near_dup       5
qualified             485
selected              270  (70 annotate + 200 test)
```

## 3. Artifacts

The raw sample contexts of the 500 candidates and dev 30 are not committed; so the lab
can pull and run directly, the three files
`selected_270/{annotate_70,test_200,selected_270}/sample.jsonl` (~6.7 MB total) have
been force-added into `week5`. Remaining manifests, reports, and annotation sheets:

- `manifests/lcc/LCC_Expand500_Manifest.json`: manifest for the 500 candidates (new file; does not overwrite the original 30).
- `manifests/lcc/LCC_Expand_Annotate70_Manifest.json`
- `manifests/lcc/LCC_Expand_Test200_Manifest.json`
- `manifests/lcc/LCC_Expand_Selected270_Manifest.json`
- `manifests/lcc/LCC_Expand300_Manifest.json` (dev 30 + annotate 70 + test 200)
- `manifests/lcc/LCC_Expand_FilterReport.json`: rejection reasons, length statistics, and indices of unselected qualified samples.
- `annotations/lcc/LCC_Expand_Annotate70_Worksheet.csv`: manual annotation worksheet
- `annotations/lcc/LCC_Oracle70_Annotations_EN.csv`: final 70 manual annotations (English notes; official version)
- `annotations/lcc/LCC_Oracle70_Annotations_ZH.csv`: Chinese-note version of the same annotations
- `manifests/lcc/LCC_Expand_Audit.json`: deduplication and annotation-integrity audit report

Local sample files:

```text
results/lcc_expand/candidates_500/sample.jsonl
results/lcc_expand/selected_270/annotate_70/sample.jsonl
results/lcc_expand/selected_270/annotate_70/worksheet.csv
results/lcc_expand/selected_270/test_200/sample.jsonl
results/lcc_expand/selected_270/selected_270/sample.jsonl
```

The three final subsets (dev 30, annotate 70, test 200) are pairwise disjoint, totaling
300 rows. Manual annotation retains the Week 4 schema:
`verdict_target_ok` (yes/no), `verdict_target_type` (code/docstring),
`verdict_copyable` (yes/no), `evidence_lines` (1-based line numbers; separate multiple
lines with `;` and ranges with `a-b`), `evidence_note`, `reviewer`, and `date`.

## 4. Completion of the 70 Annotations and Deduplication Audit

Once the manual annotation worksheet was completed, the final annotations were copied
to `annotations/lcc/` and verified with:

```bash
python w5_lcc_audit.py --out manifests/lcc/LCC_Expand_Audit.json
```

Audit result (2026-12-18): `status=ok`, with no errors and no warnings.

- dev 30 / annotate 70 / test 200 are pairwise disjoint; `selected_270 = annotate_70 + test_200`;
- No duplicate index, duplicate context, duplicate target, or 20-line shingle overlap within or across subsets;
- All 70 annotated rows have `verdict_target_ok=yes` (code 68, docstring 2);
- copyable: yes 16 / no 54; `evidence_strength`: strong 16, partial 36, copy 16, docstring 2;
- All 68 non-docstring rows have non-empty evidence; both docstring rows have empty evidence;
- All evidence lines fall within the context line range; for every `copyable=yes` row, the annotated evidence includes the target line;
- Label fields, evidence lines, `reviewer`, and `date` match exactly between the EN and ZH annotation files.
- The audit also checks tokenization boundaries, `remote_map` line counts, and the 12,288-token cap across dev 30, annotate 70, and test 200, with all checks passing; CSV file hashes normalize CRLF/LF line endings.

For the next-stage Oracle70 and 3B/7B baseline experiment configuration, see
[LCC_ORACLE70_BASELINE_EN.md](LCC_ORACLE70_BASELINE_EN.md).
