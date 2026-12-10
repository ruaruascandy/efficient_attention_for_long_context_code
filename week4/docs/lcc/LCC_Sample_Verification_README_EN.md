# LCC manual verification — English version

English translation of the 30-sample human verification table. The Chinese
`LCC_Sample_Verification_ZH.csv` is the working source; this file mirrors its
columns and verdicts, with `evidence_note` translated.

- Table: [`annotations/lcc/LCC_Sample_Verification_EN.csv`](../../annotations/lcc/LCC_Sample_Verification_EN.csv)
- Audit: [LCC_Verification_Audit_EN.md](LCC_Verification_Audit_EN.md)
- Sample / readable contexts: [history/LCC_Sample_Review_EN.md](history/LCC_Sample_Review_EN.md) and `results/lcc_readable/`

## Coverage analysis

Strict analyzer vs relaxed structural vs lexical coverage is produced by `lcc_coverage.py`;
the lab-run outputs are committed: [LCC_Coverage_Report.md](LCC_Coverage_Report.md);
stage metrics are in [LCC_Stage_Metrics.md](LCC_Stage_Metrics.md)
and `results/lcc_coverage.json` for per-sample candidates, selected lines and cost.

## Columns

| column | meaning |
|---|---|
| `index` | LCC validation row index (do not edit) |
| `target` | the next line (do not edit) |
| `context_lines` / `target_chars` | context size (do not edit) |
| `precheck_copyable` | script pre-check: target is an entire line already present in the context |
| `precheck_docstring` | pre-check: suspected docstring continuation (3713, 5088); manual review adds 9707, a testcode example inside a class docstring |
| `precheck_analyzer` | Week-2 analyzer error |
| `verdict_target_ok` | `yes` / `no` / `unsure`: is the target a valid next line |
| `verdict_target_type` | `code` / `docstring` / `comment` / `other` |
| `verdict_copyable` | `yes` only when `target.strip()` equals a whole context line's `strip()`; a variable name or substring match alone is `no` |
| `evidence_lines` | 1-based context line numbers used to predict the target; ranges joined with `;`; target line is not included |
| `evidence_note` | short justification |
| `reviewer` / `date` | reviewer and ISO date |

## Current verdicts

30/30 rows filled; 3 docstring targets (3713, 5088, 9707) with empty evidence;
3 whole-line copyable targets (2340, 3277, 5224); dates `2026-12-08`.

Corrections after the audit: 9707 is a Python example inside the IOStream class
docstring (`.. testcode::`), so it is `docstring` with empty evidence (the automatic
pre-check only flagged 3713 and 5088); 1373 `copyable: unsure -> no`; notes for 2066
and 2417 were corrected.
