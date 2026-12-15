# Numbering and mask grid (Week 4, second phase)

This is the formal follow-up to the four-layout test. It asks whether the near/far
asymmetry is caused by identifier numbering, and whether definition backtracking
or first-four global tokens change the near/far pattern.

## Data

- Batch b1: the original 90 base programs (seed base 20261208).
- Batch b2: 90 new base programs (seed base 20262208; at least `BASE_COUNT` away from b1).
- Each base has 2 queries x 2 twins x 4 positions = 16 rows.
- One naming/numbering data set has 1,440 rows.
- Three numbering versions of the same programs:
  - `original`: the existing n<salt><index> numbering;
  - `defslot`: the definition identifier uses the slot number where it sits;
  - `permuted`: all numeric suffixes of a base are randomly permuted once;
    n/d prefixes are preserved.
- Two naming sets: uniform n and filler-marked d.
- The definition remains at the same slot, answer, prompt token length and actual gap.

`build_w4_grid.sh` audits the original and both numbered variants with
`w4_layout_audit.py`, then `w4_grid_data_audit.py` checks that b1 and b2 have
zero generator-seed overlap and that every numbered row preserves its source
slot, answer, token length and gap.

## Mask modes (7)

| label | first 4 global | definition backtrack | meaning |
|---|---:|---:|---|
| `full` | - | - | causal full attention |
| `window=64` | - | - | sliding window |
| `local_global=64:first:4` | yes | - | existing first4 baseline |
| `analyzer_fwd=64` | - | no | analyzer tokens visible to later positions only |
| `analyzer_back=64` | - | yes | alias of existing analyzer_union |
| `analyzer_fwd_first4=64` | yes | no | first4 + forward-only analyzer |
| `analyzer_back_first4=64` | yes | yes | first4 + analyzer backtracking |

`definition backtrack` means a definition token may read every earlier prompt token.
`first 4 global` means the first four prompt tokens are global in the Longformer sense.

## Near-window identity check

At the window position the measured gap is 59, inside the 64-token window. The
forward-only analyzer mask therefore adds no edge to ordinary window. The audit
checks this elementwise on three bases before any GPU run:

```bash
cd week4
OUT_ROOT=results/grid PYTHON=python bash build_w4_grid.sh
# build_w4_grid.sh runs:
python w4_mask_audit.py --data-dir results/grid/b1/n/original --bases 3 \
  --out results/grid/mask_audit_3bases.json
```

Expected: `passed: true`; every near row has `fwd_equals_window: true`; the audit
also checks analyzer==gold, back==analyzer_union, first4 equivalence, causality
and diagonal.

## Counts

Per batch: 2 naming x 3 numbering x 7 modes x 1,440 rows = 60,480 forwards.
Two batches: **120,960 forwards**.

`run_w4_grid.sh` runs all 12 data sets; with multiple cards split on
`BATCHES`, `NAMINGS`, `NUMBERINGS`.

## Commands

```bash
cd week4
export MODEL=/path/to/Qwen2.5-Coder-3B-Instruct
PYTHON=python bash build_w4_grid.sh
python w4_layout_audit.py --data-dir results/grid/b1/n/original \
  --split layout_test --out results/grid/b1/n/original/audit.json
python w4_mask_audit.py --data-dir results/grid/b1/n/original --bases 3 \
  --out results/grid/mask_audit_3bases.json
NO_REACH=1 bash run_w4_grid.sh
python w4_grid_tables.py --data-root results/grid_runs \
  --out docs/layout/Grid_Results.md
# optional partial table: --batches b1 --namings n --numberings original
# denominators/gaps are inferred; JSON includes per-cell metrics and base-bootstrap
# near-far, analyzer-window, numbering effects, mask decomposition, and merged b1+b2
```

For a smoke run use `BASE_COUNT=3` with new seed bases and inspect the audit; do
not use the smoke data for the formal table.

## Statistics

- Single-item denominator is rows (360 per distance; 1,440 overall).
- Twin-pair denominator is complete pairs only (180 per distance); incomplete
  pairs are rejected by `w4_grid_tables.py`, not counted as both-correct.
- `--no-reach` writes empty reach fields and `n_reach=0`; it never turns an
  unmeasured visibility into zero.
- LCC stages are separate: pool, ranking given pool, and final hit; see
  `w4_lcc_stages.py`.
