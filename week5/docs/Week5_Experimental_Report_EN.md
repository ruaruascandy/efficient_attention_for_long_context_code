# Week 5 Experimental Report — Sparse Attention and Evidence Selection for Long-Context Code Completion

**Key finding.** With manually annotated evidence, both frozen models achieved mean negative log-likelihood (NLL) close to that of full attention on real code. The automatic selectors showed no consistent advantage over a contiguous block of recent tokens at a matched budget. The next experiment will test whether selecting related lines together makes better use of that budget than ranking lines individually.

## 1. Research questions

Can an automatic selector outperform a simple extension of the local context when both receive the same number of additional tokens? How much completion quality can the model retain if the relevant lines are known in advance? Does preserving access to the first four tokens of the sequence (First4) affect the outcome?

## 2. Experimental setup and methods

| Setting | Configuration |
| --- | --- |
| Models | Qwen2.5-Coder-3B-Instruct and Qwen2.5-Coder-7B-Instruct |
| Model weights | Both language models frozen, no LoRA adapters in these runs |
| Hardware and computation | NVIDIA RTX 4000 Ada Generation, BF16, PyTorch SDPA |
| Synthetic task | Two-hop dependency prediction, evaluated by item accuracy and consistency across variants of each program |
| Real code task | Single-line completion on LCC-Python with teacher forcing |
| Selection budget | The last 64 context tokens remain visible, with up to 64 or 128 additional remote tokens |
| Main measures | Mean NLL, perplexity, token accuracy, attention connectivity and elapsed time |

Full Attention gives each position access to its entire causal prefix. Sliding Window keeps only recent positions. Local–Global adds First4 to the sliding window.

Lexical V2 ranks lines by identifier matches. Distance selects the nearest lines from the same candidate pool. Learned uses a trained linear ranker. Recent Match and Random Match select a contiguous block of recent tokens and a random set of remote positions, respectively. Both match the number of additional tokens selected by Distance on each item. Oracle selects manually annotated evidence lines. Annotators could see the target, so Oracle serves as a diagnostic reference.

## 3. Evaluation corrections

- **Two-hop task.** The revised generator removed the algebraic shortcut caused by `p == r`. Varying two dependency values and the query produced eight variants of each base program.
- **Masks and budgets.** Token positions in the full context define the local and remote regions. The local prefix stays visible throughout scoring, so later target tokens retain access to the same local evidence. Overlapping positions count once.
- **Metrics.** We averaged NLL over target tokens within each item and then over items. Macro perplexity is `exp(mean_nll)`. Corpus perplexity is `exp(sum(nll_i × n_i) / sum(n_i))`, where `n_i` is the target length in tokens. We retained the arithmetic mean of item perplexities only for comparison with earlier runs.
- **Statistics.** All comparisons pair methods on the same items. Two-sided sign tests assess the balance of wins and losses, excluding ties. Reported p-values are unadjusted for multiple comparisons. The 95% confidence intervals for mean differences use 10,000 paired bootstrap resamples of items.

## 4. Synthetic two-hop dependency experiments

| Condition | 3B accuracy ↑ | 7B accuracy ↑ |
| --- | ---: | ---: |
| Clean · Full Attention | 213/720 (29.58%) | 114/720 (15.83%) |
| Cross N · Full Attention | 62/720 (8.61%) | 80/720 (11.11%) |
| Cross D · Full Attention | 61/720 (8.47%) | 64/720 (8.89%) |
| Cross N · Gold + First4 | 51/720 (7.08%) | 60/720 (8.33%) |
| Cross D · Gold + First4 | 54/720 (7.50%) | 35/720 (4.86%) |

Clean was a diagnostic check on the training split without distractors. No model weights were updated. Cross N and Cross D used the test split with two naming conventions for distractor variables. Each condition contained 90 base programs with eight variants each. Gold + First4 exposed the known dependency positions and the first four tokens.

Both models struggled even on Clean. With distractors, neither model answered all eight variants of any base program correctly under any tested mask. Increasing the model size to 7B or exposing the known dependencies produced no consistent improvement.

Clean and Cross used different splits, so their score difference cannot isolate the effect of distractors. The task also depends on the models’ ability to perform the underlying reasoning. We will retain it as a diagnostic and use real code completion as the primary evaluation of evidence selection.

## 5. LCC dataset expansion

We sampled 500 candidates from the LCC-Python validation split. Filtering and deduplication yielded 270 additional items. Together with the original 30, these formed an evaluation set of 300 items.

| Subset | Items | Purpose |
| --- | ---: | --- |
| Dev30 | 30 | Development, debugging and protocol checks |
| Oracle70 | 70 | Evaluation against manually annotated evidence |
| Test200 | 200 | Baseline comparisons without evidence annotations |

The Oracle70 annotations underwent AI-assisted review. Strong and Partial indicate how fully the evidence supports the target. Copy marks a target line that can be copied directly from the context. Docstring marks a target inside a documentation string.

| Evidence category | Samples | Share |
| --- | ---: | ---: |
| Strong | 16 | 22.86% |
| Partial | 36 | 51.43% |
| Copy | 16 | 22.86% |
| Docstring | 2 | 2.86% |

The expanded runs produced **15,940 item-level records**. Each model ran 31 conditions on Oracle70 and 29 on Test200, which omitted the two Oracle budgets. The audit found no overlapping indices, contexts, targets or contiguous 20-line fragments across the three subsets. Recalculation from the item-level records agreed with all 616 summary rows and 9,182 paired comparisons.

## 6. Real-world code completion results

Lower mean NLL is better. During scoring the model sees the correct preceding tokens within the target line, so these results measure token prediction under teacher forcing. Unless specified otherwise, automatic selectors use a cap of 128 remote tokens and preserve First4. Numbers after Sliding Window and Local–Global refer to window width.

### 6.1 The contiguous baseline on Test200

| Method on Test200 | 3B mean NLL ↓ | 7B mean NLL ↓ |
| --- | ---: | ---: |
| Full Attention | 1.1015 | 1.1032 |
| Sliding Window 64 | 2.3275 | 2.5013 |
| Sliding Window 192 | 1.8519 | 1.8674 |
| Local–Global 64 | 1.7367 | 1.7009 |
| Local–Global 192 | 1.4600 | 1.4398 |
| Lexical V2 | 1.5488 | 1.5150 |
| Learned | 1.4893 | 1.4763 |
| Distance | 1.4490 | 1.4389 |
| **Recent Match** | **1.4283** | **1.4289** |

Recent Match achieved the lowest mean NLL among the listed sparse methods on both models. The table below subtracts Distance NLL from Recent Match NLL. Negative differences favour Recent Match.

| Model | Mean NLL difference | 95% confidence interval | Recent wins / losses / ties | Two-sided p |
| --- | ---: | ---: | ---: | ---: |
| 3B | −0.0207 | [−0.0718, 0.0292] | 96 / 101 / 3 | 0.7757 |
| 7B | −0.0100 | [−0.0550, 0.0341] | 93 / 104 / 3 | 0.4763 |

Both intervals include zero. The data do not establish a consistent advantage for either method. Access to more nearby code may explain part of the earlier gain from Distance over a short window. Recent Match should remain a primary baseline in Week 6.

### 6.2 Manually annotated evidence on Oracle70

| Method on Oracle70 | 3B mean NLL ↓ | 7B mean NLL ↓ |
| --- | ---: | ---: |
| Full Attention | 1.0919 | 1.0746 |
| Local–Global 64 | 1.8079 | 1.7347 |
| Learned 128 | 1.5475 | 1.5127 |
| Distance 128 | 1.4904 | 1.4310 |
| Recent Match 128 | 1.4410 | 1.4000 |
| Oracle 64 | 1.1058 | 1.0698 |
| **Oracle 128** | **1.0493** | **1.0263** |

Oracle 128 used an average of 63.11 additional remote tokens per item. Summed across the 70 items, it used **3.70%** of the attention connections in Full. On the same items, Recent Match used 125.23 additional tokens on average and 3.03% of the connections in Full. A position farther back in the sequence can be visible to more subsequent positions, so selecting fewer tokens can still create more connections.

Removing 16 Copy items and two Docstring items left 52 non-copy code targets. This subset tests whether the Oracle advantage persists when the target line cannot be copied directly.

| Non-copy code (52 items) | 3B mean NLL ↓ | 7B mean NLL ↓ |
| --- | ---: | ---: |
| Full Attention | 1.1291 | 1.1095 |
| Learned 128 | 1.5794 | 1.5586 |
| Distance 128 | 1.5343 | 1.4914 |
| Recent Match 128 | 1.5257 | 1.4852 |
| Oracle 128 | 1.1114 | 1.0811 |

Against Recent Match, Oracle 128 recorded 42 wins and 10 losses on 3B (p ≈ 0.000009) and 38 wins and 14 losses on 7B (p ≈ 0.001195). Against Full, Oracle recorded 32 wins and 20 losses on each model (p = 0.1263). Its mean NLL was close to Full on this subset. The results establish neither equivalence nor consistent superiority over Full.

### 6.3 Preserving the first four tokens

On Test200 we kept the remote positions selected by Distance 128 fixed and varied only access to First4.

| Model | Without First4 | With First4 | Relative NLL reduction | Items improved |
| --- | ---: | ---: | ---: | ---: |
| 3B | 1.7925 | 1.4490 | 19.2% | 161/200 |
| 7B | 1.8635 | 1.4389 | 22.8% | 178/200 |

Preserving First4 improved completion quality on both models. Keeping this setting fixed in later comparisons will help separate its contribution from the effect of evidence selection. Explaining the attention sink mechanism would require attention-weight analysis or controls that preserve other positions.

## 7. Evidence retrieval and completion quality

For the 52 non-copy code targets, the hit rate is the fraction of items where a selector retrieved at least one annotated line. For coverage, we measured the fraction of remote token positions selected by Oracle 128 that the automatic method also selected on each item, then averaged those fractions.

| Method | At least one line hit | Hit rate | Mean coverage of Oracle remote tokens |
| --- | ---: | ---: | ---: |
| Distance | 32/52 | 61.54% | 23.71% |
| Lexical V2 | 34/52 | 65.38% | 23.22% |
| Learned | 40/52 | 76.92% | 22.82% |

Learned retrieved at least one evidence line on 40 items, yet it covered only 22.82% of Oracle’s remote positions on average and had higher mean NLL than Distance. The ranker was trained primarily on copyable targets, which may favour individual matching lines. The current results cannot distinguish missing candidates, ranking errors and incomplete evidence as explanations for the performance gap.

**Example 2869.** The target was `for title in titles[section]:`. Lines 287–293 define the fields for each section, lines 300–302 identify the active section, and lines 346–347 enter the relevant branch. Learned selected 124 remote tokens but covered only 6 of the 126 positions selected by Oracle. On 7B, NLL was 6.1294 for Learned, 1.8257 for Oracle and 1.7554 for Full. This example provides a concrete test case for joint selection.

## 8. Computational cost and limitations

| Method on Test200 | Total connections as a share of Full | 3B seconds/item | 7B seconds/item |
| --- | ---: | ---: | ---: |
| Full Attention | 100% | 0.3975 | 0.7530 |
| Recent Match 128 | 3.92% | 0.3963 | 0.7518 |
| Distance 128 | 4.30% | 0.3964 | 0.7517 |
| Learned 128 | 4.97% | 0.3963 | 0.7519 |

Each connection ratio uses the totals across the subset. The current implementation controls visibility through a four-dimensional attention mask. Timing starts after candidate selection and mask construction. The recorded times were similar across methods. The experiments demonstrate lower logical connectivity, with no evidence yet of an end-to-end speedup.

Only 22 Test200 items had contexts of at least 4,096 tokens, leaving substantial uncertainty about longer contexts. If Test200 informs Week 6 design choices, the final evaluation should use a separate holdout stratified by context length and deduplicated against previously used data.

## 9. Conclusions and Week 6 plan

Week 5 established two reference points. Recent Match measures what a simple extension of nearby context can achieve. Oracle measures how well the model can use targeted evidence. The gap between them persisted after excluding directly copyable targets. The next question is whether an automatic selector can narrow this gap by modelling dependencies between lines.

1. Extract variable definitions, argument passing, return-value sources and control conditions from the visible prefix to construct candidate evidence groups.
2. Measure how much annotated evidence is available in the candidate pool before ranking to separate retrieval failures from ranking errors.
3. Compare individual line selection with joint group selection using the same candidate pool, structural information, First4 setting and token budget. Charge overlapping positions only once.
4. Retain Recent Match, Distance and Full as baselines. Report NLL, evidence coverage, total connections and end-to-end time including selection and mask construction.

## 10. Experimental records

- [Corrected two-hop and Dev30 results (aa94ca9)](https://github.com/ruaruascandy/efficient_attention_for_long_context_code/tree/aa94ca9d5b9d9da149ac7007aa5b134dabeed813/week5/results/revision_20261216_215803)
- [Oracle70 and Test200 results (355a746)](https://github.com/ruaruascandy/efficient_attention_for_long_context_code/tree/355a7463f0bdaf25dc4c5ee052cf66a4c125ca5d/week5/results/expand_20261218_202344)
- [Run manifest](https://github.com/ruaruascandy/efficient_attention_for_long_context_code/blob/355a7463f0bdaf25dc4c5ee052cf66a4c125ca5d/week5/results/expand_20261218_202344/run_manifest.json)
- [Split and annotation audit](https://github.com/ruaruascandy/efficient_attention_for_long_context_code/blob/355a7463f0bdaf25dc4c5ee052cf66a4c125ca5d/week5/results/expand_20261218_202344/audit_report.json)
- [English annotations](https://github.com/ruaruascandy/efficient_attention_for_long_context_code/blob/355a7463f0bdaf25dc4c5ee052cf66a4c125ca5d/week5/annotations/lcc/LCC_Oracle70_Annotations_EN.csv)
- [Evaluation script](https://github.com/ruaruascandy/efficient_attention_for_long_context_code/blob/355a7463f0bdaf25dc4c5ee052cf66a4c125ca5d/week5/w5_lcc_eval_v2.py)
- [Aggregation script](https://github.com/ruaruascandy/efficient_attention_for_long_context_code/blob/355a7463f0bdaf25dc4c5ee052cf66a4c125ca5d/week5/w5_reaggregate.py)
