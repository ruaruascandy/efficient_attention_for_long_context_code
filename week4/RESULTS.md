# Week 4 results index (step 1)

Frozen Qwen2.5-Coder-3B-Instruct (bf16, sdpa, 36 layers, RTX 4000 Ada).
360 test instances = 180 twin pairs, three distances (450 / 1649 / 4047 tokens).
Code: `week4` at `f3214c4`. The result files were first committed at `54014b7`;
metadata paths and the per-item/program-level reporting were fixed in later commits
(results are in `.gitignore`, so they are added with `git add -f`).

## Conditions

| Directory / file | Data | What it is |
|---|---|---|
| `results/main_uniform_frozen_3b/` | `data/` (uniform `n<salt><idx>`) | main baseline, full run, 360 instances x 5 modes |
| `results/nd_contrast_frozen_3b/` | `data_fillers_d/` (fillers marked `d...`, same numbering) | n/d contrast, full run |
| `results/compare_nd/` | both of the above | paired comparison; `compare_summary.csv` (per-item exact McNemar) and `program_level.csv` |
| `results/gate_main_uniform.json` | `data/`, 450 tokens, 16 items | readout gate of the main condition |
| `results/audit_main_uniform.json` | `data/` | audit (all PASS) |
| `results/audit_nd_contrast.json` | `data_fillers_d/` | audit (all PASS) |
| `results/bind_xy.json` | `data/`, train split | x/y contrast: only the two candidate chains renamed |
| `results/week4_step1_tables.txt` | — | historical terminal snapshot of the first run; its compare `mcnemar_p` was printed with 4 decimals — cite `compare_summary.csv` for exact p |

## Headline: uniform vs filler-marked naming

Single accuracy / twin-pair accuracy, 360 test instances (180 pairs):

| mode | main uniform | n/d contrast | McNemar (base-only : contrast-only, per-item exact) |
|---|---|---|---|
| full | 0.211 / 0.144 | **0.925 / 0.894** | 0 : 257, p = 8.64e-78 |
| window=64 | 0.089 / 0.000 | 0.083 / 0.000 | 9 : 7, p = 8.04e-01 |
| local_global=64:first:4 | 0.081 / 0.000 | 0.072 / 0.000 | 4 : 1, p = 3.75e-01 |
| block=4 | 0.072 / 0.000 | 0.072 / 0.000 | 0 : 0, p = 1.00e+00 |
| gold_union=64 | 0.069 / 0.039 | 0.314 / 0.206 | 5 : 93, p = 4.52e-22 |

The mask geometry is identical in the two runs (mean connections: full 3,675,971;
gold_union 164,625; window 143,164; local_global 151,976; block 51,205), so the
change is purely the naming of filler lines. After renaming, full and
gold_union accuracy improves; window, local_global and block all have 0%
twin-pair accuracy under both naming conditions. At the instance level the
changed modes still move slightly (window 32 -> 30 and local_global 29 -> 26
correct out of 360): with a window of 64 at 450 and 1646 tokens the definition
is still reachable through stacked layers even though the readout has no direct
connection to it.

The McNemar p-values above are **per-item** exact tests: the four instances of a
base program (2 twins x 2 query variants) are correlated, so they are not 360
independent tests. The program-level view is the relevant descriptive summary:

| mode | base programs | improved | unchanged | worse |
|---|---|---|---|---|
| full | 90 | 84 | 6 | 0 |
| gold_union=64 | 90 | 49 | 39 | 2 |
| window=64 | 90 | 5 | 77 | 8 |
| local_global=64:first:4 | 90 | 1 | 85 | 4 |
| block=4 | 90 | 0 | 90 | 0 |

For full attention, 84 of 90 test programs improve and none get worse, so the
effect is not concentrated in a few programs.

## Per distance (pair accuracy)

| distance | main full | n/d full | main gold_union | n/d gold_union |
|---|---|---|---|---|
| 450 | 0.200 | 0.917 | 0.017 | 0.233 |
| 1646 | 0.067 | 0.833 | 0.067 | 0.183 |
| 4051 | 0.167 | 0.933 | 0.033 | 0.200 |

## Naming contrasts

Two manipulations are kept separate; each is compared with the same original
data, never with the other.

- **n/d** (`data_fillers_d/`): only the first character of filler identifiers is
  `d`; the numbering is untouched. Replacing that `d` with `n` reproduces the
  original program byte for byte (asserted in `test_week4.py`). Result: full
  attention 0.211 -> 0.925 single, 0.144 -> 0.894 pair; the other three modes keep
  0% twin-pair accuracy in both conditions.
- **x/y** (`results/bind_xy.json`; `w4_bind.py`): only the two candidate chains
  are renamed; the definition, fillers, remote digit and token positions stay the
  same (exactly three token ids differ). Runs on `paired_train`, 16 base programs
  per distance (192 instances / 96 twin pairs in total). Pair accuracy rises
  4/32 -> 10/32 at 450, 2/32 -> 13/32 at 1646 and 6/32 -> 9/32 at 4051; single
  accuracy 42/192 -> 84/192, with 21 twin pairs newly both-correct and 1 lost.

## Reproduce

```bash
python w4_run.py --model "$MODEL" --data-dir data --split paired_test \
  --modes full,window=64,local_global=64:first:4,block=4,gold_union=64 \
  --out results/main_uniform_frozen_3b
python w4_run.py --model "$MODEL" --data-dir data_fillers_d --split paired_test \
  --modes full,window=64,local_global=64:first:4,block=4,gold_union=64 \
  --out results/nd_contrast_frozen_3b
python w4_paired.py --per-item results/main_uniform_frozen_3b/per_item.csv
python w4_paired.py --per-item results/nd_contrast_frozen_3b/per_item.csv
python w4_compare.py --base results/main_uniform_frozen_3b/per_item.csv \
  --contrast results/nd_contrast_frozen_3b/per_item.csv --out results/compare_nd
python w4_bind.py --model "$MODEL" --distances 450 1646 4051 --out results/bind_xy.json
```

## Notes

- `results/` is ignored by git; add or update files with `git add -f`.
- `compare_summary.csv` writes `mcnemar_p` in scientific notation; the exact
  full/all value is 8.636e-78 (base-only 0, contrast-only 257). `program_level.csv`
  aggregates the four instances of each base program.
- The per-run `mcnemar.csv` files also print `p_exact` in scientific notation
  (e.g. main full vs gold_union = 9.089e-10). Earlier six-decimal entries such as
  `0.000000` were display rounding. The historical snapshot
  `week4_step1_tables.txt` keeps its original 4-decimal rendering and is marked
  as such; do not cite its p-values.
- `main_uniform_frozen_3b/pair_meta.json` records `results/main_uniform_frozen_3b/per_item.csv`
  (the directory was renamed after the run).
- The main baseline was produced on the byte-identical `data/` that was already
  committed at `ab3c78a`; the n/d contrast uses `data_fillers_d/` from `f3214c4`.
  `w4_run.py` did not change between the two commits.
- `gold_union=64` uses gold annotations: it is an oracle reference, not a
  deployable method, and must not be ranked with the controls.
- The low gold_union scores (0.31 / 0.21 in the n/d condition, including at 450
  tokens) are "visible but unused" under a post-hoc mask; this extends the Week-3
  finding to all three distances and is discussed in the Week-4 log.
