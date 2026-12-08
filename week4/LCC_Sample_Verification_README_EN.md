# LCC manual verification — English version

English translation of the 30-sample human verification table. The Chinese
`LCC_Sample_Verification_ZH.csv` is the working source; this file mirrors its
columns and verdicts, with `evidence_note` translated.

- Table: `LCC_Sample_Verification_EN.csv`
- Audit: `LCC_Verification_Audit_EN.md`
- Sample / readable contexts: `LCC_Sample_Review.md` and `results/lcc_readable/`

## Columns

| column | meaning |
|---|---|
| `index` | LCC validation row index (do not edit) |
| `target` | the next line (do not edit) |
| `context_lines` / `target_chars` | context size (do not edit) |
| `precheck_copyable` | script pre-check: target is an entire line already present in the context |
| `precheck_docstring` | script/excerpt pre-check: docstring continuation (3713, 5088) |
| `precheck_analyzer` | Week-2 analyzer error |
| `verdict_target_ok` | `yes` / `no` / `unsure`: is the target a valid next line |
| `verdict_target_type` | `code` / `docstring` / `comment` / `other` |
| `verdict_copyable` | `yes` only when `target.strip()` equals a whole context line's `strip()`; a variable name or substring match alone is `no` |
| `evidence_lines` | 1-based context line numbers used to predict the target; ranges joined with `;`; target line is not included |
| `evidence_note` | short justification |
| `reviewer` / `date` | reviewer and ISO date |

## Current verdicts

30/30 rows filled; 2 docstring targets (3713, 5088) with empty evidence; 3
whole-line copyable targets (2340, 3277, 5224); dates `2026-12-08`.

Corrections applied after the audit: 9707 `docstring -> code` and evidence
`1173-1184;1194-1196`; 1373 `copyable: unsure -> no`.
