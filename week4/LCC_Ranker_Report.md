# LCC ranker: lexical vs distance vs learned

Frozen prefix-only lexical pool; main remote budget 64 tokens; free local window is line-expanded (64-92 line-billed tokens, same for all methods).

Train rows: 234; val: 30; test: 31; dev: 27.

## Dev set at the main budget (64)

| method | hit rate | line recall | mean cost |
|---|---:|---:|---:|
| lexical | 0.444 | 0.083 | 63.4 |
| distance | 0.444 | 0.173 | 63.3 |
| learned | 0.630 | 0.167 | 63.4 |

Learned vs lexical at 64 (hit, then line recall): win 13, loss 5, tie 9.

## Supplementary budgets (dev)

| budget | method | hit rate | line recall | mean cost |
|---:|---|---:|---:|---:|
| 32 | lexical | 0.333 | 0.059 | 31.5 |
| 32 | distance | 0.407 | 0.084 | 31.4 |
| 32 | learned | 0.407 | 0.098 | 31.4 |
| 64 | lexical | 0.444 | 0.083 | 63.4 |
| 64 | distance | 0.444 | 0.173 | 63.3 |
| 64 | learned | 0.630 | 0.167 | 63.4 |
| 128 | lexical | 0.519 | 0.147 | 127.4 |
| 128 | distance | 0.519 | 0.216 | 127.4 |
| 128 | learned | 0.741 | 0.233 | 127.2 |
| 256 | lexical | 0.778 | 0.258 | 255.5 |
| 256 | distance | 0.704 | 0.346 | 255.0 |
| 256 | learned | 0.852 | 0.364 | 255.4 |

## Internal held-out set (31 rows from LCC test split)

| method | hit rate | line recall | mean cost |
|---|---:|---:|---:|
| lexical | 0.129 | 0.108 | 63.3 |
| distance | 0.323 | 0.162 | 63.1 |
| learned | 0.194 | 0.123 | 63.1 |

Correct candidate fits 64 tokens: 31/31; largest minimum cost: 28.

## Paired sample-hit comparisons at 64

| split | comparison | wins | losses | ties | exact p |
|---|---|---:|---:|---:|---:|
| dev | learned vs lexical | 8 | 3 | 16 | 0.2266 |
| dev | learned vs distance | 7 | 2 | 18 | 0.1797 |
| dev | distance vs lexical | 3 | 3 | 21 | 1.0000 |
| test | learned vs lexical | 4 | 2 | 25 | 0.6875 |
| test | learned vs distance | 2 | 6 | 23 | 0.2891 |
| test | distance vs lexical | 7 | 1 | 23 | 0.0703 |

## Internal validation disagreements at 64

Selected lines are shown as line number @ distance; lower distance is nearer completion.

| index | acceptable | distance selected | learned selected | distance rank | learned rank |
|---:|---|---|---|---:|---:|
| 7869 | [571, 556, 541] | 576@0.017; 575@0.019; 574@0.021; 573@0.022; 571@0.026; 570@0.027; 505@0.138 | 570@0.027; 555@0.053; 540@0.079; 511@0.128; 501@0.145 | 5 | 30 |
| 8246 | [320] | 321@0.039; 320@0.042; 318@0.048; 317@0.051; 315@0.057; 314@0.06; 313@0.063 | 126@0.625; 190@0.432; 314@0.06; 321@0.039; 293@0.123; 275@0.177 | 2 | 22 |
| 8257 | [479] | 490@0.022; 489@0.024; 487@0.028; 483@0.036; 481@0.04; 475@0.052; 444@0.114 | 479@0.044; 455@0.092; 411@0.18; 405@0.192; 473@0.056 | 6 | 1 |
| 8549 | [747, 332, 336, 692, 150, 765, 704] | 768@0.008; 767@0.009; 766@0.01; 765@0.012; 749@0.032 | 768@0.008; 764@0.013; 760@0.018; 758@0.021; 668@0.137 | 4 | 52 |
| 8683 | [2104] | 2117@0.004; 2116@0.005; 2115@0.005; 2114@0.006; 2112@0.007 | 2115@0.005; 2097@0.014; 2102@0.011; 2104@0.01; 2100@0.012; 2061@0.031; 2054@0.034 | 12 | 5 |
| 8730 | [232, 248] | 260@0.037; 258@0.045; 256@0.052; 255@0.056; 254@0.059; 253@0.063; 251@0.071; 244@0.097 | 221@0.182; 207@0.234; 248@0.082; 232@0.141; 260@0.037 | 9 | 3 |
| 9092 | [169, 269] | 346@0.052; 345@0.055; 342@0.063; 333@0.088; 331@0.093; 321@0.121; 266@0.272 | 267@0.269; 263@0.28; 269@0.264; 265@0.275; 167@0.544; 163@0.555 | 45 | 3 |
| 9626 | [106, 271, 144, 240, 308, 183] | 335@0.054; 331@0.065; 329@0.071; 309@0.127; 308@0.13; 307@0.133 | 236@0.334; 232@0.346; 234@0.34; 101@0.717; 97@0.728; 78@0.782; 72@0.799; 53@0.853; 50@0.861; 309@0.127; 237@0.331 | 5 | 19 |
| 9817 | [345, 371, 363] | 385@0.008; 381@0.018; 380@0.021; 371@0.044 | 369@0.049; 361@0.07; 87@0.778; 39@0.902 | 7 | 33 |

## Acceptance-style rows (dev)

| index | acceptable | candidate coverage | lexical 64 | distance 64 | learned 64 |
|---:|---|---|---:|---:|---:|
| 2340 | [391, 498] | True | False | False | False |
| 3277 | [793] | True | False | True | True |
| 5224 | [368] | False | False | False | False |

## Notes

- The 30 validation samples are development/regression data; they are not used for training.
- Training rows are automatic copyable cases from the LCC test split; the split uses the hash of the first 40 lines, not a near-duplicate grouping.
- The 2,000-row audit is in LCC_Ranker_2000_Audit.md; it records the cross-split examples.
- Internal held-out rows were filtered for a remote whole-line copy, a positive in the lexical pool, and at least one negative; the fit count above is computed on the current rows.
- Features are computable before completion: tail identifier matches, definition-of-match, distance, line token cost.
- The local window is free but line-expanded; the 64-92 token figure is a line-billing convention, not a token-exact window.
- This is a small pilot; use the internal held-out set as the primary check, not the dev wins/losses.
