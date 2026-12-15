# LCC ranker: 2,000-row split audit (historical)

This file records the data audit for the earlier 2,000-row LCC test scan. It is not
a near-duplicate-safe split and it does not reproduce the current v2 report; the
current entry point is [`LCC_Ranker_Report.md`](../LCC_Ranker_Report.md).

Historical implementation: the scan used the first-40-line hash grouping. The v2
split groups rows by shared normalized 20-line shingles and gets 873 / 201 / 199.

## Reproduction command

```bash
cd week4
python lcc_rank_data.py --n 2000 --split test --start 7831 --batch 100 --sleep 2
python lcc_ranker.py
```

## Cross-split near-duplicates found

After removing blank/comment-only lines and stripping each remaining line:

- train 8895 and test 9023 share a contiguous block of **66** lines;
- train 8258 and val 9092 share a contiguous block of **65** lines.

The target lines differ in both pairs. Test 9023 is hit by all three methods, so it
does not explain the method gap, but the split is still only a first-40-line-hash
grouping, not a content near-duplicate grouping.

## Next round

Group rows by shared normalized shingles before splitting, and evaluate on files
that were not used in this 2,000-row run. Automated full-line-copy labels cover
copy-completion only; a claim about selecting real dependency evidence also needs
manually annotated non-copy samples.
