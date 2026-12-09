# Week 4 Experimental Work Summary

## 1. Experimental setup

- Model: Qwen2.5-Coder-3B-Instruct, frozen, bf16, sdpa, 36 layers, RTX 4000 Ada 19.5 GB.
- Tokenizer: `week3/_ref/tokenizer/`.
- Readout: completion prompt, final-position 10-way digit readout; no tokenizer training.
- Effective receptive field: `1 + 36 x 63 = 2,269` tokens.
- Three experimental lines: O2 paired counterfactuals, LCC real-code evidence selection, and the four-position equal-length frozen test.
- Data, scripts and small results are tracked; large `results/` files and adapter weights follow the repository rules.

## 2. O2: paired counterfactual experiments

### 2.1 Research questions and data

Research questions:

1. Can the frozen 3B model reliably read a remote definition when that definition is already visible?
2. Can LoRA learn to use the visible definition instead of relying on position or answer priors?
3. How do `window=64`, `local_global=64:first:4`, `block=4` and `gold_union=64` differ at near and far distances?

Data:

- 180 base programs / 720 rows: 90 train bases and 90 test bases.
- Test set 360 questions / 180 twin pairs, 120 per distance; distances 450, 1646 and 4051 tokens.
- Each base has 2 query variants x 2 numeric twins; twins differ by one digit in the remote definition.
- Main data `data/` uses uniform n naming; parallel `data_fillers_d/` changes only the first character of filler lines to d, with programs, indices and answers unchanged.
- Visibility: `full`, `window=64`, `local_global=64:first:4`, `block=4`, `gold_union=64`, `analyzer_union=64`.

### 2.2 Naming control experiments

Finding: under the initial uniform n naming, frozen full was only 76/360 (21.1%), twins 26/180 (14.4%), flip 86.1%. The model saw the remote digit but could not reliably locate it among many same-shape names.

Treatment: two single-variable controls.

| Control | Change | Result |
|---|---|---|
| x/y candidate renaming | rename only the two final candidates, x/y on half the programs and y/x on the other half | twin 450 4/32->10/32; 1646 2/32->13/32; 4051 6/32->9/32 |
| n/d filler contrast | change only the first character of filler lines to d; evidence lines stay n; shared indices | frozen full 76/360 -> 333/360 (92.5%); twins 26/180 -> 161/180 (89.4%); gold_union 6.9% -> 31.4% |
| 1.5B diagnostic | same programs, only filler prefix changed | 450 62.5% -> 100%; 4051 31% -> 94% |

Conclusion: name localizability is the main cause, not distance itself. Uniform n is the main baseline and d is the parallel contrast; both use the same programs, share indices, and replacing d by n must restore every code byte-for-byte. x/y is only a separate candidate-name diagnostic.

### 2.3 Frozen and LoRA results

| Setting | Single correct / rows | Twin pairs both correct / pairs |
|---|---:|---:|
| Initial uniform-name full (all attention) | 76/360 (21.1%) | 26/180 (14.4%) |
| Frozen gold_union=64 | 25/360 | 7/180 |
| Frozen window=64 (all distances) | 32/360 | 0/180 |
| Frozen analyzer_union=64 | 25/360 | 7/180 |
| LoRA gold_union=64 | **360/360** | **180/180** |
| LoRA window=64 (trained+evaluated all distances) | 89/360 | 2/180 |
| LoRA window, trained only on 450+1646 (same domain) | 53/240 | 1/120 |
| LoRA window, trained 450+1646 -> unseen 4051 | 28/120 | 0/60 |
| Gold adapter under window 4051 | 5/120 | 0/60 |
| Label-shuffle 450 | 19/120 | 1/60 |

Paired tests:

| Comparison | base-only : contrast-only | p | Program improved / unchanged / worse |
|---|---:|---:|---:|
| Gold adapter vs frozen gold_union | 0:335 | 2.857e-101 | 90 / 0 / 0 |
| Frozen window vs LoRA window (all distances) | 27:84 | 5.462e-08 | 47 / 26 / 17 |
| Frozen window 4051 vs gold adapter under window 4051 | 6:5 | 1.000 | 4 / 21 / 5 |
| Frozen gold_union 450 vs label-shuffled training 450 | 6:16 | 5.248e-02 | 13 / 13 / 4 |

LoRA: r=8, `q_proj`/`v_proj` only, alpha=16, lr=1e-4, batch=1, grad accumulation=4, 5 epochs. Validation saturated at epoch 1 (72/72), so epoch 1 was selected. Main adapter: 7,391,728 bytes, SHA-256 `7cb27194db9d9816897afdf4e2e486fde8280f44e7646c67dbbb3a6c89efc15e`.

### 2.4 Analysis and conclusions

- Frozen gold_union is only 25/360: the frozen model almost never uses the remote definition reliably; the initial full 21.1% further shows that name localization is a major bottleneck.
- LoRA reaches 360/360 and 180/180 under gold visibility: training can teach the model to use an already-visible definition. This is an upper-bound experiment, not a deployment result.
- Window gets 89/360 over all distances, but 33/120 at 4051; an adapter trained only on 450+1646 drops to 28/120 on unseen 4051. Window gains do not extrapolate beyond the receptive field.
- The gold adapter under window at 4051 gets only 5/120; the 4051 6:5 paired comparison is not significant, so cutoff itself explains most of the failure.
- The analyzer_union audit is 720/720 (span/token equality plus in_cone/deepest/unique/block_subset); frozen remains 25/360, and the gold adapter predicts identically under analyzer and gold visibility. This only shows that the analyzer selects the same evidence on the restricted synthetic template; it does not transfer directly to real Python.

## 3. LCC evidence selection on real code

### 3.1 Research questions and sample

Research questions:

1. How many candidates does the strict Week-2 analyzer produce on real Python?
2. How much evidence do lexical and structural proxies cover at 64/128/256-token budgets?
3. Can a reranker trained on real-code features beat lexical and nearest-first distance?

Sample:

- 30 rows from `microsoft/LCC_python` validation, fixed seed 20261207. Full contexts are not committed; the manifest with indices and SHA-256 is committed.
- 30/30 fetched; 0 blank targets, 0 multi-line targets, 0 missing final newlines.
- Manual verification: 3 docstring rows (3713, 5088, 9707; 9707 is a testcode example inside the IOStream class docstring); the other 27 rows are code; 3 whole-line copyable rows (2340, 3277, 5224).
- 1373 has the same assignment with different internal spacing, so `copyable=no`. 2066 distinguishes line 357 (assignment) from line 373 (the query). 2417 is recorded as "partial support: the comparison pattern is derivable, but the NINETH threshold is not uniquely determined".

### 3.2 Strict analyzer and coverage

- Strict analyzer: 0/30 produce candidates; 9 SyntaxError, 8 IndentationError, 13 ValueError (imports, rebinding, no final `result`, restricted subset).
- Relaxed structural proxy: candidates for 23/30, but it is not a full static analyzer; 6 evidence rows never enter the candidate set.
- Lexical: candidates for 30/30.
- Prefix mode: query names come only from the last 64 Qwen tokens; the structural scope is also inferred from the prefix; gt is never read. With two fake gt strings on the same context, candidate lines and order are identical 30/30.
- The free local window is line-expanded: 64-139 line-billed tokens. Budgets 32/64/128/256 charge only additional remote tokens.

| Method | Unbounded evidence recall | 64-token sample hit | 64-token line recall | 256-token line recall |
|---|---:|---:|---:|---:|
| structural | 0.341 | 0.556 | 0.123 | 0.266 |
| lexical | 0.755 | 0.481 | 0.095 | 0.273 |

- Structural never has a candidate for 6/27 rows. Lexical has no missing-candidate rows, but ranking failures fall from 17 to 4 as the budget grows.
- Three acceptance rows (lexical, 64 tokens): 2340 candidate yes and selected no; 3277 candidate yes and selected no; 5224 candidate no. With gt, all three are selected; 5224 is a candidate-generation failure the reranker cannot fix.

### 3.3 Reranker

- Training data are the internal split of the official LCC test split: 873 train, 201 val, 199 internal held-out; the 30 dev rows are regression only and are never used for training.
- Splits are formed after grouping by shared normalized 20-line shingles, preventing cross-split near-duplicates. The old 2,000-row scan (295 rows) has a manifest and restore script.
- Three methods (learned uses 4 CPU features: tail identifier matches, distance, defines-matched-name, line token cost): lexical, nearest-first distance, learned.

Internal held-out 199 rows:

| Method | Hit rate | Line recall |
|---|---:|---:|
| lexical | 0.116 | 0.081 |
| distance | **0.261** | **0.155** |
| learned | 0.161 | 0.135 |

Paired: learned vs lexical 21:12, p = 0.1628; learned vs distance 18:38, p = 0.0105; distance vs lexical 41:12, p = 0.0001.

Conclusion: the learned reranker fails held-out validation; nearest-first distance is the strongest reliable real-code baseline. Cases such as 5224 remain candidate-generation failures.

## 4. Four-position equal-length frozen test

### 4.1 Research questions and design

Research question: how do full, window, local_global and analyzer_union behave when the definition distance changes, and is the near/far difference caused by the mask rather than prompt length or content?

Design:

- 90 new base programs, seed base 20261208; each has 2 queries x 2 twins x 4 positions.
- Positions: window (actual 59), about 450 (449), about 1646 (1649), about 4051 (4049) tokens.
- Every base has exactly 4,300 actual prompt tokens in all four layouts; the definition is written into a designated filler slot, the original filler at that slot is omitted, and all other fillers, line counts and token counts stay fixed; it always appears before first use.
- n and n-d naming; 1,440 rows x 4 modes = 5,760 forwards per naming; 11,520 total.
- Same frozen checkpoint; completion readout; four modes: full, window=64, local_global=64:first:4, analyzer_union=64.
- The generator uses compact assignments (`na=nd+1`) so the whole definition is directly visible in the 64-token window.

### 4.2 Acceptance

- 360 base/query/twin groups: token lengths equal 360, semantics equal 360, window fully direct 360, remote never direct 1080, analyzer spans/tokens equal 1440.
- Twins: one-digit difference 720, answers differ 720; 0 failures.
- Both n and d manifests and audits pass.

### 4.3 Main table (correct / 360)

n naming:

| Method | window (target 32, measured 59) | 450 (449) | 1646 (1649) | 4051 (4049) |
|---|---:|---:|---:|---:|
| full | 130 | 243 | 203 | 216 |
| window=64 | 174 | 39 | 39 | 39 |
| local_global=64:first:4 | 114 | 41 | 42 | 41 |
| analyzer_union=64 | 174 | 161 | 142 | 68 |

d naming:

| Method | window (target 32, measured 59) | 450 (449) | 1646 (1649) | 4051 (4049) |
|---|---:|---:|---:|---:|
| full | 332 | 236 | 235 | 291 |
| window=64 | 183 | 30 | 33 | 31 |
| local_global=64:first:4 | 299 | 41 | 41 | 41 |
| analyzer_union=64 | 149 | 44 | 61 | 51 |

### 4.4 Twin pairs both correct / 180

n naming:

| Method | window (target 32, measured 59) | 450 (449) | 1646 (1649) | 4051 (4049) |
|---|---:|---:|---:|---:|
| full | 35 | 108 | 80 | 94 |
| window=64 | 63 | 0 | 0 | 0 |
| local_global | 36 | 0 | 0 | 1 |
| analyzer_union | 65 | 58 | 46 | 15 |

d naming:

| Method | window (target 32, measured 59) | 450 (449) | 1646 (1649) | 4051 (4049) |
|---|---:|---:|---:|---:|
| full | 155 | 101 | 98 | 134 |
| window=64 | 75 | 0 | 0 | 0 |
| local_global | 134 | 0 | 0 | 0 |
| analyzer_union | 49 | 7 | 9 | 5 |

### 4.5 Key base-program cluster bootstrap (95% CI)

| Comparison | Estimate | 95% CI |
|---|---:|---:|
| n full near-far | -0.239 | [-0.322, -0.156] |
| n window near-far | +0.375 | [+0.297, +0.450] |
| n (window-full) near-far | +0.614 | [+0.494, +0.728] |
| d full near-far | +0.114 | [+0.069, +0.158] |
| d window near-far | +0.422 | [+0.344, +0.500] |
| d (window-full) near-far | +0.308 | [+0.217, +0.397] |
| n analyzer-window at 4051 | +0.081 | [+0.028, +0.133] |
| d analyzer-window at 4051 | +0.056 | [+0.017, +0.094] |
| n->d full at window | +0.561 | [+0.500, +0.619] |
| n->d full at 4051 | +0.208 | [+0.144, +0.281] |
| n->d analyzer at 450 | -0.325 | [-0.397, -0.253] |

### 4.6 Conclusions

1. The window near-to-far drop is clear: n 48.3% to 10.8%, d 50.8% to 8.6%; far twin pairs are 0 for window (analyzer only n 15, d 5).
2. Full under n is not "stable near": 36.1% to 60.0%, near-far = -0.239, CI excludes zero. This is the main anomaly to explain.
3. Full under d is 92.2% near and 80.8% far, relatively stable. The n/d gap at full/near is +0.561, while at window/near it is only +0.025 (not significant).
4. analyzer_union at 4051 adds only +8.1pp (n) and +5.6pp (d), still far below full.
5. Twin-pair counts are the stricter test: far window has zero both-correct pairs, so "guessing one digit" cannot pass.

## 5. Problems found and resolved

- The 4051 4-D mask materializes attention and OOMs; `--grad-checkpoint` fixes it.
- `n_code_tokens` previously included the prompt length and overcounted by 8; fixed and backfilled across 1,320 rows.
- Three split adapters were accidentally tracked (7,391,728 bytes each); commit 4e4b60b removed them and kept only the main adapter.
- The 4051 mask-swap doc command pointed at `lora_gu_450` but the actual run used the joint three-distance `lora_gu` adapter; the docs were corrected.
- The label-shuffle control now records correct-label training (450 118/120, 58/60) and shuffled-label training (19/120, 1/60); training metrics record the `label_shuffle` flag.
- p-values were once rounded to 0.0000; changed to scientific notation, and the historical `docs/paired/history/week4_step1_tables.txt` is marked as a rounded snapshot.
- The LCC CSV was once GBK with dates as 2026/12/8; changed to UTF-8 and ISO dates; 9707/1373/2066/2417 notes were corrected.
- Data and results: O2 paired data, four-layout manifests/audits, the LCC 30-row sample manifest, and the old 295-row exclusion manifest/restore are reproducible; large `results/` files are not committed.

## 6. Overall conclusions and next experiments

- O2: the frozen model nearly fails on the remote definition; LoRA reaches 360/360 under gold/analyzer visibility, but this is an upper-bound experiment, not a deployment result; window far failure is mainly cutoff.
- LCC: strict analyzer is 0/30 and is limited by syntax/subset support; structural is only a proxy; the learned reranker fails, and nearest-first distance is the stronger baseline.
- Four-position: window collapses at the far end; full under n is anomalously low near; d naming substantially improves the near end; analyzer_union gives only a small far gain.
- Next experiments:
  1. Explain the n/full near anomaly (position, attention sink, filler density);
  2. annotate non-copy dependency evidence manually;
  3. separate copy-completion evidence from real-dependency evidence;
  4. validate candidate generation and reranking on real code rather than only the synthetic template.

## 7. File index

- O2: [O2_Results_ZH.md](../paired/O2_Results_ZH.md), [O2_Results_EN.md](../paired/O2_Results_EN.md), [RESULTS.md](../paired/RESULTS.md), [LAB_SETUP_ZH.md](../runbooks/LAB_SETUP_ZH.md)
- LCC: [LCC_Sample_Manifest.json](../../manifests/lcc/LCC_Sample_Manifest.json), [LCC_Sample_Review_ZH.md](../lcc/history/LCC_Sample_Review_ZH.md), [LCC_Sample_Verification_ZH.csv](../../annotations/lcc/LCC_Sample_Verification_ZH.csv), [LCC_Sample_Verification_EN.csv](../../annotations/lcc/LCC_Sample_Verification_EN.csv), [LCC_Verification_Audit_ZH.md](../lcc/LCC_Verification_Audit_ZH.md), [LCC_Verification_Audit_EN.md](../lcc/LCC_Verification_Audit_EN.md), [LCC_Coverage_Report.md](../lcc/LCC_Coverage_Report.md), [LCC_Ranker_Report.md](../lcc/LCC_Ranker_Report.md), [LCC_Ranker_2000_Manifest.json](../../manifests/lcc/LCC_Ranker_2000_Manifest.json)
- Four-position: [LAYOUT_EXPERIMENT.md](../layout/LAYOUT_EXPERIMENT.md), [Layout_Test_Results.md](../layout/Layout_Test_Results.md), [Layout_Test_Results.json](../layout/Layout_Test_Results.json), [Layout_Test_Manifest_n.json](../../manifests/layout/Layout_Test_Manifest_n.json), [Layout_Test_Manifest_d.json](../../manifests/layout/Layout_Test_Manifest_d.json), [Layout_Test_Audit_n.json](../../manifests/layout/Layout_Test_Audit_n.json), [Layout_Test_Audit_d.json](../../manifests/layout/Layout_Test_Audit_d.json), [w4_layout.py](../../w4_layout.py), [w4_layout_audit.py](../../w4_layout_audit.py), [w4_layout_tables.py](../../w4_layout_tables.py)
- Adapter: the repository tracks the full-distance gold main adapter (`results/lora_gu/adapter`: weights, config and card). Other runs keep only committed metrics and per-item records; reevaluating their adapters requires lab weights or retraining.
