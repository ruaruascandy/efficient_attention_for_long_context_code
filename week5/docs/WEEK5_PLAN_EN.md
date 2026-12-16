# Week 5 experimental plan

**Status (2026-12-16):** the original protocol results are committed; the corrected v2 programs are written and CPU-validated, but **no new v2 LLM inference or training has been run yet**.

**Correction (2026-12-16):** the results at commit `088a986` are retained as pre-correction diagnostics. The measurement errors identified in external review (PPL averaging, two-hop answer cancellation, line-vs-position visibility/budget, missing controls) are addressed by `w5_hard_v2.py`, `w5_lcc_eval_v2.py`, `w5_reaggregate.py`, and the updated shared modules. New experiments must use the v2 entrypoints and the [correction guide](WEEK5_EXPERIMENT_CORRECTION_GUIDE_ZH.md); the rest of this file documents the original plan/history.

This plan follows the three recommended next steps at the end of the [Week 4 summary](../../week4/docs/summary/WEEK4_WORK_SUMMARY_EN.md):

1. end-to-end LCC evaluation of `analyzer_fwd_first4`-style masks on real long-context Python;
2. stricter real-code candidate generation/ranking, including a non-copy dependency benchmark;
3. cross-task / cross-model validation of the sink + forward-sparse-edge finding on harder non-saturated tasks.

**Scope note:** these experiments are retained as a deeper study of the Week-4 findings. The query-driven learned joint/group selector with shared evidence-cost deduplication is not implemented here; it remains the core Week-6 work. In the Week-5 two-hop task, query A/B switch only the local branch and require the same two remote definitions, so this task does not test query-driven selection of different remote evidence groups.

## Shared conventions

- **Evidence masks** keep a causal sliding window of 64 keys per row, optionally make the first four prompt tokens bidirectional attention sinks, and optionally make selected evidence tokens visible to every later token (`fwd`). Evidence tokens may also be made bidirectional (`back`); this is the Week-4 grid construction.
- **Selection is prefix-only.** It never reads `gt`; the human annotations are used only to describe/evaluate evidence and to tag copyable rows.
- **Budget accounting:** the free local window used to exclude candidates is line-expanded from 64 Qwen tokens (Week-4 convention), while the remote token budget charges the union of actual token positions in the full-context tokenization. Selected evidence tokens therefore never exceed the declared budget; the attention mask itself is a token-exact 64-token window.
- **No inference result exists in this branch yet.** Result directories are created only by the scripts when they are run.

## A. End-to-end LCC mask evaluation

Program: `week5/w5_lcc_eval.py` (uses `w5_candidates.py`, `w5_masks.py`, `w5_model.py`).

### Data and prompt
- Input is the reviewed LCC-Python validation sample (`week4/results/lcc_sample_30/sample.jsonl`; 30 rows, 27 with remote evidence, 3 copyable / 24 dependency rows). The sample context is local and is not committed; the runbook shows how to regenerate it.
- The model sees the raw code-completion prefix `context`; the target is `gt`. `context` and `gt` are tokenized separately and checked against a single `context + gt` encoding; a boundary mismatch skips the row.
- Rows longer than `--max-tokens` (default 12,288) are skipped and logged.

### Selection methods
| name | pool / rule |
|---|---|
| `lexical` | Week-4 substring-matching baseline |
| `lexical_v2` | exact identifier set matching (new) |
| `distance` | nearest-first over the v2 pool |
| `learned` | v2 linear ranker produced by `w5_ranker.py` |

### Evaluation conditions
- Baselines: `full`, `window=64`, `local_global=64:first:4`.
- Selected masks: `selected_fwd_first4` (LCC counterpart of Week-4 `analyzer_fwd_first4`: window + first-4 sinks + forward selected remote line tokens), `selected_fwd` (same without sinks), and optionally `selected_back_first4` / `selected_back`.
- Each selected condition records the method, budget, variant, selected line numbers, selected token count and token cost.

### Metrics
- Primary: teacher-forced NLL / perplexity of the true target line, target-token top-1 accuracy, and teacher-forced exact-line accuracy (all target tokens predicted correctly in one forward pass).
- Optional with `--score generate|both`: greedy next-line exact match and edit similarity.
- Outputs: `per_item.csv`, `summary.csv`, `metrics.json` (including per-condition aggregates and paired NLL comparisons versus `full`).

### Controls and boundaries
- Baselines use the same prompts/items; paired NLL comparisons are per row.
- The copyable/dependency flag is recorded for separate reporting, but copyable rows are not removed from the overall evaluation.
- The free local window is line-expanded for candidate exclusion while the remote budget uses full-context token positions; state this convention in the write-up.

## B. Real-code selectors and non-copy dependency benchmark

Programs: `week5/w5_candidates.py`, `w5_rank_data.py`, `w5_ranker.py`, `w5_dep_bench.py`.

### Candidate generation (v2)
- Identifier matching uses whole identifier sets (`[A-Za-z_]\w*`) instead of substring tests; e.g. `alpha` no longer matches `alphabet`.
- The lexical v2 baseline orders lines by number of distinct matched identifiers, definition-of-match, occurrence count, and distance to the completion point.
- Week 4's substring pool remains available as `lexical` for direct comparison.

### Linear ranker
- Features: exact match count, whether the line defines a matched name, normalised distance to the completion point, and line token cost.
- The intercept is a separate scalar bias, not a constant feature column inside the standardised matrix. This fixes Week 4's constant-column/intercept bug. Bias is not L2-penalised and receives its own gradient.
- Training data: `w5_rank_data.py` **reuses the Week-4 split** (873 train / 201 val / 199 test) and rebuilds the exact-identifier candidate pool on those same rows. Train/validation keep only rows whose Week-5 pool has at least one positive and one negative candidate; the test split keeps all 199 source rows, including pool misses, which remain in the final denominator. No new LCC scan is performed; because this split was already observed in Week 4, Week-5 test numbers are a re-test/diagnostic comparison.
- Output JSON contains the fitted model (`features`, `mean`, `std`, `w`, `b`) so `w5_lcc_eval.py` can load it with `--ranker`.

### Non-copy dependency benchmark
- `w5_dep_bench.py build` converts human-reviewed rows into a manifest (`context_sha256`, `gt_sha256`, line-level evidence, local/remote lines, reviewer/date, pool statistics). Contexts are not placed in the committed manifest; evaluation joins it with a local `sample.jsonl`.
- `w5_dep_bench.py sample` produces a fixed-seed blind annotation worksheet from the LCC validation/test split for extending the benchmark.
- `w5_dep_bench.py audit` verifies hashes, non-copy status, line ranges, annotations, and at least one remote evidence line.
- Evaluation is reported separately from the copyable held-out split. No claim that the Week-4 learned ranker improves the dependency benchmark is made until the run is complete.

### Metrics
- Pool coverage, hit rate, line recall, and mean selected cost at budgets 32/64/128/256 (main 64).
- Paired hit comparisons at 64 (learned vs lexical_v2, learned vs distance, distance vs lexical_v2, lexical_v2 vs legacy lexical).
- Reports: `LCC_Ranker_v2.md` and JSON with per-budget summaries.

## C. Cross-task / cross-model validation

Programs: `week5/w5_hard.py`, `w5_cross_eval.py`, `w5_analyze.py`, `w5_masks.py`.

### Harder non-saturated task
`w5_hard.py` generates a two-hop, query-switched task:

```python
n<...> = d                    # remote definition A
... fillers ...
n<...> = n<...> + p           # remote definition B (second hop)
... fillers ...
n<...> = n<...> + q           # local chain A
n<...> = n<...> - r           # local chain B
result = n<...>               # query A or query B
```

- The two remote definitions are both required; the local query switches between two chains.
- Twin programs differ in exactly one digit of definition A and have different answers. The Week-1 interpreter re-checks every answer label.
- Distances are measured in Qwen tokens from the readout to the nearest remote evidence (definition B); the far-evidence gap is recorded separately.
- Uniform (`n`) and filler-marked (`d`) naming are both generated, mirroring the Week-4 naming contrast.
- The generator also validates equal token lengths across the four instances of a base program and base-level split integrity.
- **Limitation:** query A and query B switch between two local chains but require exactly the same two remote definitions; the task tests multi-hop remote evidence and sink geometry, not query-conditioned remote group selection. That distinction is left to Week 6.

### Mask conditions
- Baselines: `full`, `window=64`, `local_global=64:first:4`.
- Evidence sources: `gold` (gold spans), `analyzer` (deepest dependency-cone leaves, Week-4 analyzer semantics) and `cone` (all dependency-cone node spans, including intermediate remote definitions).
- Directions: `fwd` or `back`; optional `_first4` sinks; optional `random_fwd[_first4]=W:COUNT` controls.
- Week-4 paired data and Week-3 needle data can also be passed as generic JSONL; `hops`, `position`, `distance_target` and `target_tokens` are kept as separate summary groups.

### Models and metrics
- Any Hugging Face causal LM can be loaded with `AutoModelForCausalLM`; the tokenizer can be the model's own or the bundled Qwen tokenizer (`--tokenizer ../week3/_ref/tokenizer` for Qwen). A PEFT adapter can be supplied with `--adapter`.
- The readout is the same 10-way digit readout used in Weeks 3/4. Single accuracy, twin-pair accuracy, Wilson intervals, paired comparisons against `full`, and sink-versus-no-sink comparisons are written to CSV/JSON.
- This is meant to test the sink + forward-edge finding on tasks where full attention is not at ceiling and on additional model families, not to replace the Week-4 3B validation.

## Validation without model inference
```bash
cd week5
python -m unittest -v test_week5
```
The test suite covers candidate matching, mask causality/sinks/forward edges, task-generator invariants and the benchmark builder; it loads neither model weights nor trains anything.

See the [lab runbook](runbooks/LAB_SETUP_ZH.md) for the planned GPU/CPU commands.
