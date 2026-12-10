# Week 4 paired results index

Frozen Qwen2.5-Coder-3B-Instruct (bf16, sdpa, 36 layers, RTX 4000 Ada).
360 test instances = 180 twin pairs, three distances (450 / 1646 / 4051 tokens).

Week 4 entry points: [中文总结](../summary/WEEK4_WORK_SUMMARY_ZH.md) ·
[English summary](../summary/WEEK4_WORK_SUMMARY_EN.md) ·
[layout results](../layout/Layout_Test_Results.md) ·
[LCC reports](../lcc/).
Code: `week4` at `ebe824b`; results committed through `1955ec9`. The frozen result
files were first committed at `54014b7`; O2 (LoRA) was added in
`cb3e9bc`–`1955ec9`. Results are in `.gitignore`, so they are added with
`git add -f`; the main LoRA adapter is the one tracked binary (its SHA-256 is in
`metrics.json`).

Narrative results: [O2_Results_EN.md](O2_Results_EN.md) · [O2_Results_ZH.md](O2_Results_ZH.md).
Runbook: [LAB_SETUP_ZH.md](../runbooks/LAB_SETUP_ZH.md).

## Conditions

| Directory / file | Data | What it is |
|---|---|---|
| `results/main_uniform_frozen_3b/` | `data/` (uniform `n<salt><idx>`) | main baseline, full run, 360 instances x 5 modes |
| `results/nd_contrast_frozen_3b/` | `data_fillers_d/` (fillers marked `d...`, same numbering) | n/d contrast, full run |
| `results/compare_nd/` | both of the above | paired comparison; `compare_summary.csv` (per-item exact McNemar) and `program_level.csv` |
| `results/gate_main_uniform.json` | `data/`, 450 tokens, 16 items | readout gate of the main condition |
| `data/audit.json` | `data/` | audit (all PASS); the duplicate under `results/` was removed |
| `data_fillers_d/audit.json` | `data_fillers_d/` | audit (all PASS); the duplicate under `results/` was removed |
| `results/bind_xy.json` | `data/`, train split | x/y contrast: only the two candidate chains renamed |
| `history/week4_step1_tables.txt` | — | historical terminal snapshot of the first run; its compare `mcnemar_p` was printed with 4 decimals — cite `compare_summary.csv` for exact p |
| `results/lora_gu/` | `data/`, paired_train split | main O2 adapter trained under `gold_union=64` (all distances); the only tracked adapter, SHA-256 in `metrics.json` |
| `results/lora_win/` | same | `window=64` control adapter (weights on the lab only) |
| `results/lora_gu_450/`, `results/lora_gu_test450_1646/`, `results/lora_gu_test4051/` | same | supplementary distance-specific runs |
| `results/lora_gu_450_shuffled/` | same | label-shuffle control, 5 epochs |
| `results/eval_frozen_gu_450/`, `eval_lora_win_450/`, `eval_lora_win_4051/`, `eval_shuffled_450/` | `paired_test` | frozen/adapter evaluations used as controls |
| `results/compare_lora_gu/`, `compare_lora_win/`, `compare_lora_win_4051/`, `compare_shuffled_450/` | paired | O2 paired comparisons (McNemar, program-level) |
| `results/lora_gu_seed1/`, `results/lora_gu_seed2/` | same | replication seeds 1 and 2, 1 epoch each |
| `results/compare_lora_gu_seed1/`, `results/compare_lora_gu_seed2/` | paired | seed comparisons vs the frozen baseline |
| `results/analyzer_union_check.json` | `data/` | analyzer spans vs gold (720/720 exact, token-equal) |
| `results/analyzer_union_frozen_3b/` | `paired_test` | frozen `analyzer_union=64` (25/360 single, 7/180 pairs); its old `summary.csv` predates the no-reach fix, so `0.000` visibility means skipped, not measured |
| `results/eval_lora_analyzer/` | `paired_test` | gold adapter under `analyzer_union=64` (360/360, 180/180) |
| `results/lora_win_450_1646/` | `data/`, paired_train 450+1646 | window+LoRA supplementary run (within the 2,269-token receptive field) |
| `results/eval_lora_win_450_1646_on4051/` | paired_test 4051 | that adapter evaluated at an unseen distance; strict cutoff |
| `results/compare_lora_win_450_1646/`, `compare_lora_win_450_1646_on4051/` | paired | supplementary comparisons vs frozen window |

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

## O2: LoRA under gold_union=64 (first experiment)

Question: with the mask fixed at `gold_union=64` (window 64 plus the gold
definition tokens global), can a LoRA adapter learn to use a definition that is
already visible? Training and evaluation use the same mask; the frozen
`gold_union=64` row above is the baseline.

Setup: LoRA r=8 on `q_proj`/`v_proj`, alpha 16, lr 1e-4, 5 epochs, batch 1 with
gradient accumulation 4; base weights frozen. The four instances of a base
program stay together: per distance the first 24 base programs of `paired_train`
train and the next 6 validate (288 / 72 instances); `paired_test` (360 / 180) is
untouched. The main adapter is trained on all three distances (seed 42); two
replication seeds (1 and 2) use the same split and 1 epoch, because validation
already saturates at epoch 1 (72/72). The only tracked weights are
`results/lora_gu/adapter` (7.4 MB, SHA-256
`7cb27194db9d9816897afdf4e2e486fde8280f44e7646c67dbbb3a6c89efc15e`).

| Condition | Single | Twin pairs |
|---|---|---|
| frozen, `gold_union=64` | 25/360 (6.9%) | 7/180 (3.9%) |
| frozen, `analyzer_union=64` | 25/360 (6.9%) | 7/180 (3.9%) |
| LoRA, `gold_union=64`, all distances (seed 42) | **360/360 (100%)** | **180/180 (100%)** |
| LoRA, `gold_union=64`, seeds 1 and 2 (1 epoch each) | **360/360** | **180/180** |
| gold adapter, `analyzer_union=64` | **360/360 (100%)** | **180/180 (100%)** |
| LoRA, `window=64`, all distances | 89/360 (24.7%) | 2/180 (1.1%) |
| gold adapter, window at 4051 (cutoff) | 5/120 (4.2%) | 0/60 |
| label-shuffle, `gold_union=64`, 450 | 19/120 (15.8%) | 1/60 (1.7%) |

Paired comparisons on the same instances (exact McNemar per item; the four
instances of a base program are correlated, so the program-level counts are the
descriptive summary):

| Comparison | base-only : contrast-only | p | programs improved / unchanged / worse |
|---|---|---|---|
| gold_union, frozen vs LoRA | 0 : 335 | 2.857e-101 | 90 / 0 / 0 |
| window, frozen vs LoRA | 27 : 84 | 5.462e-08 | 47 / 26 / 17 |
| window 4051 cutoff | 6 : 5 | 1.000 | 4 / 21 / 5 |
| label-shuffle 450 | 6 : 16 | 5.248e-02 | 13 / 13 / 4 |

By distance, gold_union: 450 9/120 -> 120/120 (p = 7.704e-34), 1646 10/120 ->
120/120 (p = 1.541e-33), 4051 6/120 -> 120/120 (p = 9.630e-35); each distance
has 30/30 programs improved. The frozen pair counts at 450 / 1646 / 4051 are
1/60, 4/60 and 2/60; the adapter is 60/60 at every distance.

1. **LoRA unlocks an already-visible definition.** Under the same mask the frozen
   model answers 25/360 single and 7/180 pairs; the adapter answers 360/360 and
   180/180, with 90/90 programs improved and none worse (paired p = 2.9e-101).
   Replication seeds 1 and 2 (one epoch each, same split) also reach 360/360 and
   180/180; their paired comparisons are identical (0:335, p = 2.857e-101,
   90/0/0). The effect is therefore not a single-seed coincidence.
2. **The effect is evidence-specific.** With the definition removed (window=64),
   the same training reaches 89/360 single but only 2/180 pairs; at 4051, where
   the window is beyond the 2,269-token receptive field, the gold adapter
   answers 5/120 and 0/60 pairs and the paired comparison is null (6:5, p = 1.00,
   4 improved / 21 unchanged / 5 worse). The window adapter's single-accuracy gain
   (32 -> 89, p = 5.5e-08) is consistent with the answer prior and local cues: the
   twin-pair metric, which requires reading the remote digit, stays at chance.
3. **Label-shuffle training does not reproduce the effect.** 19/120 single and
   1/60 pairs; 19/120 is what the answer prior alone gives (mode 4 is 23/120 =
   19.2% of the 450 test set). The paired comparison is 6:16, p = 0.0525.
4. **Controls.** Frozen `gold_union=64` at 450 reproduces 9/120 single and 1/60
   pairs; the 450 gold adapter under window gives 8/120 and 0/60. Supplementary
   runs agree: 450-only (5 epochs) 118/120 and 58/60; 450+1646 (1 epoch) 240/240
   and 120/120; 4051-only (1 epoch, gradient checkpointing) 113/120 and 54/60.

5. **Window training within the receptive field is a negative control.**
   With 36 layers and window 64 the effective receptive field is 2,269 tokens, so
   450 and 1646 are indirectly reachable even without a direct connection. An
   adapter trained only on those two distances (5 epochs; selected epoch 2;
   validation pair accuracy 0 at every epoch) reaches 53/240 single (450 23/120,
   1646 30/120) but only 1/120 twin pairs; against frozen window the paired
   comparison is 19:46, p = 1.089e-03, program level 24 / 27 / 9. At 4051, which
   this adapter never saw and which is beyond the receptive field, it gives 28/120
   single and 0/60 pairs (vs frozen 5:27, p = 1.131e-04, program 19 / 8 / 3). Thus
   training under window raises single accuracy through the answer prior and local
   cues even at 4051, but never converts indirect reachability into a usable
   readout of the remote digit; the twin-pair metric stays at chance. This
   strengthens the evidence-specific reading of the gold_union result.

6. **The deployable analyzer selects the same evidence.** `w4_analyzer.py` replaces the
   gold spans with the Week-2 analyzer's deepest dependency-cone nodes; on 720/720
   instances the spans and token sets equal the gold ones. Frozen `analyzer_union=64`
   gives 25/360 single and 7/180 pairs (450 9/120, 1646 10/120, 4051 6/120) with
   per-item predictions identical to the `gold_union` run; the gold adapter under
   `analyzer_union=64` gives 360/360 and 180/180, also prediction-identical. The
   analyzer gap is zero on this controlled data; real-code generalization is not tested.
   The correct evidence is in the candidate set at every level: the gold definition is in
   the dependency cone on 720/720 instances, is the unique deepest node, and its blocks
   are a subset of the cone's blocks. The audit records `failures`, `in_cone`,
   `deepest`, `unique_gold_node`, `block_subset`, `span_exact` and `token_equal` per split.

Caveats: three seeds (42, 1, 2) all reach 360/360, but this is still one model
and one synthetic template task; `gold_union` is an oracle visibility condition
(`analyzer_union` matches it on this data, but is not tested on real code); 100% means
the task is saturated at 3B, so the result
is qualitative (adaptation can make visible evidence usable) rather than a
calibrated estimate. No multiplicity correction is applied.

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

# O2: LoRA under a fixed mask; --grad-checkpoint is required at 4051
python w4_lora.py --model "$MODEL" --mask gold_union --distances 450 1646 4051 \
  --epochs 5 --grad-checkpoint --out results/lora_gu
python w4_lora.py --model "$MODEL" --mask window --distances 450 1646 4051 \
  --epochs 5 --grad-checkpoint --out results/lora_win
python w4_lora_eval.py --model "$MODEL" --adapter results/lora_gu/adapter \
  --mask window --distances 4051 --out results/eval_lora_win_4051
python w4_compare.py --base results/main_uniform_frozen_3b/per_item.csv \
  --contrast results/lora_gu/per_item_test.csv --modes gold_union=64 \
  --out results/compare_lora_gu
# window, 4051 cutoff and shuffled comparisons: see ../runbooks/LAB_SETUP_ZH.md
```

## Notes

- `results/` is ignored by git; add or update files with `git add -f`.
- `compare_summary.csv` writes `mcnemar_p` in scientific notation; the exact
  full/all value is 8.636e-78 (base-only 0, contrast-only 257). `program_level.csv`
  aggregates the four instances of each base program.
- The per-run `mcnemar.csv` files also print `p_exact` in scientific notation
  (e.g. main full vs gold_union = 9.089e-10). Earlier six-decimal entries such as
  `0.000000` were display rounding. The historical snapshot
  `history/week4_step1_tables.txt` keeps its original 4-decimal rendering and is marked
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
- O2 per-item files were regenerated so `n_code_tokens` matches the frozen
  code-token count; the earlier export included the 8-token readout suffix.
- Subset comparisons (4051 cutoff, shuffled 450) use `--intersect`; their
  `compare_meta.json` records `intersected: true` and `cells_dropped: 240`.
- The main O2 adapter is tracked despite `results/` and `*.safetensors` being
  ignored; add it explicitly with `git add -f results/lora_gu/adapter`. All other
  adapters stay on the lab.
