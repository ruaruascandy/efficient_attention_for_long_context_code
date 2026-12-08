# LCC coverage: strict analyzer vs structural vs lexical

30 fixed validation samples (seed 20261207); 27 have manual evidence lines (the 3 docstring targets have none and are kept in the analysis counts, not in coverage).

## Analysis / candidate generation

| method | analyzed / candidate | count | unbounded evidence recall (27 with evidence) |
|---|---|---:|---:|
| strict week2 analyzer | success | 0/30 | - |
| relaxed structural | non-empty candidates | 30/30 | 0.309 |
| lexical | non-empty candidates | 30/30 | 0.499 |

Unbounded recall is measured on the candidate set before any token budget; it separates candidate generation from ranking.
Strict failure types: {'SyntaxError': 9, 'ValueError': 13, 'IndentationError': 8}.

## Coverage of manual evidence at a token budget

| budget (tokens) | structural mean recall | lexical mean recall |
|---:|---:|---:|
| 32 | 0.129 | 0.133 |
| 64 | 0.179 | 0.193 |
| 128 | 0.224 | 0.268 |
| 256 | 0.272 | 0.361 |

## Per sample

| index | evidence lines | structural gen | lexical gen | struct unbounded | lex unbounded | 64 struct | 64 lex |
|---:|---:|---|---|---:|---:|---:|---:|
| 186 | 15 | True | True | 0.47 | 0.47 | 0.13 | 0.13 |
| 407 | 16 | True | True | 0.06 | 0.38 | 0.06 | 0.19 |
| 1332 | 12 | True | True | 0.25 | 0.25 | 0.00 | 0.00 |
| 1373 | 26 | True | True | 0.27 | 0.58 | 0.27 | 0.23 |
| 1672 | 9 | True | True | 0.78 | 0.89 | 0.33 | 0.11 |
| 2066 | 13 | True | True | 0.08 | 0.31 | 0.08 | 0.15 |
| 2340 | 27 | True | True | 0.30 | 0.41 | 0.15 | 0.11 |
| 2368 | 14 | True | True | 0.14 | 0.64 | 0.14 | 0.07 |
| 2417 | 17 | True | True | 0.06 | 0.29 | 0.06 | 0.06 |
| 2539 | 8 | True | True | 0.75 | 1.00 | 0.38 | 0.38 |
| 3277 | 11 | True | True | 0.09 | 0.36 | 0.09 | 0.09 |
| 3343 | 9 | True | True | 0.22 | 0.89 | 0.22 | 0.56 |
| 3444 | 20 | True | True | 0.30 | 0.65 | 0.30 | 0.10 |
| 3713 | 0 | True | True | - | - | 0.00 | 0.00 |
| 3908 | 30 | True | True | 0.10 | 0.27 | 0.07 | 0.07 |
| 4349 | 21 | True | True | 0.67 | 0.76 | 0.19 | 0.10 |
| 4905 | 15 | True | True | 0.53 | 0.53 | 0.07 | 0.20 |
| 5088 | 0 | True | True | - | - | 0.00 | 0.00 |
| 5224 | 5 | True | True | 0.40 | 0.40 | 0.20 | 0.20 |
| 5386 | 14 | True | True | 0.21 | 0.29 | 0.21 | 0.21 |
| 6178 | 8 | True | True | 0.25 | 0.50 | 0.25 | 0.38 |
| 6632 | 23 | True | True | 0.17 | 0.35 | 0.09 | 0.13 |
| 7144 | 22 | True | True | 0.09 | 0.14 | 0.09 | 0.14 |
| 7780 | 36 | True | True | 0.31 | 0.33 | 0.19 | 0.17 |
| 7988 | 8 | True | True | 0.25 | 0.50 | 0.25 | 0.25 |
| 8794 | 17 | True | True | 0.06 | 0.18 | 0.06 | 0.18 |
| 8798 | 12 | True | True | 0.67 | 0.83 | 0.33 | 0.33 |
| 9707 | 0 | True | True | - | - | 0.00 | 0.00 |
| 9733 | 16 | True | True | 0.38 | 0.62 | 0.12 | 0.19 |
| 9948 | 6 | True | True | 0.50 | 0.67 | 0.50 | 0.50 |

## Interpretation

- The strict analyzer requires the Week-2 restricted subset and a final top-level result assignment; it produces candidates for none of the 30 real-code contexts, so the first bottleneck is syntax/subset support, not ranking.
- The structural and lexical baselines both run without a full parser; their candidate generation is reported separately from budgeted coverage.
- Coverage uses the manual evidence lines from LCC_Sample_Verification_ZH.csv; docstring rows are excluded from coverage but remain in the analysis denominator.
- The relaxed structural baseline is not a full static analyzer: it uses indentation, assignment/definition and use lines, with a file-level fallback when the local scope has no candidates. It produces candidates for all 30 but covers only 0.309 of the manual evidence before any budget; the lexical baseline covers 0.499. Thus candidate generation, not only ranking, is a bottleneck.
- At 256 tokens the structural/lexical recalls are 0.272 / 0.361; the gap to unbounded recall is the ranking loss. A tolerant parser (parso/tree-sitter) and a larger manual annotation would be the next step for a true static-vs-lexical comparison.
