# Week 4 Work Summary (2026-12-05 to 2026-12-09)

## 0. Simple Summary

> Basis: the full local session log (9,692 events, including pre-compaction turns) plus repository code, commits, reports and per-item results; not only the compaction summary.

Week 4 covered three lines of work: the O2 paired-counterfactual LoRA study, a real-code evidence-selection analysis on LCC-Python, and a four-position equal-length frozen test with 11,520 forwards. The main findings are: the frozen 3B model almost always fails on a remote definition; LoRA reaches 360/360 and 180/180 when the definition is visible; a local window loses the remote definition; and on real code, a nearest-first distance baseline is stronger than the trained reranker.

## 1. Common setup

- Model: Qwen2.5-Coder-3B-Instruct, frozen, bf16, sdpa, 36 layers, RTX 4000 Ada 19.5 GB.
- Tokenizer: `week3/_ref/tokenizer/`.
- Readout: completion prompt, final-position 10-way digit readout; no tokenizer training.
- Effective receptive field: `1 + 36 x 63 = 2,269` tokens.
- Code version: current Week-4 branch; O2, LCC and four-layout experiments each have their own scripts and results.
- Data policy: small files, scripts and summaries are tracked; `results/` and adapter weights follow the existing rules.

### 1.1 Initial Week-4 task and pivot

At the start of this session there was no `week4/` directory. From the Week-3 report, the supervisor-meeting prep and the synopsis, the inferred **O1 (12/8)** scope was: 200 programs with two dependency chains sharing one remote definition, two query variants each, 50 manual checks, block consistency >= 95%, overlap >= 80%, and a selector-divergence rate.

The O1 overlap generator was **not implemented**. The user redirected the first step to a frozen baseline on the new paired counterfactual data, then to LoRA. Week 4 therefore delivered the O2 main experiment, the LCC real-code analysis and the four-layout frozen test; O1 remains a follow-up.

## 2. O2: paired counterfactuals + LoRA

### 2.1 Data

- Final data: 180 base programs / 720 rows; 90 train bases and 90 test bases; test set 360 questions / 180 twin pairs, 120 per distance.
- Main data is `data/` (uniform n); the parallel contrast is `data_fillers_d/` (filler prefix d); both use the same programs.
- Per distance, LoRA uses the first 24 train bases / 6 validation bases (288 / 72 rows), with 360 test rows; the 5 epochs only confirm convergence, and epoch 1 is selected.
- Three distances: 450, 1646, 4051 tokens; twins differ by one digit in the remote definition.
- Visibility: `full`, `window=64`, `local_global=64:first:4`, `block=4`, `gold_union=64`, `analyzer_union=64`.
- Naming: uniform `n` is the main baseline; changing only the first character of filler lines to `d` is the parallel contrast; numbering is unchanged.

### 2.2 Results

| Setting | Single correct / 360 | Twin pairs both correct / 180 |
|---|---:|---:|
| Initial uniform-name full (all attention, earlier run) | 76/360 (21.1%) | 26/180 (14.4%) |
| Frozen gold_union=64 (final O2 baseline) | 25/360 | 7/180 |
| Frozen window=64 (all distances) | 32/360 | 0/180 |
| Frozen analyzer_union=64 | 25/360 | 7/180 |
| LoRA gold_union=64 | **360/360** | **180/180** |
| LoRA window=64 (trained+evaluated all distances) | 89/360 | 2/180 |
| LoRA window, trained only on 450+1646 (same domain) | 53/240 | 1/120 |
| LoRA window, trained 450+1646 -> unseen 4051 | 28/120 | 0/60 |
| Gold adapter under window 4051 | 5/120 | 0/60 |
| Label-shuffle 450 | 19/120 | 1/60 |

Paired checks:

- Gold adapter vs frozen gold_union: 0:335, p = 2.857e-101; per-program 90/0/0.
- Frozen window vs LoRA window (all distances): 27:84, p = 5.462e-08; per-program 47/26/17.
- Window 4051 cutoff (gold adapter vs frozen): 6:5, p = 1.000; per-program 4/21/5.
- Label-shuffle 450 control: 6:16, p = 5.248e-02; per-program 13/13/4.

LoRA: r=8, `q_proj`/`v_proj` only, alpha=16, lr=1e-4, batch=1, grad accumulation=4, 5 epochs. Validation saturated at epoch 1 (72/72), so epoch 1 was selected. Main adapter: 7,391,728 bytes, SHA-256 `7cb27194db9d9816897afdf4e2e486fde8280f44e7646c67dbbb3a6c89efc15e`.

### 2.3 Interpretation

- The initial uniform-name full run is only 21.1%: locating the remote definition among many same-shape names, not formatting, is the bottleneck. The final O2 frozen gold_union baseline is 25/360; do not mix the two numbers.
- LoRA reaches 360/360 and 180/180 under gold visibility: training can teach the model to use a visible definition.
- The all-distance LoRA window model gets 89/360 and 2/180; at 4051 alone it is 33/120 and 0/60. A separate adapter trained only on 450+1646 gets 53/240 and 1/120 in-domain, but drops to 28/120 and 0/60 on unseen 4051. Near-end gains do not extrapolate beyond the receptive field.
- The gold adapter under window at 4051 gets only 5/120 and 0/60; the 4051 6:5 paired comparison is not significant, so cutoff itself explains most of the failure.
- The analyzer_union audit is 720/720 (span/token equality plus in_cone/deepest/unique/block_subset); frozen remains 25/360. The gold adapter predicts identically under analyzer visibility and under gold visibility, so the trained readout can use analyzer-selected evidence; however the analyzer only covers the restricted synthetic subset and does not transfer directly to real Python.

### 2.4 Naming diagnostic: n main, d parallel

- Under the initial uniform n naming, frozen full was only **76/360 (21.1%)**, twins 26/180 (14.4%), flip 86.1%: the model saw the remote digit but could not reliably locate it among many same-shape names.
- Renaming only the two final candidates (x/y) lifted twin accuracy at 450 from 4/32 to 10/32, at 1646 from 2/32 to 13/32, and at 4051 from 6/32 to 9/32. This helped, but was not the main fix.
- Changing only the first character of filler lines to d (n/d contrast) lifted frozen full from 21.1% to **92.5% (333/360)**, twins from 14.4% to 89.4%, and gold_union from 6.9% to 31.4%; window/local_global/block were essentially unchanged.
- An earlier 1.5B diagnostic (same programs, only filler prefix changed) showed 62.5% -> 100% at 450 and 31% -> 94% at 4051, confirming that hard-to-locate names, not distance itself, were the main cause.
- The user therefore kept **uniform n as the main baseline and d as a parallel contrast**: same programs, only the filler prefix changes, shared index, and replacing d by n must restore every code byte-for-byte. x/y is a separate candidate-name diagnostic, never mixed into the main baseline.
- The final O2 main result still reports the conservative n baseline (gold_union 25/360); d is reported separately and not pooled.

## 3. LCC: evidence selection on real code

### 3.1 Sample and manual verification

- 30 rows from the `microsoft/LCC_python` validation split, seed 20261207. Full contexts are not committed; the manifest with indices and SHA-256 is committed.
- 30/30 fetched; 0 blank targets, 0 multi-line targets, 0 missing final newlines.
- Manual verification: 3 docstring rows (3713, 5088, 9707; 9707 is a testcode example inside the IOStream class docstring); the other 27 rows are code; 3 whole-line copyable rows (2340, 3277, 5224).
- Automatic pre-check marked only 2 docstrings. Manual review added 9707, so the final count is 3; the reports were updated.
- The 30 human verdicts were filled by the user; the assistant produced the readable contexts, CSV template, row audit and note corrections (9707/1373/2066/2417), and did not treat the automatic pre-check as a human verdict.
- 1373 has the same assignment with different internal spacing, so `copyable=no`. 2066 distinguishes line 357 (assignment) from line 373 (the query). 2417 is recorded as "partial support: the comparison pattern is derivable, but the NINETH threshold is not uniquely determined".

### 3.2 Strict analyzer and coverage

- Strict Week-2 analyzer: **0/30** produce candidates; 9 SyntaxError, 8 IndentationError, 13 ValueError (imports, rebinding, no final `result`, restricted subset).
- Relaxed structural proxy: candidates for 23/30, but it is not a full static analyzer; 6 evidence rows never enter the candidate set.
- Lexical: candidates for 30/30.
- Prefix mode: query names come only from the last 64 Qwen tokens; the structural scope is also inferred from the prefix; gt is never read. With two fake gt strings on the same context, candidate lines and order are identical 30/30.
- The free local window is line-expanded: 64-139 line-billed tokens. Budgets 32/64/128/256 charge only additional remote tokens.

| Method | Unbounded evidence recall | 64-token sample hit | 64-token line recall | 256-token line recall |
|---|---:|---:|---:|---:|
| structural | 0.341 | 0.556 | 0.123 | 0.266 |
| lexical | 0.755 | 0.481 | 0.095 | 0.273 |

- Structural never has a candidate for 6/27 rows. Lexical has no missing-candidate rows, but ranking failures fall from 17 to 4 as the budget grows.
- Conclusion: the strict analyzer is limited first by syntax/subset support; lexical is limited by ranking/budget, not candidate generation.
- Three acceptance rows (lexical, 64 tokens): 2340 candidate yes and selected no; 3277 candidate yes and selected no; 5224 candidate no. With gt, all three are selected; 5224 is a candidate-generation failure the reranker cannot fix.

### 3.3 Reranker

- Training data are the internal split of the official LCC test split: 873 train, 201 val, 199 internal held-out; the 30 dev rows are regression only and are never used for training.
- Splits are formed after grouping by shared normalized 20-line shingles, preventing cross-split near-duplicates. The old 2,000-row scan (295 rows) has a manifest and restore script.
- Methods: lexical, nearest-first distance, learned (4 CPU features: tail identifier matches, distance, defines-matched-name, line token cost).

Internal held-out 199 rows:

| Method | Hit rate | Line recall |
|---|---:|---:|
| lexical | 0.116 | 0.081 |
| distance | **0.261** | **0.155** |
| learned | 0.161 | 0.135 |

Paired: learned vs lexical 21:12, p = 0.1628; learned vs distance 18:38, p = 0.0105; distance vs lexical 41:12, p = 0.0001.

Conclusion: **the learned reranker is not validated; nearest-first distance is the strongest reliable real-code baseline.** Cases such as 5224 remain candidate-generation failures.

## 4. Four-position equal-length frozen test (11,520 forwards)

### 4.1 Design

- 90 new base programs, seed base 20261208; each has 2 queries x 2 twins x 4 positions.
- Positions: window (actual 59), about 450 (449), about 1646 (1649), about 4051 (4049) tokens.
- Every base has exactly **4,300** actual prompt tokens in all four layouts; the definition line is moved by replacing different independent filler lines and always appears before first use.
- n and n-d naming; 1,440 rows x 4 modes = 5,760 forwards per naming; **11,520** total.
- Same frozen checkpoint and completion readout; modes: full, window=64, local_global=64:first:4, analyzer_union=64.

### 4.2 Acceptance

- 360 base/query/twin groups: token lengths equal 360, semantics equal 360, window fully direct 360, remote never direct 1080, analyzer spans/tokens equal 1440.
- Twins: one-digit difference 720, answers differ 720; 0 failures.
- The manifests and audits for n and d are committed.
- The generator uses compact assignments (`na=nd+1`) so that the whole definition is directly visible in the window; this is a documented design choice.

### 4.3 Main table (correct / 360)

n naming:

| Method | window 59 | 450 | 1646 | 4051 |
|---|---:|---:|---:|---:|
| full | 130 | 243 | 203 | 216 |
| window=64 | 174 | 39 | 39 | 39 |
| local_global=64:first:4 | 114 | 41 | 42 | 41 |
| analyzer_union=64 | 174 | 161 | 142 | 68 |

d naming:

| Method | window 59 | 450 | 1646 | 4051 |
|---|---:|---:|---:|---:|
| full | 332 | 236 | 235 | 291 |
| window=64 | 183 | 30 | 33 | 31 |
| local_global=64:first:4 | 299 | 41 | 41 | 41 |
| analyzer_union=64 | 149 | 44 | 61 | 51 |

### 4.4 Twin pairs both correct / 180

n naming:

| Method | window | 450 | 1646 | 4051 |
|---|---:|---:|---:|---:|
| full | 35 | 108 | 80 | 94 |
| window=64 | 63 | 0 | 0 | 0 |
| local_global | 36 | 0 | 0 | 1 |
| analyzer_union | 65 | 58 | 46 | 15 |

d naming:

| Method | window | 450 | 1646 | 4051 |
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

### 4.6 Findings

1. The window near-to-far drop is clear: n 48.3% to 10.8%, d 50.8% to 8.6%; far twin pairs are 0 for window (analyzer only n 15, d 5).
2. Full under n is not "stable near": 36.1% to 60.0%, near-far = -0.239, CI excludes zero. This is the main anomaly to explain.
3. Full under d is 92.2% near and 80.8% far, relatively stable. The n/d gap at full/near is +0.561, while at window/near it is only +0.025 (not significant).
4. analyzer_union at 4051 adds only +8.1pp (n) and +5.6pp (d), still far below full.
5. Twin-pair counts are the stricter test: far window has zero both-correct pairs, so "guessing one digit" cannot pass.

## 5. Engineering and reproducibility

Timeline:

- 12/5: created the week4 branch and directory; built the paired-data generator; ran the frozen baseline; found that uniform naming pushed full down to 21.1%; prepared the 12/5 project log (English, plain text, no file retained as requested).
- 12/6: x/y candidate-renaming diagnostic; n/d filler-prefix contrast; fixed n as the main baseline and d as parallel; prepared the 12/6 project log (English, plain text); fixed p-value scientific notation, metadata paths and audit notes.
- 12/7: O2 LoRA gold_union reached 360/360 and 180/180; window control, 4051 cutoff and label shuffle; analyzer_union audit 720/720; wrote O2 results and reproduction commands.
- 12/8: LCC 30-row sample, manual verification, strict analyzer 0/30, coverage analysis and reranker; four-layout generator, audit and frozen manifests; 11,520 forwards.
- 12/9: four-layout main/twin tables and cluster bootstrap; bilingual Week-4 summary.

Other fixes:

- The 4051 4-D mask materializes attention and OOMs; `--grad-checkpoint` fixes it.
- `n_code_tokens` previously included the prompt length and overcounted by 8; fixed and backfilled across 1,320 rows.
- Three split adapters were accidentally tracked; removed; only the main adapter remains (SHA-256 in the O2 docs).
- O2 seeds 1 and 2 give the same result; LoRA epoch 1 is selected.
- p-values were once rounded to 0.0000; changed to scientific notation, and the historical `week4_step1_tables.txt` is marked as a rounded snapshot.
- Three split adapters were once tracked (7,391,728 bytes each); commit 4e4b60b removed them and kept only the main adapter. The 4051 mask-swap doc command pointed at lora_gu_450 but the actual run used the joint three-distance lora_gu adapter; the docs were corrected.
- The label-shuffle control now records both correct-label training (450 118/120, 58/60) and shuffled-label training (19/120, 1/60); training metrics record the `label_shuffle` flag.
- The LCC CSV was once GBK with dates as 2026/12/8; changed to UTF-8 and ISO dates; 9707/1373/2066/2417 notes were corrected.
- LCC: the 30 full samples remain local; the manifest, readable-export script, manual verification and audit are tracked. The old 295-row exclusion set has a manifest and restore path for clean checkouts.
- Four-layout: generator, audit, frozen manifests, 11,520 forwards and the table script are all tracked; the window layouts use compact assignments so the whole definition is directly visible in the 64-token window.

## 6. Limitations and next steps

- **The O1 overlap generator, 50-item manual blind annotation, and the block-consistency >= 95% / overlap >= 80% targets were not completed**; Week 4 pivoted to O2/LCC/four-layout, so O1 remains a follow-up.
- The frozen gold_union 25/360 is a test-set fact; the initial full model under uniform naming is 21.1%, so the frozen model cannot reliably use the remote digit. LoRA's 360/360 is measured with gold or analyzer visibility and is not a deployment result.
- LCC strict analyzer is 0/30; structural is only a proxy; the learned reranker fails held-out validation; distance is the stronger baseline.
- The four-layout test has only 90 bases and one checkpoint; the n/full near anomaly needs a position/attention explanation before it becomes a claim.
- Priorities:
  1. Explain the n/full near anomaly (position, attention sink, filler density);
  2. annotate non-copy dependency evidence manually;
  3. separate copy-completion claims from real-dependency claims in the paper.

## 7. File index

- O2: [O2_Results_ZH.md](O2_Results_ZH.md), [O2_Results_EN.md](O2_Results_EN.md), [RESULTS.md](RESULTS.md), [LAB_SETUP_ZH.md](LAB_SETUP_ZH.md)
- LCC: [LCC_Sample_Manifest.json](LCC_Sample_Manifest.json), [LCC_Sample_Review_ZH.md](LCC_Sample_Review_ZH.md), [LCC_Sample_Verification_ZH.csv](LCC_Sample_Verification_ZH.csv), [LCC_Sample_Verification_EN.csv](LCC_Sample_Verification_EN.csv), [LCC_Verification_Audit.md](LCC_Verification_Audit.md), [LCC_Verification_Audit_EN.md](LCC_Verification_Audit_EN.md), [LCC_Coverage_Report.md](LCC_Coverage_Report.md), [LCC_Ranker_Report.md](LCC_Ranker_Report.md), [LCC_Ranker_2000_Manifest.json](LCC_Ranker_2000_Manifest.json)
- Four-layout: [LAYOUT_EXPERIMENT.md](LAYOUT_EXPERIMENT.md), [Layout_Test_Results.md](Layout_Test_Results.md), [Layout_Test_Results.json](Layout_Test_Results.json), [Layout_Test_Manifest_n.json](Layout_Test_Manifest_n.json), [Layout_Test_Manifest_d.json](Layout_Test_Manifest_d.json), [Layout_Test_Audit_n.json](Layout_Test_Audit_n.json), [Layout_Test_Audit_d.json](Layout_Test_Audit_d.json), [w4_layout.py](w4_layout.py), [w4_layout_audit.py](w4_layout_audit.py), [w4_layout_tables.py](w4_layout_tables.py)
- Adapter: `results/lora_gu/adapter` (local, weights not committed)
