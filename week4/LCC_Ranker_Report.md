# LCC ranker: lexical vs distance vs learned

Frozen prefix-only lexical pool; main remote budget 64 tokens; free local window is line-expanded (64-92 line-billed tokens, same for all methods).

Train rows: 234; val: 30; test: 31; dev: 27.

## Dev set at the main budget (64)

| method | hit rate | line recall | mean cost |
|---|---:|---:|---:|
| lexical | 0.444 | 0.083 | 63.4 |
| distance | 0.222 | 0.040 | 63.4 |
| learned | 0.630 | 0.167 | 63.4 |

Learned vs lexical at 64 (hit, then line recall): win 13, loss 5, tie 9.

## Supplementary budgets (dev)

| budget | method | hit rate | line recall | mean cost |
|---:|---|---:|---:|---:|
| 32 | lexical | 0.333 | 0.059 | 31.5 |
| 32 | distance | 0.185 | 0.034 | 31.6 |
| 32 | learned | 0.407 | 0.098 | 31.4 |
| 64 | lexical | 0.444 | 0.083 | 63.4 |
| 64 | distance | 0.222 | 0.040 | 63.4 |
| 64 | learned | 0.630 | 0.167 | 63.4 |
| 128 | lexical | 0.519 | 0.147 | 127.4 |
| 128 | distance | 0.259 | 0.065 | 127.1 |
| 128 | learned | 0.741 | 0.233 | 127.2 |
| 256 | lexical | 0.778 | 0.258 | 255.5 |
| 256 | distance | 0.370 | 0.086 | 255.2 |
| 256 | learned | 0.852 | 0.364 | 255.4 |

## Internal held-out set (31 rows from LCC test split)

| method | hit rate | line recall | mean cost |
|---|---:|---:|---:|
| lexical | 0.129 | 0.108 | 63.3 |
| distance | 0.000 | 0.000 | 63.2 |
| learned | 0.194 | 0.123 | 63.1 |

## Reading the internal held-out set

At 64 tokens the internal held-out set has 31 rows: lexical hits 4, learned hits 6; exact McNemar
p = 0.6875. The dev hit-only paired count is 8 wins / 3 losses / 16 ties (p = 0.2266);
the 13/5/9 line above is based on hit then line recall. This pilot therefore does not
establish a reliable learned-ranker gain.

## Acceptance-style rows (dev)

| index | acceptable | candidate coverage | lexical 64 | distance 64 | learned 64 |
|---:|---|---|---:|---:|---:|
| 2340 | [391, 498] | True | False | False | False |
| 3277 | [793] | True | False | False | True |
| 5224 | [368] | False | False | False | False |

## Notes

- The 30 validation samples are development/regression data; they are not used for training.
- Training rows are automatic copyable cases from the LCC test split; the split uses the hash of the first 40 lines, not a near-duplicate grouping.
- Manual audit found two cross-split near-duplicates: train 8895 / test 9023 share 66 normalized lines; train 8258 / val 9092 share 65.
- The 31 internal held-out rows were filtered for a remote whole-line copy, a positive in the lexical pool, and at least one negative; every row has a correct candidate that fits 64 tokens, the most expensive requires 28.
- The internal held-out set is small; a +2/31 hit difference is not a reliable ranking gain.
- Features are computable before completion: tail identifier matches, definition-of-match, distance, line token cost.
- The local window is free but line-expanded; the 64-92 token figure is a line-billing convention, not a token-exact window.
- This is a small pilot; use the held-out test split as the primary check, not the dev wins/losses.
