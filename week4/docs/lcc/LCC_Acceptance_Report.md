# LCC copyable acceptance test

Free local window is line-expanded; the 64-token budget charges only additional remote lines.
Acceptable evidence is the full-line copy location; for 2340 either line counts.

| sample | acceptable remote | prefix candidate | prefix selected | gt selected | result |
|---:|---|---:|---:|---:|---|
| 2340 | [391, 498] | yes | no | yes | PASS |
| 3277 | [793] | yes | no | yes | PASS |
| 5224 | [368] | no | no | yes | PASS |

`PASS` means the observed behavior matches the acceptance criterion (including 5224 correctly not entering the prefix candidate set). It does not mean the evidence was selected. The human 30-row source is `annotations/lcc/LCC_Sample_Verification_ZH.csv`.

## Details

| sample | query | candidates | selected at 64 | cost | selected at 256 | cost 256 |
|---:|---|---:|---:|---:|---:|---:|
| 2340 | prefix | 264 | [96, 517, 518] | 64 | [159, 443, 445, 451, 453, 486, 488, 495, 496, 497, 498, 509, 513, 516, 517, 518] | 256 |
| 2340 | gt | 92 | [73, 391, 498, 505, 518] | 64 | [73, 391, 451, 454, 458, 466, 495, 497, 498, 499, 500, 503, 505, 509, 513, 517, 518] | 256 |
| 3277 | prefix | 147 | [653, 718, 756, 791, 792, 795] | 64 | [134, 319, 343, 344, 385, 388, 420, 455, 475, 494, 512, 534, 553, 558, 560, 591, 605, 653, 718, 791, 792, 795] | 256 |
| 3277 | gt | 179 | [152, 427, 591, 605, 793] | 64 | [121, 141, 145, 152, 154, 327, 331, 427, 568, 591, 605, 772, 776, 777, 781, 786, 787, 790, 793, 796] | 255 |
| 5224 | prefix | 183 | [36, 63, 276, 376, 378, 379] | 64 | [36, 63, 260, 276, 330, 335, 337, 339, 341, 342, 344, 345, 346, 347, 359, 360, 361, 363, 365, 367, 369, 370, 371, 372, 373, 375, 376, 378, 379] | 255 |
| 5224 | gt | 19 | [344, 346, 368, 373, 375, 376, 377] | 61 | [44, 63, 64, 71, 225, 227, 228, 229, 268, 283, 311, 341, 344, 346, 368, 373, 375, 376, 377] | 184 |

## Notes

- This acceptance table uses the lexical selector: query names from the prefix or gt, all remote lines containing them, ranked by overlap and proximity.
- Candidate lines, selected lines and actual remote cost are stored in the JSON.
- A FAIL means the implementation, the data hash, or the expected table must be checked.
