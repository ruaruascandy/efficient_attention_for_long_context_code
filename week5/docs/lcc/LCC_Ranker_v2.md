# LCC v2 ranker: exact lexical pool + separate intercept

Data: `week5/results/lcc_rank_data_w5`; command: `python w5_ranker.py --data results/lcc_rank_data_w5 --dep-manifest manifests/lcc/W5_Dependency_Benchmark_Dev.json --dep-sample ../week4/results/lcc_sample_30/sample.jsonl --out results/lcc_ranker_w5.json --report docs/lcc/LCC_Ranker_v2.md`.

Features: exact identifier matches, definition-of-match, normalised distance, line token cost; bias is a separate, unpenalised scalar (Week-4's constant feature column bug is fixed).

Train rows: 787; val: 182; test: 199; reviewed dev: 27; dependency benchmark: 24.


## Re-test held-out (reused Week-4 internal test split; pool misses included)

Pool coverage: 0.899 (179/199).

| method | hit rate | line recall | mean cost |
|---|---:|---:|---:|
| lexical | 0.116 | 0.081 | 63.4 |
| lexical_v2 | 0.085 | 0.065 | 62.9 |
| distance | 0.296 | 0.186 | 63.0 |
| learned | 0.176 | 0.135 | 62.6 |

## Reviewed dev (30-row sheet, remote evidence rows)

Pool coverage: 0.963 (26/27).

| method | hit rate | line recall | mean cost |
|---|---:|---:|---:|
| lexical | 0.444 | 0.083 | 63.3 |
| lexical_v2 | 0.444 | 0.109 | 62.9 |
| distance | 0.519 | 0.183 | 62.9 |
| learned | 0.704 | 0.186 | 62.3 |

## Non-copy dependency benchmark

Pool coverage: 1.000 (24/24).

| method | hit rate | line recall | mean cost |
|---|---:|---:|---:|
| lexical | 0.500 | 0.093 | 63.2 |
| lexical_v2 | 0.500 | 0.123 | 62.8 |
| distance | 0.542 | 0.165 | 63.0 |
| learned | 0.750 | 0.167 | 62.5 |

## Supplementary budgets (internal held-out test)

| budget | method | hit rate | line recall | mean cost |
|---:|---|---:|---:|---:|
| 32 | lexical | 0.060 | 0.042 | 31.3 |
| 32 | lexical_v2 | 0.050 | 0.044 | 31.0 |
| 32 | distance | 0.181 | 0.110 | 30.9 |
| 32 | learned | 0.101 | 0.061 | 30.7 |
| 64 | lexical | 0.116 | 0.081 | 63.4 |
| 64 | lexical_v2 | 0.085 | 0.065 | 62.9 |
| 64 | distance | 0.296 | 0.186 | 63.0 |
| 64 | learned | 0.176 | 0.135 | 62.6 |
| 128 | lexical | 0.221 | 0.186 | 127.1 |
| 128 | lexical_v2 | 0.206 | 0.183 | 126.7 |
| 128 | distance | 0.447 | 0.318 | 126.3 |
| 128 | learned | 0.286 | 0.251 | 126.3 |
| 256 | lexical | 0.347 | 0.321 | 255.2 |
| 256 | lexical_v2 | 0.362 | 0.336 | 252.7 |
| 256 | distance | 0.608 | 0.492 | 252.7 |
| 256 | learned | 0.558 | 0.510 | 252.0 |

## Paired sample-hit comparisons at 64

| split | comparison | wins | losses | ties | exact p |
|---|---|---:|---:|---:|---:|
| train | learned vs lexical_v2 | 133 | 29 | 625 | 4.07e-17 |
| train | learned vs distance | 98 | 130 | 559 | 0.03984 |
| train | distance vs lexical_v2 | 197 | 61 | 529 | 6.959e-18 |
| train | lexical_v2 vs legacy lexical | 43 | 28 | 716 | 0.09592 |
| val | learned vs lexical_v2 | 31 | 13 | 138 | 0.00956 |
| val | learned vs distance | 13 | 31 | 138 | 0.00956 |
| val | distance vs lexical_v2 | 49 | 13 | 120 | 4.818e-06 |
| val | lexical_v2 vs legacy lexical | 10 | 14 | 158 | 0.5413 |
| test | learned vs lexical_v2 | 25 | 7 | 167 | 0.002102 |
| test | learned vs distance | 19 | 43 | 137 | 0.003156 |
| test | distance vs lexical_v2 | 50 | 8 | 141 | 1.57e-08 |
| test | lexical_v2 vs legacy lexical | 5 | 11 | 183 | 0.2101 |
| dev | learned vs lexical_v2 | 9 | 2 | 16 | 0.06543 |
| dev | learned vs distance | 6 | 1 | 20 | 0.125 |
| dev | distance vs lexical_v2 | 4 | 2 | 21 | 0.6875 |
| dev | lexical_v2 vs legacy lexical | 4 | 4 | 19 | 1 |
| dep | learned vs lexical_v2 | 8 | 2 | 14 | 0.1094 |
| dep | learned vs distance | 6 | 1 | 17 | 0.125 |
| dep | distance vs lexical_v2 | 3 | 2 | 19 | 1 |
| dep | lexical_v2 vs legacy lexical | 4 | 4 | 16 | 1 |

## Notes

- Training/validation rows are kept only when the Week-5 pool has at least one positive and one negative candidate; the test split keeps every Week-4 test row, including rows whose correct evidence does not enter the pool (they remain misses in the denominator).
- Week 5 reuses the already-observed Week-4 row split; test numbers are a re-test/diagnostic comparison, not a new independent test set.
- The 30 reviewed rows are development/regression data, never training data.
- `lexical` is the Week-4 substring-matching baseline and is retained for comparison; `lexical_v2` is the exact-identifier pool used by the learned ranker.
- Budgets charge actual token positions from the full-context tokenization; selected line token positions are never allowed to exceed the declared budget.
- The dependency benchmark contains reviewed non-copy rows and is used only for evaluation.
