# O2 results — LoRA under an already-visible definition

**Date:** 2026-12-07 (Week 4) · **Code:** `week4` (analyzer mode at `15df307`; O2 results through
`1955ec9`) · **Main adapter:** `results/lora_gu/adapter` (tracked; SHA-256
`7cb27194db9d9816897afdf4e2e486fde8280f44e7646c67dbbb3a6c89efc15e`)

**Model:** Qwen2.5-Coder-3B-Instruct, bf16, sdpa, 36 layers, RTX 4000 Ada (19.5 GB), base
weights frozen. **Data:** `week4/data/` (uniform `n` naming), `paired_test` 360 instances /
180 twin pairs at 450, 1646 and 4051 tokens; per distance the first 24 base programs of
`paired_train` train and the next 6 validate (288 / 72 instances).

## 1. Question and setup

With the mask fixed at `gold_union=64` (a 64-token window plus every gold definition token
made global), can a LoRA adapter learn to use a definition that is already visible? Training
and evaluation use the same mask. LoRA r=8 on `q_proj`/`v_proj`, alpha 16, lr 1e-4, batch 1,
gradient accumulation 4, 5 epochs. Validation saturates at epoch 1 (72/72), so the saved
adapter is epoch 1; two replication seeds (1 and 2) use 1 epoch each.

## 2. Main result

| Condition | Single correct / rows | Twin pairs both correct / pairs |
|---|---:|---:|
| Frozen, `gold_union=64` | 25/360 (6.9%) | 7/180 (3.9%) |
| Frozen, `analyzer_union=64` | 25/360 (6.9%) | 7/180 (3.9%) |
| LoRA, `gold_union=64`, seed 42 | **360/360 (100%)** | **180/180 (100%)** |
| LoRA, `gold_union=64`, seeds 1 and 2 | **360/360** | **180/180** |
| Gold adapter, `analyzer_union=64` | **360/360 (100%)** | **180/180 (100%)** |
| LoRA, `window=64`, all distances | 89/360 (24.7%) | 2/180 (1.1%) |
| Gold adapter under `window` at 4051 | 5/120 (4.2%) | 0/60 |
| Label-shuffle, `gold_union=64`, 450 | 19/120 (15.8%) | 1/60 (1.7%) |

## 3. Paired comparisons

Same instances; exact McNemar per item. The four instances of a base program are
correlated, so the program-level counts are the descriptive summary.

| Comparison | base-only : contrast-only | p | improved / unchanged / worse |
|---|---|---|---|
| `gold_union`, frozen vs LoRA | 0 : 335 | 2.857e-101 | 90 / 0 / 0 |
| `window`, frozen vs LoRA (all distances) | 27 : 84 | 5.462e-08 | 47 / 26 / 17 |
| Frozen `window` 4051 vs gold adapter under `window` 4051 | 6 : 5 | 1.000 | 4 / 21 / 5 |
| Frozen `gold_union` 450 vs label-shuffled training 450 | 6 : 16 | 5.248e-02 | 13 / 13 / 4 |

By distance, `gold_union`: 450 9/120 -> 120/120 (p = 7.704e-34), 1646 10/120 ->
120/120 (p = 1.541e-33), 4051 6/120 -> 120/120 (p = 9.630e-35); each distance has
30/30 programs improved. Frozen pair counts at 450 / 1646 / 4051 are 1/60, 4/60 and
2/60; the adapter is 60/60 at every distance. The two replication seeds reproduce
360/360 and 180/180; their paired comparisons are identical (0:335, p = 2.857e-101,
90/0/0).

## 4. Controls

- **Window, all distances:** single accuracy rises from 32/360 to 89/360 (p = 5.462e-08),
  but twin-pair accuracy stays at 2/180. Per distance: 450 13 -> 25 (p = 5.761e-02),
  1646 13 -> 31 (p = 6.427e-03), 4051 6 -> 33 (p = 7.428e-06); pairs 0 -> 1, 0 -> 1,
  0 -> 0. The single-accuracy gain is consistent with the answer prior (mode 4 is
  23/120 = 19.2% of the 450 test set) and local cues.
- **Window within the receptive field (450+1646):** 53/240 single (450 23/120,
  1646 30/120), 1/120 pairs; vs frozen window 19:46, p = 1.089e-03, program 24/27/9.
  At 4051, unseen and beyond the 2,269-token receptive field: 28/120 single, 0/60
  pairs; vs frozen 5:27, p = 1.131e-04, program 19/8/3. Indirect multi-hop reachability
  does not become a usable readout.
- **Strict cutoff:** the gold adapter evaluated under `window` at 4051 gives 5/120
  single and 0/60 pairs (6:5, p = 1.000, program 4/21/5).
- **Label shuffle (450, 5 epochs):** 19/120 single, 1/60 pairs (6:16, p = 5.248e-02,
  program 13/13/4), i.e. the answer prior, not the task.
- **Frozen reproduction:** `gold_union=64` at 450 gives 9/120 single and 1/60 pairs,
  matching the frozen baseline; the 450 gold adapter under window gives 8/120 and 0/60.

## 5. Findings

1. **LoRA unlocks an already-visible oracle definition.** Under the same mask the
   frozen model answers 25/360 single and 7/180 pairs; the adapter answers 360/360
   and 180/180, with 90/90 programs improved and none worse. Two replication seeds
   reproduce the result.
2. **The effect is evidence-specific.** Removing the definition (window) leaves
   single accuracy above the prior but twin-pair accuracy at chance; the strict
   4051 cutoff is null. The window-within-receptive-field run is a negative control.
3. **Label-shuffle does not reproduce the effect.** Shuffled labels reach the answer
   prior, not the task.
4. **The task is saturated at 3B under `gold_union`.** 100% means there is no
   distance gradient; the result is qualitative (adaptation can make visible evidence
   usable), not a calibrated estimate.
5. **The deployable analyzer selects the same evidence.** On this dataset the Week-2
   analyzer's definition spans equal the gold spans on 720/720 instances; frozen and
   adapter results under `analyzer_union` are identical to `gold_union`. The zero gap is a
   property of this template task, not evidence for real code.

## 6. Caveats

Three seeds (42, 1, 2) for the main condition, one seed for each control; one model and
one synthetic template task; `gold_union` is oracle visibility, not a deployable
selector; per-item McNemar treats four instances of a program as correlated, hence the
program-level counts; no multiplicity correction. The window and shuffle controls are
single-seed and should be read as directional.

## 7. Analyzer_union (source-level and model check)

`w4_analyzer.py` replaces the gold spans with the Week-2 analyzer's output: it builds the
dependency graph from source only and takes the deepest dependency-cone nodes (the
definitions) as the global evidence, keeping the `gold_union` mask rule. On all 720
instances the analyzer spans and token sets are exactly equal to the gold ones. A further
check confirms that the correct evidence is in the candidate set at every level: the
gold definition is in the dependency cone on 720/720 instances, is the unique deepest
node, and its blocks are a subset of the cone's blocks. The zero gap is therefore not a
final-step coincidence. The audit JSON records `failures`, `in_cone`, `deepest`,
`unique_gold_node`, `block_subset`, `span_exact` and `token_equal` per split, so one
script run reproduces all counts.

```
paired_train: n=360 failures=0 span_exact=360 token_equal=360 pass=True
paired_test:  n=360 failures=0 span_exact=360 token_equal=360 pass=True
```

The `analyzer_union=64` mask is therefore token-identical to `gold_union=64` (verified
with `torch.equal`). The lab run confirms it: frozen `analyzer_union` gives 25/360 single
and 7/180 pairs (450 9/120, 1646 10/120, 4051 6/120), with every per-item prediction
identical to the `gold_union` run; the gold adapter under `analyzer_union` gives 360/360
and 180/180, again with identical predictions. The analyzer gap is zero on this controlled
data; real-code generalization is not tested here.

## 8. Reproduce

```bash
python w4_lora.py --model "$MODEL" --mask gold_union --distances 450 1646 4051 \
  --epochs 5 --grad-checkpoint --out results/lora_gu
python w4_lora.py --model "$MODEL" --mask window --distances 450 1646 4051 \
  --epochs 5 --grad-checkpoint --out results/lora_win
python w4_lora.py --model "$MODEL" --mask window --distances 450 1646 \
  --epochs 5 --out results/lora_win_450_1646
python w4_lora_eval.py --model "$MODEL" --adapter results/lora_gu/adapter \
  --mask window --distances 4051 --out results/eval_lora_win_4051
python w4_compare.py --base results/main_uniform_frozen_3b/per_item.csv \
  --contrast results/lora_gu/per_item_test.csv --modes gold_union=64 \
  --out results/compare_lora_gu
```

Full command list: `week4/docs/runbooks/LAB_SETUP_ZH.md`. Per-item records and summaries:
`results/compare_lora_gu/`, `compare_lora_win/`, `compare_lora_win_4051/`,
`compare_lora_win_450_1646/`, `compare_lora_win_450_1646_on4051/`,
`compare_shuffled_450/`, and the seed runs.
