# LCC coverage: prefix-only selectors

## Provenance

| item | value |
|---|---|
| code | git HEAD f73e0710531ccc2fbb4061bcd8d69ecd172c3dcb (dirty: True) |
| reproduction | cd week4 && python lcc_coverage.py --query prefix --local-tokens 64 --self-check |
| tokenizer | week3/_ref/tokenizer (Qwen), tokenizer.json sha256 c0382117ea329cdf097041132f6d735924b697924d6f6fc3945713e96ce87539 |
| model weights | N/A (coverage experiment tokenizes and retrieves evidence only) |
| environment | Python 3.12.3, transformers 4.57.1, tokenizers 0.22.1 |
| input | week4/results/lcc_sample_30/sample.jsonl (30 rows), sha256 ba8f42735e21ca4eba82ffc016d87de5dc0493508c0a1a6e1c76f12cf406fd08; manifest week4/manifests/lcc/LCC_Sample_Manifest.json, sha256 a625384ad3116755b054f807981e48c24f782f9f7fe828d0964f443e1ffb1e65 |

n=30; query=prefix; free local window is line-expanded: 64–139 line-billed tokens on this dev sample; the 32/64/128/256 budgets count only additional remote tokens; 27 samples have remote manual evidence (3 docstrings have none).

## Checks

| check | result |
|---|---|
| strict week2 analyzer | 0/30 success |
| prefix fake-gt invariance | 30/30 pairs identical |
| structural non-empty candidates | 23/30 |
| lexical non-empty candidates | 30/30 |
| unbounded structural recall | 0.341 |
| unbounded lexical recall | 0.755 |

## Budgeted remote-evidence hit rate and failure decomposition (27 with remote evidence)

| budget | method | sample hit | line recall | selected | not_generated | budget | ranking | mean cost |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 32 | struct | 0.481 | 0.070 | 13 | 6 | 0 | 8 | 22.2 |
| 32 | lex | 0.370 | 0.065 | 10 | 0 | 0 | 17 | 31.5 |
| 64 | struct | 0.556 | 0.123 | 15 | 6 | 0 | 6 | 44.9 |
| 64 | lex | 0.481 | 0.095 | 13 | 0 | 0 | 14 | 63.4 |
| 128 | struct | 0.704 | 0.183 | 19 | 6 | 0 | 2 | 82.4 |
| 128 | lex | 0.630 | 0.171 | 17 | 0 | 0 | 10 | 127.4 |
| 256 | struct | 0.778 | 0.266 | 21 | 6 | 0 | 0 | 145.7 |
| 256 | lex | 0.852 | 0.273 | 23 | 0 | 0 | 4 | 255.5 |

## Per sample (64-token budget)

| index | gold | remote gold | local gold | struct candidates | struct selected | cost | category |
|---:|---:|---:|---:|---|---|---:|---|
| 186 | 15 | 14 | 1 | 15 | 4 | 57 | selected |
| 407 | 16 | 6 | 10 | 1 | 1 | 9 | selected |
| 1332 | 12 | 11 | 1 | 22 | 10 | 64 | selected |
| 1373 | 26 | 13 | 13 | 1 | 1 | 8 | selected |
| 1672 | 9 | 8 | 1 | 44 | 4 | 64 | ranking |
| 2066 | 13 | 7 | 6 | 84 | 6 | 64 | selected |
| 2340 | 27 | 25 | 2 | 46 | 5 | 62 | selected |
| 2368 | 14 | 12 | 2 | 0 | 0 | 0 | not_generated |
| 2417 | 17 | 12 | 5 | 10 | 5 | 64 | selected |
| 2539 | 8 | 6 | 2 | 23 | 4 | 62 | ranking |
| 3277 | 11 | 6 | 5 | 0 | 0 | 0 | not_generated |
| 3343 | 9 | 7 | 2 | 1 | 1 | 14 | selected |
| 3444 | 20 | 7 | 13 | 0 | 0 | 0 | not_generated |
| 3713 | 0 | 0 | 0 | 0 | 0 | 0 | no_remote_evidence |
| 3908 | 30 | 24 | 6 | 36 | 2 | 62 | ranking |
| 4349 | 21 | 17 | 4 | 41 | 6 | 64 | ranking |
| 4905 | 15 | 14 | 1 | 5 | 4 | 61 | not_generated |
| 5088 | 0 | 0 | 0 | 0 | 0 | 0 | no_remote_evidence |
| 5224 | 5 | 4 | 1 | 160 | 8 | 64 | ranking |
| 5386 | 14 | 6 | 8 | 1 | 1 | 6 | selected |
| 6178 | 8 | 2 | 6 | 24 | 7 | 63 | not_generated |
| 6632 | 23 | 22 | 1 | 64 | 6 | 63 | ranking |
| 7144 | 22 | 11 | 11 | 5 | 5 | 63 | selected |
| 7780 | 36 | 31 | 5 | 18 | 4 | 64 | selected |
| 7988 | 8 | 2 | 6 | 0 | 0 | 0 | not_generated |
| 8794 | 17 | 16 | 1 | 23 | 7 | 64 | selected |
| 8798 | 12 | 6 | 6 | 15 | 6 | 62 | selected |
| 9707 | 0 | 0 | 0 | 0 | 0 | 0 | no_remote_evidence |
| 9733 | 16 | 15 | 1 | 30 | 5 | 64 | selected |
| 9948 | 6 | 4 | 2 | 2 | 2 | 43 | selected |

## Notes

- Prefix mode never reads gt: query names come from the last local window; the structural scope is inferred from the last non-blank context line.
- Structural: unbounded line recall 0.341, 256-token line recall 0.266; 6/27 samples are never generated at every budget, so its main loss is candidate generation.
- Lexical: unbounded line recall 0.755, 256-token line recall 0.273; 0 not_generated and 17 -> 4 ranking failures, so its main loss is ranking/budget, not candidate generation.
- No sample is classified as budget-too-large: every cited candidate line fits the budget individually; the earlier stop-at-first-oversized-line behaviour is removed.
- Sample hit counts a sample if any remote gold line is selected (copyable rows: any full-line copy alternative); line recall is the fraction of all remote gold lines selected. The two columns have different denominators.
- The last local window is free; budgets charge only remote lines. A line that does not fit is skipped, not treated as a stop, so budget and ranking failures are split.
- Copyable samples (2340, 3277, 5224) count a hit if any full-line copy location is selected; a local copy location is free but not counted as a remote hit.
- JSON rows store local lines, all candidate lines, selected lines and the actual remote cost for each budget.
- The structural baseline is a relaxed proxy (indentation/assignment/use + file fallback), not a full static analyzer; the strict week2 analyzer remains the only true static one.
