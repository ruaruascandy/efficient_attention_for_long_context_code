# Four-layout frozen model results

Model: Qwen2.5-Coder-3B-Instruct, frozen, bf16, sdpa, 36 layers.
Prompt: completion, 4,300 actual tokens; definition actual gaps:
window group target=32, measured=59; 450=449, 1646=1649, 4051=4049.
Inputs: frozen four-layout test set, audit passed; forwards: 2 naming sets x 1,440 rows x 4 modes = 11,520.

## n naming: main table (correct / 360)

| method | window (target 32, measured 59) | 450 (449) | 1646 (1649) | 4051 (4049) |
|---|---:|---:|---:|---:|
| full | 130/360 (36.1%) | 243/360 (67.5%) | 203/360 (56.4%) | 216/360 (60.0%) |
| window=64 | 174/360 (48.3%) | 39/360 (10.8%) | 39/360 (10.8%) | 39/360 (10.8%) |
| local_global=64:first:4 | 114/360 (31.7%) | 41/360 (11.4%) | 42/360 (11.7%) | 41/360 (11.4%) |
| analyzer_union=64 | 174/360 (48.3%) | 161/360 (44.7%) | 142/360 (39.4%) | 68/360 (18.9%) |

## n naming: twin pairs with both answers correct (pairs / 180)

| method | window (target 32, measured 59) | 450 (449) | 1646 (1649) | 4051 (4049) |
|---|---:|---:|---:|---:|
| full | 35/180 | 108/180 | 80/180 | 94/180 |
| window=64 | 63/180 | 0/180 | 0/180 | 0/180 |
| local_global=64:first:4 | 36/180 | 0/180 | 0/180 | 0/180 |
| analyzer_union=64 | 65/180 | 58/180 | 46/180 | 15/180 |

## d naming: main table (correct / 360)

| method | window (target 32, measured 59) | 450 (449) | 1646 (1649) | 4051 (4049) |
|---|---:|---:|---:|---:|
| full | 332/360 (92.2%) | 236/360 (65.6%) | 235/360 (65.3%) | 291/360 (80.8%) |
| window=64 | 183/360 (50.8%) | 30/360 (8.3%) | 33/360 (9.2%) | 31/360 (8.6%) |
| local_global=64:first:4 | 299/360 (83.1%) | 41/360 (11.4%) | 41/360 (11.4%) | 41/360 (11.4%) |
| analyzer_union=64 | 149/360 (41.4%) | 44/360 (12.2%) | 61/360 (16.9%) | 51/360 (14.2%) |

## d naming: twin pairs with both answers correct (pairs / 180)

| method | window (target 32, measured 59) | 450 (449) | 1646 (1649) | 4051 (4049) |
|---|---:|---:|---:|---:|
| full | 155/180 | 101/180 | 98/180 | 134/180 |
| window=64 | 75/180 | 0/180 | 0/180 | 0/180 |
| local_global=64:first:4 | 134/180 | 0/180 | 0/180 | 0/180 |
| analyzer_union=64 | 49/180 | 7/180 | 9/180 | 5/180 |

## Key paired comparisons (base-program cluster bootstrap, 95% CI)

| comparison | estimate | 95% CI |
|---|---:|---:|
| n: full near-far | -0.239 | [-0.322, -0.156] |
| n: window near-far | +0.375 | [+0.297, +0.450] |
| n: analyzer_union-window at 4051 | +0.081 | [+0.028, +0.133] |
| n: (window-full) near-far | +0.614 | [+0.494, +0.728] |
| d: full near-far | +0.114 | [+0.069, +0.158] |
| d: window near-far | +0.422 | [+0.344, +0.500] |
| d: analyzer_union-window at 4051 | +0.056 | [+0.017, +0.094] |
| d: (window-full) near-far | +0.308 | [+0.217, +0.397] |
| d-n at 32, full | +0.561 | [+0.500, +0.619] |
| d-n at 450, full | -0.019 | [-0.075, +0.036] |
| d-n at 1646, full | +0.089 | [+0.031, +0.147] |
| d-n at 4051, full | +0.208 | [+0.144, +0.281] |
| d-n at 32, window=64 | +0.025 | [-0.042, +0.089] |
| d-n at 450, window=64 | -0.025 | [-0.058, +0.006] |
| d-n at 1646, window=64 | -0.017 | [-0.053, +0.017] |
| d-n at 4051, window=64 | -0.022 | [-0.058, +0.011] |
| d-n at 32, local_global=64:first:4 | +0.514 | [+0.444, +0.586] |
| d-n at 450, local_global=64:first:4 | +0.000 | [-0.019, +0.019] |
| d-n at 1646, local_global=64:first:4 | -0.003 | [-0.019, +0.014] |
| d-n at 4051, local_global=64:first:4 | +0.000 | [-0.019, +0.019] |
| d-n at 32, analyzer_union=64 | -0.069 | [-0.144, +0.003] |
| d-n at 450, analyzer_union=64 | -0.325 | [-0.397, -0.253] |
| d-n at 1646, analyzer_union=64 | -0.225 | [-0.292, -0.158] |
| d-n at 4051, analyzer_union=64 | -0.047 | [-0.100, +0.006] |

## Reading

- window loses the far definition for both naming sets; the drop is the main effect.
- full does not show a stable near-to-far pattern for n; d full is much higher at the near position.
- analyzer_union recovers some far cases for n, much less for d.
- twin-pair both-correct counts are the stricter test; a model that guesses one digit cannot pass.
- All intervals resample the 90 base programs, not individual rows.
