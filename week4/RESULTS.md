# Week 4 results index (step 1)

Frozen Qwen2.5-Coder-3B-Instruct (bf16, sdpa, 36 layers, RTX 4000 Ada).
360 test instances = 180 twin pairs, three distances (450 / 1649 / 4047 tokens).
Code: `week4` at `f3214c4`. These result files were committed at `54014b7`
(results are in `.gitignore`, so they are added with `git add -f`).

## Conditions

| Directory / file | Data | What it is |
|---|---|---|
| `results/main_uniform_frozen_3b/` | `data/` (uniform `n<salt><idx>`) | main baseline, full run, 360 instances x 5 modes |
| `results/nd_contrast_frozen_3b/` | `data_fillers_d/` (fillers marked `d...`, same numbering) | n/d contrast, full run |
| `results/compare_nd/` | both of the above | paired comparison, exact McNemar |
| `results/gate_main_uniform.json` | `data/`, 450 tokens, 16 items | readout gate of the main condition |
| `results/audit_main_uniform.json` | `data/` | audit (all PASS) |
| `results/audit_nd_contrast.json` | `data_fillers_d/` | audit (all PASS) |
| `results/bind_xy.json` | `data/`, train split | x/y contrast: only the two candidate chains renamed |
| `results/week4_step1_tables.txt` | — | the three tables pasted from the lab |

## Headline: uniform vs filler-marked naming

Single accuracy / twin-pair accuracy, 360 test instances (180 pairs):

| mode | main uniform | n/d contrast | McNemar (base-only : contrast-only) |
|---|---|---|---|
| full | 0.211 / 0.144 | **0.925 / 0.894** | 0 : 257, p < 0.001 |
| window=64 | 0.089 / 0.000 | 0.083 / 0.000 | 9 : 7, p = 0.80 |
| local_global=64:first:4 | 0.081 / 0.000 | 0.072 / 0.000 | 4 : 1, p = 0.38 |
| block=4 | 0.072 / 0.000 | 0.072 / 0.000 | 0 : 0, p = 1.00 |
| gold_union=64 | 0.069 / 0.039 | 0.314 / 0.206 | 5 : 93, p < 0.001 |

The mask geometry is identical in the two runs (mean connections: full 3,675,971;
gold_union 164,625; window 143,164; local_global 151,976; block 51,205), so the
change is purely the naming of filler lines. Only the two modes that can see the
definition (full, gold_union) move; the three cutoff modes are unchanged.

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
  attention 0.211 -> 0.925 single, 0.144 -> 0.894 pair; cutoff modes unchanged.
- **x/y** (`results/bind_xy.json`; `w4_bind.py`): only the two candidate chains
  are renamed; the definition, fillers, remote digit and token positions stay the
  same (exactly three token ids differ). Runs on `paired_train`, per distance.
  Earlier one-distance runs gave pair accuracy 4/32 -> 10/32 at 450, 2/32 -> 13/32
  at 1646, 6/32 -> 9/32 at 4051. The committed JSON was produced before the tool
  sampled per distance; regenerate it with the command below.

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
- The main baseline was produced on the byte-identical `data/` that was already
  committed at `ab3c78a`; the n/d contrast uses `data_fillers_d/` from `f3214c4`.
  `w4_run.py` did not change between the two commits.
- `gold_union=64` uses gold annotations: it is an oracle reference, not a
  deployable method, and must not be ranked with the controls.
- The low gold_union scores (0.31 / 0.21 in the n/d condition, including at 450
  tokens) are "visible but unused" under a post-hoc mask; this extends the Week-3
  finding to all three distances and is discussed in the Week-4 log.
