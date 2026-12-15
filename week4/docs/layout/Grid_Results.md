# Numbering x mask grid results

Two independent batches. Denominators and measured gaps are read from the
per-item CSVs; the table works for a 3-base smoke run and the formal 90-base run.
Intervals resample whole base programs; merged intervals use b1+b2 as 180 bases.

# Batch b1

## b1/n/original: main (correct / 360)

| method | 32 (59) | 450 (449) | 1646 (1649) | 4051 (4049) |
|---|---:|---:|---:|---:|
| full | 130/360 | 243/360 | 203/360 | 216/360 |
| window=64 | 174/360 | 39/360 | 39/360 | 39/360 |
| local_global=64:first:4 | 114/360 | 41/360 | 42/360 | 41/360 |
| analyzer_fwd=64 | 174/360 | 109/360 | 50/360 | 37/360 |
| analyzer_back=64 | 174/360 | 161/360 | 142/360 | 68/360 |
| analyzer_fwd_first4=64 | 114/360 | 168/360 | 155/360 | 127/360 |
| analyzer_back_first4=64 | 46/360 | 100/360 | 95/360 | 81/360 |

## b1/n/original: twin pairs both correct (pairs / 180)

| method | 32 (59) | 450 (449) | 1646 (1649) | 4051 (4049) |
|---|---:|---:|---:|---:|
| full | 35/180 | 108/180 | 80/180 | 94/180 |
| window=64 | 63/180 | 0/180 | 0/180 | 0/180 |
| local_global=64:first:4 | 36/180 | 0/180 | 0/180 | 0/180 |
| analyzer_fwd=64 | 63/180 | 32/180 | 8/180 | 4/180 |
| analyzer_back=64 | 65/180 | 58/180 | 46/180 | 15/180 |
| analyzer_fwd_first4=64 | 36/180 | 59/180 | 59/180 | 42/180 |
| analyzer_back_first4=64 | 11/180 | 39/180 | 33/180 | 21/180 |

### Base-program cluster intervals (95% CI)

| mode | contrast | metric | estimate [95% CI] |
|---|---|---|---:|
| full | near-far | single | -0.239 [-0.322, -0.153] |
| full | near-far | twin | -0.328 [-0.422, -0.233] |
| window=64 | near-far | single | +0.375 [+0.297, +0.447] |
| window=64 | near-far | twin | +0.350 [+0.278, +0.422] |
| local_global=64:first:4 | near-far | single | +0.203 [+0.128, +0.275] |
| local_global=64:first:4 | near-far | twin | +0.200 [+0.139, +0.261] |
| analyzer_fwd=64 | near-far | single | +0.381 [+0.308, +0.453] |
| analyzer_fwd=64 | near-far | twin | +0.328 [+0.250, +0.406] |
| analyzer_back=64 | near-far | single | +0.294 [+0.217, +0.369] |
| analyzer_back=64 | near-far | twin | +0.278 [+0.200, +0.361] |
| analyzer_fwd_first4=64 | near-far | single | -0.036 [-0.117, +0.042] |
| analyzer_fwd_first4=64 | near-far | twin | -0.033 [-0.111, +0.044] |
| analyzer_back_first4=64 | near-far | single | -0.097 [-0.147, -0.044] |
| analyzer_back_first4=64 | near-far | twin | -0.056 [-0.106, -0.006] |
| analyzer_fwd=64 | analyzer-window@4051 | single | -0.006 [-0.039, +0.031] |
| analyzer_fwd=64 | analyzer-window@4051 | twin | +0.022 [+0.006, +0.044] |
| analyzer_back=64 | analyzer-window@4051 | single | +0.081 [+0.028, +0.133] |
| analyzer_back=64 | analyzer-window@4051 | twin | +0.083 [+0.039, +0.133] |
| analyzer_fwd_first4=64 | analyzer-window@4051 | single | +0.244 [+0.181, +0.308] |
| analyzer_fwd_first4=64 | analyzer-window@4051 | twin | +0.233 [+0.178, +0.289] |
| analyzer_back_first4=64 | analyzer-window@4051 | single | +0.117 [+0.064, +0.169] |
| analyzer_back_first4=64 | analyzer-window@4051 | twin | +0.117 [+0.072, +0.161] |

## b1/n/defslot: main (correct / 360)

| method | 32 (59) | 450 (449) | 1646 (1649) | 4051 (4049) |
|---|---:|---:|---:|---:|
| full | 80/360 | 59/360 | 59/360 | 62/360 |
| window=64 | 186/360 | 29/360 | 37/360 | 30/360 |
| local_global=64:first:4 | 132/360 | 33/360 | 33/360 | 37/360 |
| analyzer_fwd=64 | 186/360 | 37/360 | 27/360 | 14/360 |
| analyzer_back=64 | 208/360 | 56/360 | 37/360 | 18/360 |
| analyzer_fwd_first4=64 | 132/360 | 26/360 | 11/360 | 5/360 |
| analyzer_back_first4=64 | 95/360 | 3/360 | 11/360 | 1/360 |

## b1/n/defslot: twin pairs both correct (pairs / 180)

| method | 32 (59) | 450 (449) | 1646 (1649) | 4051 (4049) |
|---|---:|---:|---:|---:|
| full | 18/180 | 6/180 | 7/180 | 11/180 |
| window=64 | 67/180 | 0/180 | 0/180 | 0/180 |
| local_global=64:first:4 | 46/180 | 0/180 | 0/180 | 0/180 |
| analyzer_fwd=64 | 67/180 | 9/180 | 2/180 | 0/180 |
| analyzer_back=64 | 83/180 | 15/180 | 3/180 | 0/180 |
| analyzer_fwd_first4=64 | 46/180 | 5/180 | 2/180 | 0/180 |
| analyzer_back_first4=64 | 27/180 | 0/180 | 0/180 | 0/180 |

### Base-program cluster intervals (95% CI)

| mode | contrast | metric | estimate [95% CI] |
|---|---|---|---:|
| full | near-far | single | +0.050 [-0.011, +0.111] |
| full | near-far | twin | +0.039 [-0.011, +0.094] |
| window=64 | near-far | single | +0.433 [+0.358, +0.506] |
| window=64 | near-far | twin | +0.372 [+0.294, +0.450] |
| local_global=64:first:4 | near-far | single | +0.264 [+0.203, +0.331] |
| local_global=64:first:4 | near-far | twin | +0.256 [+0.200, +0.317] |
| analyzer_fwd=64 | near-far | single | +0.478 [+0.406, +0.544] |
| analyzer_fwd=64 | near-far | twin | +0.372 [+0.294, +0.450] |
| analyzer_back=64 | near-far | single | +0.528 [+0.461, +0.597] |
| analyzer_back=64 | near-far | twin | +0.461 [+0.383, +0.539] |
| analyzer_fwd_first4=64 | near-far | single | +0.353 [+0.294, +0.414] |
| analyzer_fwd_first4=64 | near-far | twin | +0.256 [+0.200, +0.317] |
| analyzer_back_first4=64 | near-far | single | +0.261 [+0.211, +0.311] |
| analyzer_back_first4=64 | near-far | twin | +0.150 [+0.106, +0.200] |
| analyzer_fwd=64 | analyzer-window@4051 | single | -0.044 [-0.069, -0.019] |
| analyzer_fwd=64 | analyzer-window@4051 | twin | +0.000 [+0.000, +0.000] |
| analyzer_back=64 | analyzer-window@4051 | single | -0.033 [-0.061, -0.003] |
| analyzer_back=64 | analyzer-window@4051 | twin | +0.000 [+0.000, +0.000] |
| analyzer_fwd_first4=64 | analyzer-window@4051 | single | -0.069 [-0.100, -0.042] |
| analyzer_fwd_first4=64 | analyzer-window@4051 | twin | +0.000 [+0.000, +0.000] |
| analyzer_back_first4=64 | analyzer-window@4051 | single | -0.081 [-0.106, -0.058] |
| analyzer_back_first4=64 | analyzer-window@4051 | twin | +0.000 [+0.000, +0.000] |

## b1/n/permuted: main (correct / 360)

| method | 32 (59) | 450 (449) | 1646 (1649) | 4051 (4049) |
|---|---:|---:|---:|---:|
| full | 201/360 | 111/360 | 88/360 | 106/360 |
| window=64 | 91/360 | 34/360 | 33/360 | 34/360 |
| local_global=64:first:4 | 132/360 | 30/360 | 31/360 | 30/360 |
| analyzer_fwd=64 | 91/360 | 29/360 | 25/360 | 26/360 |
| analyzer_back=64 | 179/360 | 37/360 | 26/360 | 29/360 |
| analyzer_fwd_first4=64 | 132/360 | 56/360 | 41/360 | 40/360 |
| analyzer_back_first4=64 | 126/360 | 79/360 | 43/360 | 27/360 |

## b1/n/permuted: twin pairs both correct (pairs / 180)

| method | 32 (59) | 450 (449) | 1646 (1649) | 4051 (4049) |
|---|---:|---:|---:|---:|
| full | 82/180 | 37/180 | 23/180 | 31/180 |
| window=64 | 29/180 | 0/180 | 0/180 | 0/180 |
| local_global=64:first:4 | 45/180 | 0/180 | 0/180 | 0/180 |
| analyzer_fwd=64 | 29/180 | 6/180 | 5/180 | 0/180 |
| analyzer_back=64 | 72/180 | 10/180 | 5/180 | 5/180 |
| analyzer_fwd_first4=64 | 45/180 | 16/180 | 9/180 | 15/180 |
| analyzer_back_first4=64 | 48/180 | 29/180 | 13/180 | 4/180 |

### Base-program cluster intervals (95% CI)

| mode | contrast | metric | estimate [95% CI] |
|---|---|---|---:|
| full | near-far | single | +0.264 [+0.189, +0.336] |
| full | near-far | twin | +0.283 [+0.206, +0.361] |
| window=64 | near-far | single | +0.158 [+0.092, +0.225] |
| window=64 | near-far | twin | +0.161 [+0.106, +0.217] |
| local_global=64:first:4 | near-far | single | +0.283 [+0.214, +0.350] |
| local_global=64:first:4 | near-far | twin | +0.250 [+0.183, +0.311] |
| analyzer_fwd=64 | near-far | single | +0.181 [+0.117, +0.250] |
| analyzer_fwd=64 | near-far | twin | +0.161 [+0.106, +0.217] |
| analyzer_back=64 | near-far | single | +0.417 [+0.344, +0.483] |
| analyzer_back=64 | near-far | twin | +0.372 [+0.294, +0.444] |
| analyzer_fwd_first4=64 | near-far | single | +0.256 [+0.192, +0.317] |
| analyzer_fwd_first4=64 | near-far | twin | +0.167 [+0.100, +0.233] |
| analyzer_back_first4=64 | near-far | single | +0.275 [+0.214, +0.333] |
| analyzer_back_first4=64 | near-far | twin | +0.244 [+0.183, +0.300] |
| analyzer_fwd=64 | analyzer-window@4051 | single | -0.022 [-0.047, +0.000] |
| analyzer_fwd=64 | analyzer-window@4051 | twin | +0.000 [+0.000, +0.000] |
| analyzer_back=64 | analyzer-window@4051 | single | -0.014 [-0.050, +0.025] |
| analyzer_back=64 | analyzer-window@4051 | twin | +0.028 [+0.006, +0.056] |
| analyzer_fwd_first4=64 | analyzer-window@4051 | single | +0.017 [-0.036, +0.072] |
| analyzer_fwd_first4=64 | analyzer-window@4051 | twin | +0.083 [+0.044, +0.128] |
| analyzer_back_first4=64 | analyzer-window@4051 | single | -0.019 [-0.064, +0.025] |
| analyzer_back_first4=64 | analyzer-window@4051 | twin | +0.022 [+0.006, +0.044] |

## b1/d/original: main (correct / 360)

| method | 32 (59) | 450 (449) | 1646 (1649) | 4051 (4049) |
|---|---:|---:|---:|---:|
| full | 332/360 | 236/360 | 235/360 | 291/360 |
| window=64 | 183/360 | 30/360 | 33/360 | 31/360 |
| local_global=64:first:4 | 299/360 | 41/360 | 41/360 | 41/360 |
| analyzer_fwd=64 | 183/360 | 30/360 | 36/360 | 34/360 |
| analyzer_back=64 | 149/360 | 44/360 | 61/360 | 51/360 |
| analyzer_fwd_first4=64 | 299/360 | 219/360 | 195/360 | 216/360 |
| analyzer_back_first4=64 | 295/360 | 150/360 | 148/360 | 233/360 |

## b1/d/original: twin pairs both correct (pairs / 180)

| method | 32 (59) | 450 (449) | 1646 (1649) | 4051 (4049) |
|---|---:|---:|---:|---:|
| full | 155/180 | 101/180 | 98/180 | 134/180 |
| window=64 | 75/180 | 0/180 | 0/180 | 0/180 |
| local_global=64:first:4 | 134/180 | 0/180 | 0/180 | 0/180 |
| analyzer_fwd=64 | 75/180 | 7/180 | 3/180 | 0/180 |
| analyzer_back=64 | 49/180 | 7/180 | 9/180 | 5/180 |
| analyzer_fwd_first4=64 | 134/180 | 85/180 | 76/180 | 85/180 |
| analyzer_back_first4=64 | 131/180 | 64/180 | 59/180 | 90/180 |

### Base-program cluster intervals (95% CI)

| mode | contrast | metric | estimate [95% CI] |
|---|---|---|---:|
| full | near-far | single | +0.114 [+0.067, +0.158] |
| full | near-far | twin | +0.117 [+0.056, +0.178] |
| window=64 | near-far | single | +0.422 [+0.347, +0.497] |
| window=64 | near-far | twin | +0.417 [+0.339, +0.500] |
| local_global=64:first:4 | near-far | single | +0.717 [+0.661, +0.769] |
| local_global=64:first:4 | near-far | twin | +0.744 [+0.678, +0.806] |
| analyzer_fwd=64 | near-far | single | +0.414 [+0.339, +0.486] |
| analyzer_fwd=64 | near-far | twin | +0.417 [+0.339, +0.500] |
| analyzer_back=64 | near-far | single | +0.272 [+0.206, +0.342] |
| analyzer_back=64 | near-far | twin | +0.244 [+0.178, +0.317] |
| analyzer_fwd_first4=64 | near-far | single | +0.231 [+0.183, +0.278] |
| analyzer_fwd_first4=64 | near-far | twin | +0.272 [+0.211, +0.328] |
| analyzer_back_first4=64 | near-far | single | +0.172 [+0.125, +0.219] |
| analyzer_back_first4=64 | near-far | twin | +0.228 [+0.167, +0.283] |
| analyzer_fwd=64 | analyzer-window@4051 | single | +0.008 [-0.017, +0.033] |
| analyzer_fwd=64 | analyzer-window@4051 | twin | +0.000 [+0.000, +0.000] |
| analyzer_back=64 | analyzer-window@4051 | single | +0.056 [+0.017, +0.097] |
| analyzer_back=64 | analyzer-window@4051 | twin | +0.028 [+0.006, +0.056] |
| analyzer_fwd_first4=64 | analyzer-window@4051 | single | +0.514 [+0.458, +0.567] |
| analyzer_fwd_first4=64 | analyzer-window@4051 | twin | +0.472 [+0.411, +0.533] |
| analyzer_back_first4=64 | analyzer-window@4051 | single | +0.561 [+0.506, +0.617] |
| analyzer_back_first4=64 | analyzer-window@4051 | twin | +0.500 [+0.433, +0.567] |

## b1/d/defslot: main (correct / 360)

| method | 32 (59) | 450 (449) | 1646 (1649) | 4051 (4049) |
|---|---:|---:|---:|---:|
| full | 307/360 | 180/360 | 162/360 | 295/360 |
| window=64 | 156/360 | 34/360 | 35/360 | 35/360 |
| local_global=64:first:4 | 308/360 | 34/360 | 34/360 | 40/360 |
| analyzer_fwd=64 | 156/360 | 27/360 | 41/360 | 29/360 |
| analyzer_back=64 | 192/360 | 35/360 | 54/360 | 52/360 |
| analyzer_fwd_first4=64 | 308/360 | 222/360 | 140/360 | 168/360 |
| analyzer_back_first4=64 | 287/360 | 167/360 | 130/360 | 216/360 |

## b1/d/defslot: twin pairs both correct (pairs / 180)

| method | 32 (59) | 450 (449) | 1646 (1649) | 4051 (4049) |
|---|---:|---:|---:|---:|
| full | 142/180 | 79/180 | 73/180 | 132/180 |
| window=64 | 61/180 | 0/180 | 0/180 | 0/180 |
| local_global=64:first:4 | 141/180 | 0/180 | 0/180 | 0/180 |
| analyzer_fwd=64 | 61/180 | 3/180 | 6/180 | 0/180 |
| analyzer_back=64 | 70/180 | 2/180 | 8/180 | 11/180 |
| analyzer_fwd_first4=64 | 141/180 | 96/180 | 52/180 | 68/180 |
| analyzer_back_first4=64 | 123/180 | 77/180 | 51/180 | 95/180 |

### Base-program cluster intervals (95% CI)

| mode | contrast | metric | estimate [95% CI] |
|---|---|---|---:|
| full | near-far | single | +0.033 [-0.011, +0.081] |
| full | near-far | twin | +0.056 [-0.006, +0.122] |
| window=64 | near-far | single | +0.336 [+0.264, +0.414] |
| window=64 | near-far | twin | +0.339 [+0.272, +0.406] |
| local_global=64:first:4 | near-far | single | +0.744 [+0.694, +0.792] |
| local_global=64:first:4 | near-far | twin | +0.783 [+0.722, +0.839] |
| analyzer_fwd=64 | near-far | single | +0.353 [+0.286, +0.425] |
| analyzer_fwd=64 | near-far | twin | +0.339 [+0.272, +0.406] |
| analyzer_back=64 | near-far | single | +0.389 [+0.322, +0.458] |
| analyzer_back=64 | near-far | twin | +0.328 [+0.261, +0.400] |
| analyzer_fwd_first4=64 | near-far | single | +0.389 [+0.331, +0.450] |
| analyzer_fwd_first4=64 | near-far | twin | +0.406 [+0.328, +0.483] |
| analyzer_back_first4=64 | near-far | single | +0.197 [+0.139, +0.253] |
| analyzer_back_first4=64 | near-far | twin | +0.156 [+0.083, +0.228] |
| analyzer_fwd=64 | analyzer-window@4051 | single | -0.017 [-0.039, +0.008] |
| analyzer_fwd=64 | analyzer-window@4051 | twin | +0.000 [+0.000, +0.000] |
| analyzer_back=64 | analyzer-window@4051 | single | +0.047 [+0.003, +0.097] |
| analyzer_back=64 | analyzer-window@4051 | twin | +0.061 [+0.028, +0.106] |
| analyzer_fwd_first4=64 | analyzer-window@4051 | single | +0.369 [+0.311, +0.428] |
| analyzer_fwd_first4=64 | analyzer-window@4051 | twin | +0.378 [+0.322, +0.433] |
| analyzer_back_first4=64 | analyzer-window@4051 | single | +0.503 [+0.458, +0.550] |
| analyzer_back_first4=64 | analyzer-window@4051 | twin | +0.528 [+0.489, +0.567] |

## b1/d/permuted: main (correct / 360)

| method | 32 (59) | 450 (449) | 1646 (1649) | 4051 (4049) |
|---|---:|---:|---:|---:|
| full | 295/360 | 164/360 | 168/360 | 216/360 |
| window=64 | 118/360 | 28/360 | 28/360 | 27/360 |
| local_global=64:first:4 | 283/360 | 25/360 | 25/360 | 26/360 |
| analyzer_fwd=64 | 118/360 | 37/360 | 26/360 | 22/360 |
| analyzer_back=64 | 159/360 | 41/360 | 39/360 | 42/360 |
| analyzer_fwd_first4=64 | 283/360 | 194/360 | 183/360 | 134/360 |
| analyzer_back_first4=64 | 272/360 | 163/360 | 166/360 | 147/360 |

## b1/d/permuted: twin pairs both correct (pairs / 180)

| method | 32 (59) | 450 (449) | 1646 (1649) | 4051 (4049) |
|---|---:|---:|---:|---:|
| full | 137/180 | 73/180 | 75/180 | 89/180 |
| window=64 | 43/180 | 0/180 | 0/180 | 0/180 |
| local_global=64:first:4 | 130/180 | 0/180 | 0/180 | 0/180 |
| analyzer_fwd=64 | 43/180 | 8/180 | 3/180 | 0/180 |
| analyzer_back=64 | 68/180 | 7/180 | 6/180 | 9/180 |
| analyzer_fwd_first4=64 | 130/180 | 80/180 | 72/180 | 51/180 |
| analyzer_back_first4=64 | 124/180 | 70/180 | 69/180 | 60/180 |

### Base-program cluster intervals (95% CI)

| mode | contrast | metric | estimate [95% CI] |
|---|---|---|---:|
| full | near-far | single | +0.219 [+0.153, +0.289] |
| full | near-far | twin | +0.267 [+0.183, +0.350] |
| window=64 | near-far | single | +0.253 [+0.181, +0.325] |
| window=64 | near-far | twin | +0.239 [+0.172, +0.306] |
| local_global=64:first:4 | near-far | single | +0.714 [+0.656, +0.769] |
| local_global=64:first:4 | near-far | twin | +0.722 [+0.656, +0.783] |
| analyzer_fwd=64 | near-far | single | +0.267 [+0.200, +0.331] |
| analyzer_fwd=64 | near-far | twin | +0.239 [+0.172, +0.306] |
| analyzer_back=64 | near-far | single | +0.325 [+0.256, +0.397] |
| analyzer_back=64 | near-far | twin | +0.328 [+0.261, +0.400] |
| analyzer_fwd_first4=64 | near-far | single | +0.414 [+0.344, +0.481] |
| analyzer_fwd_first4=64 | near-far | twin | +0.439 [+0.356, +0.517] |
| analyzer_back_first4=64 | near-far | single | +0.347 [+0.286, +0.408] |
| analyzer_back_first4=64 | near-far | twin | +0.356 [+0.283, +0.433] |
| analyzer_fwd=64 | analyzer-window@4051 | single | -0.014 [-0.036, +0.006] |
| analyzer_fwd=64 | analyzer-window@4051 | twin | +0.000 [+0.000, +0.000] |
| analyzer_back=64 | analyzer-window@4051 | single | +0.042 [-0.003, +0.089] |
| analyzer_back=64 | analyzer-window@4051 | twin | +0.050 [+0.017, +0.083] |
| analyzer_fwd_first4=64 | analyzer-window@4051 | single | +0.297 [+0.225, +0.367] |
| analyzer_fwd_first4=64 | analyzer-window@4051 | twin | +0.283 [+0.222, +0.350] |
| analyzer_back_first4=64 | analyzer-window@4051 | single | +0.333 [+0.264, +0.403] |
| analyzer_back_first4=64 | analyzer-window@4051 | twin | +0.333 [+0.272, +0.394] |

# Batch b2

## b2/n/original: main (correct / 360)

| method | 32 (59) | 450 (449) | 1646 (1649) | 4051 (4049) |
|---|---:|---:|---:|---:|
| full | 125/360 | 269/360 | 241/360 | 247/360 |
| window=64 | 182/360 | 39/360 | 39/360 | 39/360 |
| local_global=64:first:4 | 135/360 | 39/360 | 42/360 | 39/360 |
| analyzer_fwd=64 | 182/360 | 119/360 | 56/360 | 32/360 |
| analyzer_back=64 | 180/360 | 173/360 | 139/360 | 70/360 |
| analyzer_fwd_first4=64 | 135/360 | 173/360 | 153/360 | 143/360 |
| analyzer_back_first4=64 | 59/360 | 100/360 | 99/360 | 101/360 |

## b2/n/original: twin pairs both correct (pairs / 180)

| method | 32 (59) | 450 (449) | 1646 (1649) | 4051 (4049) |
|---|---:|---:|---:|---:|
| full | 31/180 | 119/180 | 101/180 | 114/180 |
| window=64 | 59/180 | 0/180 | 0/180 | 0/180 |
| local_global=64:first:4 | 43/180 | 0/180 | 0/180 | 0/180 |
| analyzer_fwd=64 | 59/180 | 40/180 | 10/180 | 3/180 |
| analyzer_back=64 | 59/180 | 66/180 | 50/180 | 16/180 |
| analyzer_fwd_first4=64 | 43/180 | 59/180 | 57/180 | 55/180 |
| analyzer_back_first4=64 | 18/180 | 40/180 | 39/180 | 36/180 |

### Base-program cluster intervals (95% CI)

| mode | contrast | metric | estimate [95% CI] |
|---|---|---|---:|
| full | near-far | single | -0.339 [-0.422, -0.258] |
| full | near-far | twin | -0.461 [-0.556, -0.372] |
| window=64 | near-far | single | +0.397 [+0.325, +0.472] |
| window=64 | near-far | twin | +0.328 [+0.244, +0.411] |
| local_global=64:first:4 | near-far | single | +0.267 [+0.194, +0.342] |
| local_global=64:first:4 | near-far | twin | +0.239 [+0.172, +0.306] |
| analyzer_fwd=64 | near-far | single | +0.417 [+0.347, +0.483] |
| analyzer_fwd=64 | near-far | twin | +0.311 [+0.228, +0.394] |
| analyzer_back=64 | near-far | single | +0.306 [+0.236, +0.375] |
| analyzer_back=64 | near-far | twin | +0.239 [+0.156, +0.322] |
| analyzer_fwd_first4=64 | near-far | single | -0.022 [-0.094, +0.050] |
| analyzer_fwd_first4=64 | near-far | twin | -0.067 [-0.150, +0.017] |
| analyzer_back_first4=64 | near-far | single | -0.117 [-0.175, -0.058] |
| analyzer_back_first4=64 | near-far | twin | -0.100 [-0.161, -0.039] |
| analyzer_fwd=64 | analyzer-window@4051 | single | -0.019 [-0.058, +0.017] |
| analyzer_fwd=64 | analyzer-window@4051 | twin | +0.017 [+0.000, +0.039] |
| analyzer_back=64 | analyzer-window@4051 | single | +0.086 [+0.031, +0.144] |
| analyzer_back=64 | analyzer-window@4051 | twin | +0.089 [+0.044, +0.139] |
| analyzer_fwd_first4=64 | analyzer-window@4051 | single | +0.289 [+0.222, +0.356] |
| analyzer_fwd_first4=64 | analyzer-window@4051 | twin | +0.306 [+0.239, +0.372] |
| analyzer_back_first4=64 | analyzer-window@4051 | single | +0.172 [+0.117, +0.228] |
| analyzer_back_first4=64 | analyzer-window@4051 | twin | +0.200 [+0.150, +0.250] |

## b2/n/defslot: main (correct / 360)

| method | 32 (59) | 450 (449) | 1646 (1649) | 4051 (4049) |
|---|---:|---:|---:|---:|
| full | 83/360 | 59/360 | 63/360 | 64/360 |
| window=64 | 181/360 | 30/360 | 34/360 | 40/360 |
| local_global=64:first:4 | 158/360 | 39/360 | 39/360 | 42/360 |
| analyzer_fwd=64 | 181/360 | 43/360 | 22/360 | 16/360 |
| analyzer_back=64 | 202/360 | 55/360 | 37/360 | 15/360 |
| analyzer_fwd_first4=64 | 158/360 | 20/360 | 12/360 | 4/360 |
| analyzer_back_first4=64 | 95/360 | 3/360 | 9/360 | 1/360 |

## b2/n/defslot: twin pairs both correct (pairs / 180)

| method | 32 (59) | 450 (449) | 1646 (1649) | 4051 (4049) |
|---|---:|---:|---:|---:|
| full | 18/180 | 9/180 | 5/180 | 9/180 |
| window=64 | 63/180 | 0/180 | 0/180 | 0/180 |
| local_global=64:first:4 | 50/180 | 0/180 | 0/180 | 0/180 |
| analyzer_fwd=64 | 63/180 | 11/180 | 4/180 | 2/180 |
| analyzer_back=64 | 74/180 | 14/180 | 5/180 | 1/180 |
| analyzer_fwd_first4=64 | 50/180 | 4/180 | 2/180 | 0/180 |
| analyzer_back_first4=64 | 24/180 | 0/180 | 0/180 | 0/180 |

### Base-program cluster intervals (95% CI)

| mode | contrast | metric | estimate [95% CI] |
|---|---|---|---:|
| full | near-far | single | +0.053 [-0.011, +0.117] |
| full | near-far | twin | +0.050 [-0.006, +0.106] |
| window=64 | near-far | single | +0.392 [+0.311, +0.469] |
| window=64 | near-far | twin | +0.350 [+0.278, +0.428] |
| local_global=64:first:4 | near-far | single | +0.322 [+0.258, +0.381] |
| local_global=64:first:4 | near-far | twin | +0.278 [+0.217, +0.339] |
| analyzer_fwd=64 | near-far | single | +0.458 [+0.392, +0.528] |
| analyzer_fwd=64 | near-far | twin | +0.339 [+0.267, +0.417] |
| analyzer_back=64 | near-far | single | +0.519 [+0.450, +0.586] |
| analyzer_back=64 | near-far | twin | +0.406 [+0.322, +0.489] |
| analyzer_fwd_first4=64 | near-far | single | +0.428 [+0.369, +0.486] |
| analyzer_fwd_first4=64 | near-far | twin | +0.278 [+0.217, +0.339] |
| analyzer_back_first4=64 | near-far | single | +0.261 [+0.217, +0.308] |
| analyzer_back_first4=64 | near-far | twin | +0.133 [+0.089, +0.178] |
| analyzer_fwd=64 | analyzer-window@4051 | single | -0.067 [-0.103, -0.028] |
| analyzer_fwd=64 | analyzer-window@4051 | twin | +0.011 [+0.000, +0.028] |
| analyzer_back=64 | analyzer-window@4051 | single | -0.069 [-0.103, -0.036] |
| analyzer_back=64 | analyzer-window@4051 | twin | +0.006 [+0.000, +0.017] |
| analyzer_fwd_first4=64 | analyzer-window@4051 | single | -0.100 [-0.128, -0.072] |
| analyzer_fwd_first4=64 | analyzer-window@4051 | twin | +0.000 [+0.000, +0.000] |
| analyzer_back_first4=64 | analyzer-window@4051 | single | -0.108 [-0.136, -0.081] |
| analyzer_back_first4=64 | analyzer-window@4051 | twin | +0.000 [+0.000, +0.000] |

## b2/n/permuted: main (correct / 360)

| method | 32 (59) | 450 (449) | 1646 (1649) | 4051 (4049) |
|---|---:|---:|---:|---:|
| full | 211/360 | 124/360 | 97/360 | 101/360 |
| window=64 | 108/360 | 41/360 | 42/360 | 41/360 |
| local_global=64:first:4 | 147/360 | 43/360 | 43/360 | 43/360 |
| analyzer_fwd=64 | 108/360 | 37/360 | 25/360 | 23/360 |
| analyzer_back=64 | 183/360 | 56/360 | 43/360 | 29/360 |
| analyzer_fwd_first4=64 | 147/360 | 69/360 | 57/360 | 42/360 |
| analyzer_back_first4=64 | 141/360 | 89/360 | 64/360 | 24/360 |

## b2/n/permuted: twin pairs both correct (pairs / 180)

| method | 32 (59) | 450 (449) | 1646 (1649) | 4051 (4049) |
|---|---:|---:|---:|---:|
| full | 87/180 | 39/180 | 24/180 | 28/180 |
| window=64 | 37/180 | 0/180 | 0/180 | 0/180 |
| local_global=64:first:4 | 52/180 | 0/180 | 0/180 | 0/180 |
| analyzer_fwd=64 | 37/180 | 8/180 | 2/180 | 0/180 |
| analyzer_back=64 | 68/180 | 15/180 | 13/180 | 7/180 |
| analyzer_fwd_first4=64 | 52/180 | 17/180 | 15/180 | 12/180 |
| analyzer_back_first4=64 | 55/180 | 27/180 | 19/180 | 5/180 |

### Base-program cluster intervals (95% CI)

| mode | contrast | metric | estimate [95% CI] |
|---|---|---|---:|
| full | near-far | single | +0.306 [+0.228, +0.381] |
| full | near-far | twin | +0.328 [+0.239, +0.411] |
| window=64 | near-far | single | +0.186 [+0.114, +0.261] |
| window=64 | near-far | twin | +0.206 [+0.139, +0.278] |
| local_global=64:first:4 | near-far | single | +0.289 [+0.217, +0.358] |
| local_global=64:first:4 | near-far | twin | +0.289 [+0.217, +0.356] |
| analyzer_fwd=64 | near-far | single | +0.236 [+0.169, +0.303] |
| analyzer_fwd=64 | near-far | twin | +0.206 [+0.139, +0.278] |
| analyzer_back=64 | near-far | single | +0.428 [+0.361, +0.494] |
| analyzer_back=64 | near-far | twin | +0.339 [+0.261, +0.417] |
| analyzer_fwd_first4=64 | near-far | single | +0.292 [+0.225, +0.361] |
| analyzer_fwd_first4=64 | near-far | twin | +0.222 [+0.150, +0.294] |
| analyzer_back_first4=64 | near-far | single | +0.325 [+0.258, +0.397] |
| analyzer_back_first4=64 | near-far | twin | +0.278 [+0.211, +0.350] |
| analyzer_fwd=64 | analyzer-window@4051 | single | -0.050 [-0.078, -0.022] |
| analyzer_fwd=64 | analyzer-window@4051 | twin | +0.000 [+0.000, +0.000] |
| analyzer_back=64 | analyzer-window@4051 | single | -0.033 [-0.072, +0.008] |
| analyzer_back=64 | analyzer-window@4051 | twin | +0.039 [+0.017, +0.072] |
| analyzer_fwd_first4=64 | analyzer-window@4051 | single | +0.003 [-0.044, +0.053] |
| analyzer_fwd_first4=64 | analyzer-window@4051 | twin | +0.067 [+0.028, +0.106] |
| analyzer_back_first4=64 | analyzer-window@4051 | single | -0.047 [-0.089, -0.003] |
| analyzer_back_first4=64 | analyzer-window@4051 | twin | +0.028 [+0.006, +0.056] |

## b2/d/original: main (correct / 360)

| method | 32 (59) | 450 (449) | 1646 (1649) | 4051 (4049) |
|---|---:|---:|---:|---:|
| full | 344/360 | 261/360 | 248/360 | 308/360 |
| window=64 | 189/360 | 34/360 | 35/360 | 36/360 |
| local_global=64:first:4 | 310/360 | 49/360 | 50/360 | 50/360 |
| analyzer_fwd=64 | 189/360 | 49/360 | 51/360 | 33/360 |
| analyzer_back=64 | 148/360 | 44/360 | 62/360 | 62/360 |
| analyzer_fwd_first4=64 | 310/360 | 224/360 | 191/360 | 221/360 |
| analyzer_back_first4=64 | 308/360 | 149/360 | 142/360 | 245/360 |

## b2/d/original: twin pairs both correct (pairs / 180)

| method | 32 (59) | 450 (449) | 1646 (1649) | 4051 (4049) |
|---|---:|---:|---:|---:|
| full | 164/180 | 111/180 | 107/180 | 147/180 |
| window=64 | 71/180 | 0/180 | 0/180 | 0/180 |
| local_global=64:first:4 | 141/180 | 0/180 | 0/180 | 0/180 |
| analyzer_fwd=64 | 71/180 | 9/180 | 8/180 | 1/180 |
| analyzer_back=64 | 51/180 | 6/180 | 14/180 | 10/180 |
| analyzer_fwd_first4=64 | 141/180 | 88/180 | 77/180 | 84/180 |
| analyzer_back_first4=64 | 139/180 | 61/180 | 61/180 | 97/180 |

### Base-program cluster intervals (95% CI)

| mode | contrast | metric | estimate [95% CI] |
|---|---|---|---:|
| full | near-far | single | +0.100 [+0.053, +0.150] |
| full | near-far | twin | +0.094 [+0.028, +0.156] |
| window=64 | near-far | single | +0.425 [+0.339, +0.508] |
| window=64 | near-far | twin | +0.394 [+0.317, +0.472] |
| local_global=64:first:4 | near-far | single | +0.722 [+0.667, +0.778] |
| local_global=64:first:4 | near-far | twin | +0.783 [+0.711, +0.850] |
| analyzer_fwd=64 | near-far | single | +0.433 [+0.356, +0.511] |
| analyzer_fwd=64 | near-far | twin | +0.389 [+0.311, +0.467] |
| analyzer_back=64 | near-far | single | +0.239 [+0.158, +0.319] |
| analyzer_back=64 | near-far | twin | +0.228 [+0.150, +0.306] |
| analyzer_fwd_first4=64 | near-far | single | +0.247 [+0.200, +0.294] |
| analyzer_fwd_first4=64 | near-far | twin | +0.317 [+0.256, +0.372] |
| analyzer_back_first4=64 | near-far | single | +0.175 [+0.128, +0.222] |
| analyzer_back_first4=64 | near-far | twin | +0.233 [+0.167, +0.300] |
| analyzer_fwd=64 | analyzer-window@4051 | single | -0.008 [-0.042, +0.025] |
| analyzer_fwd=64 | analyzer-window@4051 | twin | +0.006 [+0.000, +0.017] |
| analyzer_back=64 | analyzer-window@4051 | single | +0.072 [+0.022, +0.122] |
| analyzer_back=64 | analyzer-window@4051 | twin | +0.056 [+0.022, +0.094] |
| analyzer_fwd_first4=64 | analyzer-window@4051 | single | +0.514 [+0.456, +0.572] |
| analyzer_fwd_first4=64 | analyzer-window@4051 | twin | +0.467 [+0.400, +0.533] |
| analyzer_back_first4=64 | analyzer-window@4051 | single | +0.581 [+0.522, +0.642] |
| analyzer_back_first4=64 | analyzer-window@4051 | twin | +0.539 [+0.472, +0.606] |

## b2/d/defslot: main (correct / 360)

| method | 32 (59) | 450 (449) | 1646 (1649) | 4051 (4049) |
|---|---:|---:|---:|---:|
| full | 317/360 | 157/360 | 157/360 | 305/360 |
| window=64 | 167/360 | 38/360 | 37/360 | 36/360 |
| local_global=64:first:4 | 316/360 | 39/360 | 36/360 | 42/360 |
| analyzer_fwd=64 | 167/360 | 49/360 | 60/360 | 31/360 |
| analyzer_back=64 | 192/360 | 37/360 | 61/360 | 65/360 |
| analyzer_fwd_first4=64 | 316/360 | 223/360 | 142/360 | 174/360 |
| analyzer_back_first4=64 | 294/360 | 163/360 | 136/360 | 218/360 |

## b2/d/defslot: twin pairs both correct (pairs / 180)

| method | 32 (59) | 450 (449) | 1646 (1649) | 4051 (4049) |
|---|---:|---:|---:|---:|
| full | 147/180 | 65/180 | 70/180 | 143/180 |
| window=64 | 59/180 | 0/180 | 0/180 | 0/180 |
| local_global=64:first:4 | 144/180 | 0/180 | 0/180 | 0/180 |
| analyzer_fwd=64 | 59/180 | 5/180 | 11/180 | 1/180 |
| analyzer_back=64 | 67/180 | 1/180 | 8/180 | 13/180 |
| analyzer_fwd_first4=64 | 144/180 | 94/180 | 58/180 | 70/180 |
| analyzer_back_first4=64 | 127/180 | 76/180 | 54/180 | 94/180 |

### Base-program cluster intervals (95% CI)

| mode | contrast | metric | estimate [95% CI] |
|---|---|---|---:|
| full | near-far | single | +0.033 [-0.019, +0.086] |
| full | near-far | twin | +0.022 [-0.050, +0.094] |
| window=64 | near-far | single | +0.364 [+0.294, +0.433] |
| window=64 | near-far | twin | +0.328 [+0.261, +0.394] |
| local_global=64:first:4 | near-far | single | +0.761 [+0.714, +0.803] |
| local_global=64:first:4 | near-far | twin | +0.800 [+0.744, +0.850] |
| analyzer_fwd=64 | near-far | single | +0.378 [+0.311, +0.444] |
| analyzer_fwd=64 | near-far | twin | +0.322 [+0.256, +0.389] |
| analyzer_back=64 | near-far | single | +0.353 [+0.283, +0.417] |
| analyzer_back=64 | near-far | twin | +0.300 [+0.228, +0.372] |
| analyzer_fwd_first4=64 | near-far | single | +0.394 [+0.342, +0.442] |
| analyzer_fwd_first4=64 | near-far | twin | +0.411 [+0.339, +0.478] |
| analyzer_back_first4=64 | near-far | single | +0.211 [+0.156, +0.264] |
| analyzer_back_first4=64 | near-far | twin | +0.183 [+0.111, +0.250] |
| analyzer_fwd=64 | analyzer-window@4051 | single | -0.014 [-0.042, +0.014] |
| analyzer_fwd=64 | analyzer-window@4051 | twin | +0.006 [+0.000, +0.017] |
| analyzer_back=64 | analyzer-window@4051 | single | +0.081 [+0.033, +0.128] |
| analyzer_back=64 | analyzer-window@4051 | twin | +0.072 [+0.033, +0.117] |
| analyzer_fwd_first4=64 | analyzer-window@4051 | single | +0.383 [+0.331, +0.433] |
| analyzer_fwd_first4=64 | analyzer-window@4051 | twin | +0.389 [+0.339, +0.439] |
| analyzer_back_first4=64 | analyzer-window@4051 | single | +0.506 [+0.461, +0.556] |
| analyzer_back_first4=64 | analyzer-window@4051 | twin | +0.522 [+0.483, +0.561] |

## b2/d/permuted: main (correct / 360)

| method | 32 (59) | 450 (449) | 1646 (1649) | 4051 (4049) |
|---|---:|---:|---:|---:|
| full | 313/360 | 182/360 | 189/360 | 230/360 |
| window=64 | 114/360 | 37/360 | 37/360 | 39/360 |
| local_global=64:first:4 | 273/360 | 41/360 | 43/360 | 44/360 |
| analyzer_fwd=64 | 114/360 | 28/360 | 29/360 | 28/360 |
| analyzer_back=64 | 154/360 | 40/360 | 49/360 | 55/360 |
| analyzer_fwd_first4=64 | 273/360 | 208/360 | 207/360 | 139/360 |
| analyzer_back_first4=64 | 279/360 | 175/360 | 174/360 | 150/360 |

## b2/d/permuted: twin pairs both correct (pairs / 180)

| method | 32 (59) | 450 (449) | 1646 (1649) | 4051 (4049) |
|---|---:|---:|---:|---:|
| full | 148/180 | 86/180 | 83/180 | 99/180 |
| window=64 | 40/180 | 0/180 | 0/180 | 0/180 |
| local_global=64:first:4 | 126/180 | 0/180 | 0/180 | 0/180 |
| analyzer_fwd=64 | 40/180 | 3/180 | 5/180 | 1/180 |
| analyzer_back=64 | 56/180 | 2/180 | 7/180 | 13/180 |
| analyzer_fwd_first4=64 | 126/180 | 93/180 | 87/180 | 58/180 |
| analyzer_back_first4=64 | 128/180 | 75/180 | 75/180 | 61/180 |

### Base-program cluster intervals (95% CI)

| mode | contrast | metric | estimate [95% CI] |
|---|---|---|---:|
| full | near-far | single | +0.231 [+0.161, +0.300] |
| full | near-far | twin | +0.272 [+0.189, +0.356] |
| window=64 | near-far | single | +0.208 [+0.131, +0.289] |
| window=64 | near-far | twin | +0.222 [+0.161, +0.294] |
| local_global=64:first:4 | near-far | single | +0.636 [+0.578, +0.692] |
| local_global=64:first:4 | near-far | twin | +0.700 [+0.639, +0.756] |
| analyzer_fwd=64 | near-far | single | +0.239 [+0.169, +0.314] |
| analyzer_fwd=64 | near-far | twin | +0.217 [+0.150, +0.289] |
| analyzer_back=64 | near-far | single | +0.275 [+0.206, +0.339] |
| analyzer_back=64 | near-far | twin | +0.239 [+0.172, +0.306] |
| analyzer_fwd_first4=64 | near-far | single | +0.372 [+0.297, +0.442] |
| analyzer_fwd_first4=64 | near-far | twin | +0.378 [+0.294, +0.456] |
| analyzer_back_first4=64 | near-far | single | +0.358 [+0.297, +0.422] |
| analyzer_back_first4=64 | near-far | twin | +0.372 [+0.300, +0.450] |
| analyzer_fwd=64 | analyzer-window@4051 | single | -0.031 [-0.058, -0.006] |
| analyzer_fwd=64 | analyzer-window@4051 | twin | +0.006 [+0.000, +0.017] |
| analyzer_back=64 | analyzer-window@4051 | single | +0.044 [-0.006, +0.097] |
| analyzer_back=64 | analyzer-window@4051 | twin | +0.072 [+0.033, +0.117] |
| analyzer_fwd_first4=64 | analyzer-window@4051 | single | +0.278 [+0.206, +0.353] |
| analyzer_fwd_first4=64 | analyzer-window@4051 | twin | +0.322 [+0.256, +0.394] |
| analyzer_back_first4=64 | analyzer-window@4051 | single | +0.308 [+0.247, +0.372] |
| analyzer_back_first4=64 | analyzer-window@4051 | twin | +0.339 [+0.278, +0.406] |

## merged/n/original: main (correct / 720)

| method | 32 (59) | 450 (449) | 1646 (1649) | 4051 (4049) |
|---|---:|---:|---:|---:|
| full | 255/720 | 512/720 | 444/720 | 463/720 |
| window=64 | 356/720 | 78/720 | 78/720 | 78/720 |
| local_global=64:first:4 | 249/720 | 80/720 | 84/720 | 80/720 |
| analyzer_fwd=64 | 356/720 | 228/720 | 106/720 | 69/720 |
| analyzer_back=64 | 354/720 | 334/720 | 281/720 | 138/720 |
| analyzer_fwd_first4=64 | 249/720 | 341/720 | 308/720 | 270/720 |
| analyzer_back_first4=64 | 105/720 | 200/720 | 194/720 | 182/720 |

## merged/n/original: twin pairs both correct (pairs / 360)

| method | 32 (59) | 450 (449) | 1646 (1649) | 4051 (4049) |
|---|---:|---:|---:|---:|
| full | 66/360 | 227/360 | 181/360 | 208/360 |
| window=64 | 122/360 | 0/360 | 0/360 | 0/360 |
| local_global=64:first:4 | 79/360 | 0/360 | 0/360 | 0/360 |
| analyzer_fwd=64 | 122/360 | 72/360 | 18/360 | 7/360 |
| analyzer_back=64 | 124/360 | 124/360 | 96/360 | 31/360 |
| analyzer_fwd_first4=64 | 79/360 | 118/360 | 116/360 | 97/360 |
| analyzer_back_first4=64 | 29/360 | 79/360 | 72/360 | 57/360 |

### Base-program cluster intervals (95% CI)

| mode | contrast | metric | estimate [95% CI] |
|---|---|---|---:|
| full | near-far | single | -0.289 [-0.349, -0.229] |
| full | near-far | twin | -0.394 [-0.461, -0.328] |
| window=64 | near-far | single | +0.386 [+0.332, +0.439] |
| window=64 | near-far | twin | +0.339 [+0.283, +0.392] |
| local_global=64:first:4 | near-far | single | +0.235 [+0.183, +0.290] |
| local_global=64:first:4 | near-far | twin | +0.219 [+0.178, +0.267] |
| analyzer_fwd=64 | near-far | single | +0.399 [+0.350, +0.446] |
| analyzer_fwd=64 | near-far | twin | +0.319 [+0.264, +0.372] |
| analyzer_back=64 | near-far | single | +0.300 [+0.246, +0.354] |
| analyzer_back=64 | near-far | twin | +0.258 [+0.197, +0.319] |
| analyzer_fwd_first4=64 | near-far | single | -0.029 [-0.085, +0.026] |
| analyzer_fwd_first4=64 | near-far | twin | -0.050 [-0.111, +0.011] |
| analyzer_back_first4=64 | near-far | single | -0.107 [-0.146, -0.068] |
| analyzer_back_first4=64 | near-far | twin | -0.078 [-0.119, -0.036] |
| analyzer_fwd=64 | analyzer-window@4051 | single | -0.012 [-0.036, +0.014] |
| analyzer_fwd=64 | analyzer-window@4051 | twin | +0.019 [+0.006, +0.033] |
| analyzer_back=64 | analyzer-window@4051 | single | +0.083 [+0.046, +0.125] |
| analyzer_back=64 | analyzer-window@4051 | twin | +0.086 [+0.056, +0.122] |
| analyzer_fwd_first4=64 | analyzer-window@4051 | single | +0.267 [+0.219, +0.312] |
| analyzer_fwd_first4=64 | analyzer-window@4051 | twin | +0.269 [+0.225, +0.314] |
| analyzer_back_first4=64 | analyzer-window@4051 | single | +0.144 [+0.106, +0.183] |
| analyzer_back_first4=64 | analyzer-window@4051 | twin | +0.158 [+0.125, +0.194] |

## merged/n/defslot: main (correct / 720)

| method | 32 (59) | 450 (449) | 1646 (1649) | 4051 (4049) |
|---|---:|---:|---:|---:|
| full | 163/720 | 118/720 | 122/720 | 126/720 |
| window=64 | 367/720 | 59/720 | 71/720 | 70/720 |
| local_global=64:first:4 | 290/720 | 72/720 | 72/720 | 79/720 |
| analyzer_fwd=64 | 367/720 | 80/720 | 49/720 | 30/720 |
| analyzer_back=64 | 410/720 | 111/720 | 74/720 | 33/720 |
| analyzer_fwd_first4=64 | 290/720 | 46/720 | 23/720 | 9/720 |
| analyzer_back_first4=64 | 190/720 | 6/720 | 20/720 | 2/720 |

## merged/n/defslot: twin pairs both correct (pairs / 360)

| method | 32 (59) | 450 (449) | 1646 (1649) | 4051 (4049) |
|---|---:|---:|---:|---:|
| full | 36/360 | 15/360 | 12/360 | 20/360 |
| window=64 | 130/360 | 0/360 | 0/360 | 0/360 |
| local_global=64:first:4 | 96/360 | 0/360 | 0/360 | 0/360 |
| analyzer_fwd=64 | 130/360 | 20/360 | 6/360 | 2/360 |
| analyzer_back=64 | 157/360 | 29/360 | 8/360 | 1/360 |
| analyzer_fwd_first4=64 | 96/360 | 9/360 | 4/360 | 0/360 |
| analyzer_back_first4=64 | 51/360 | 0/360 | 0/360 | 0/360 |

### Base-program cluster intervals (95% CI)

| mode | contrast | metric | estimate [95% CI] |
|---|---|---|---:|
| full | near-far | single | +0.051 [+0.008, +0.096] |
| full | near-far | twin | +0.044 [+0.006, +0.083] |
| window=64 | near-far | single | +0.412 [+0.358, +0.468] |
| window=64 | near-far | twin | +0.361 [+0.311, +0.419] |
| local_global=64:first:4 | near-far | single | +0.293 [+0.250, +0.339] |
| local_global=64:first:4 | near-far | twin | +0.267 [+0.222, +0.311] |
| analyzer_fwd=64 | near-far | single | +0.468 [+0.421, +0.517] |
| analyzer_fwd=64 | near-far | twin | +0.356 [+0.306, +0.414] |
| analyzer_back=64 | near-far | single | +0.524 [+0.476, +0.571] |
| analyzer_back=64 | near-far | twin | +0.433 [+0.381, +0.489] |
| analyzer_fwd_first4=64 | near-far | single | +0.390 [+0.349, +0.433] |
| analyzer_fwd_first4=64 | near-far | twin | +0.267 [+0.222, +0.311] |
| analyzer_back_first4=64 | near-far | single | +0.261 [+0.226, +0.293] |
| analyzer_back_first4=64 | near-far | twin | +0.142 [+0.108, +0.175] |
| analyzer_fwd=64 | analyzer-window@4051 | single | -0.056 [-0.079, -0.032] |
| analyzer_fwd=64 | analyzer-window@4051 | twin | +0.006 [+0.000, +0.014] |
| analyzer_back=64 | analyzer-window@4051 | single | -0.051 [-0.072, -0.029] |
| analyzer_back=64 | analyzer-window@4051 | twin | +0.003 [+0.000, +0.008] |
| analyzer_fwd_first4=64 | analyzer-window@4051 | single | -0.085 [-0.106, -0.064] |
| analyzer_fwd_first4=64 | analyzer-window@4051 | twin | +0.000 [+0.000, +0.000] |
| analyzer_back_first4=64 | analyzer-window@4051 | single | -0.094 [-0.114, -0.076] |
| analyzer_back_first4=64 | analyzer-window@4051 | twin | +0.000 [+0.000, +0.000] |

## merged/n/permuted: main (correct / 720)

| method | 32 (59) | 450 (449) | 1646 (1649) | 4051 (4049) |
|---|---:|---:|---:|---:|
| full | 412/720 | 235/720 | 185/720 | 207/720 |
| window=64 | 199/720 | 75/720 | 75/720 | 75/720 |
| local_global=64:first:4 | 279/720 | 73/720 | 74/720 | 73/720 |
| analyzer_fwd=64 | 199/720 | 66/720 | 50/720 | 49/720 |
| analyzer_back=64 | 362/720 | 93/720 | 69/720 | 58/720 |
| analyzer_fwd_first4=64 | 279/720 | 125/720 | 98/720 | 82/720 |
| analyzer_back_first4=64 | 267/720 | 168/720 | 107/720 | 51/720 |

## merged/n/permuted: twin pairs both correct (pairs / 360)

| method | 32 (59) | 450 (449) | 1646 (1649) | 4051 (4049) |
|---|---:|---:|---:|---:|
| full | 169/360 | 76/360 | 47/360 | 59/360 |
| window=64 | 66/360 | 0/360 | 0/360 | 0/360 |
| local_global=64:first:4 | 97/360 | 0/360 | 0/360 | 0/360 |
| analyzer_fwd=64 | 66/360 | 14/360 | 7/360 | 0/360 |
| analyzer_back=64 | 140/360 | 25/360 | 18/360 | 12/360 |
| analyzer_fwd_first4=64 | 97/360 | 33/360 | 24/360 | 27/360 |
| analyzer_back_first4=64 | 103/360 | 56/360 | 32/360 | 9/360 |

### Base-program cluster intervals (95% CI)

| mode | contrast | metric | estimate [95% CI] |
|---|---|---|---:|
| full | near-far | single | +0.285 [+0.232, +0.338] |
| full | near-far | twin | +0.306 [+0.247, +0.364] |
| window=64 | near-far | single | +0.172 [+0.125, +0.222] |
| window=64 | near-far | twin | +0.183 [+0.142, +0.231] |
| local_global=64:first:4 | near-far | single | +0.286 [+0.239, +0.335] |
| local_global=64:first:4 | near-far | twin | +0.269 [+0.222, +0.314] |
| analyzer_fwd=64 | near-far | single | +0.208 [+0.164, +0.253] |
| analyzer_fwd=64 | near-far | twin | +0.183 [+0.142, +0.231] |
| analyzer_back=64 | near-far | single | +0.422 [+0.374, +0.474] |
| analyzer_back=64 | near-far | twin | +0.356 [+0.297, +0.414] |
| analyzer_fwd_first4=64 | near-far | single | +0.274 [+0.228, +0.318] |
| analyzer_fwd_first4=64 | near-far | twin | +0.194 [+0.144, +0.242] |
| analyzer_back_first4=64 | near-far | single | +0.300 [+0.256, +0.344] |
| analyzer_back_first4=64 | near-far | twin | +0.261 [+0.214, +0.308] |
| analyzer_fwd=64 | analyzer-window@4051 | single | -0.036 [-0.054, -0.018] |
| analyzer_fwd=64 | analyzer-window@4051 | twin | +0.000 [+0.000, +0.000] |
| analyzer_back=64 | analyzer-window@4051 | single | -0.024 [-0.053, +0.004] |
| analyzer_back=64 | analyzer-window@4051 | twin | +0.033 [+0.017, +0.050] |
| analyzer_fwd_first4=64 | analyzer-window@4051 | single | +0.010 [-0.028, +0.047] |
| analyzer_fwd_first4=64 | analyzer-window@4051 | twin | +0.075 [+0.047, +0.103] |
| analyzer_back_first4=64 | analyzer-window@4051 | single | -0.033 [-0.062, -0.004] |
| analyzer_back_first4=64 | analyzer-window@4051 | twin | +0.025 [+0.011, +0.042] |

## merged/d/original: main (correct / 720)

| method | 32 (59) | 450 (449) | 1646 (1649) | 4051 (4049) |
|---|---:|---:|---:|---:|
| full | 676/720 | 497/720 | 483/720 | 599/720 |
| window=64 | 372/720 | 64/720 | 68/720 | 67/720 |
| local_global=64:first:4 | 609/720 | 90/720 | 91/720 | 91/720 |
| analyzer_fwd=64 | 372/720 | 79/720 | 87/720 | 67/720 |
| analyzer_back=64 | 297/720 | 88/720 | 123/720 | 113/720 |
| analyzer_fwd_first4=64 | 609/720 | 443/720 | 386/720 | 437/720 |
| analyzer_back_first4=64 | 603/720 | 299/720 | 290/720 | 478/720 |

## merged/d/original: twin pairs both correct (pairs / 360)

| method | 32 (59) | 450 (449) | 1646 (1649) | 4051 (4049) |
|---|---:|---:|---:|---:|
| full | 319/360 | 212/360 | 205/360 | 281/360 |
| window=64 | 146/360 | 0/360 | 0/360 | 0/360 |
| local_global=64:first:4 | 275/360 | 0/360 | 0/360 | 0/360 |
| analyzer_fwd=64 | 146/360 | 16/360 | 11/360 | 1/360 |
| analyzer_back=64 | 100/360 | 13/360 | 23/360 | 15/360 |
| analyzer_fwd_first4=64 | 275/360 | 173/360 | 153/360 | 169/360 |
| analyzer_back_first4=64 | 270/360 | 125/360 | 120/360 | 187/360 |

### Base-program cluster intervals (95% CI)

| mode | contrast | metric | estimate [95% CI] |
|---|---|---|---:|
| full | near-far | single | +0.107 [+0.075, +0.142] |
| full | near-far | twin | +0.106 [+0.061, +0.150] |
| window=64 | near-far | single | +0.424 [+0.367, +0.482] |
| window=64 | near-far | twin | +0.406 [+0.350, +0.461] |
| local_global=64:first:4 | near-far | single | +0.719 [+0.682, +0.757] |
| local_global=64:first:4 | near-far | twin | +0.764 [+0.714, +0.808] |
| analyzer_fwd=64 | near-far | single | +0.424 [+0.372, +0.475] |
| analyzer_fwd=64 | near-far | twin | +0.403 [+0.350, +0.458] |
| analyzer_back=64 | near-far | single | +0.256 [+0.203, +0.310] |
| analyzer_back=64 | near-far | twin | +0.236 [+0.186, +0.292] |
| analyzer_fwd_first4=64 | near-far | single | +0.239 [+0.206, +0.271] |
| analyzer_fwd_first4=64 | near-far | twin | +0.294 [+0.253, +0.336] |
| analyzer_back_first4=64 | near-far | single | +0.174 [+0.139, +0.208] |
| analyzer_back_first4=64 | near-far | twin | +0.231 [+0.186, +0.272] |
| analyzer_fwd=64 | analyzer-window@4051 | single | +0.000 [-0.021, +0.022] |
| analyzer_fwd=64 | analyzer-window@4051 | twin | +0.003 [+0.000, +0.008] |
| analyzer_back=64 | analyzer-window@4051 | single | +0.064 [+0.031, +0.097] |
| analyzer_back=64 | analyzer-window@4051 | twin | +0.042 [+0.022, +0.064] |
| analyzer_fwd_first4=64 | analyzer-window@4051 | single | +0.514 [+0.471, +0.554] |
| analyzer_fwd_first4=64 | analyzer-window@4051 | twin | +0.469 [+0.422, +0.514] |
| analyzer_back_first4=64 | analyzer-window@4051 | single | +0.571 [+0.529, +0.612] |
| analyzer_back_first4=64 | analyzer-window@4051 | twin | +0.519 [+0.472, +0.567] |

## merged/d/defslot: main (correct / 720)

| method | 32 (59) | 450 (449) | 1646 (1649) | 4051 (4049) |
|---|---:|---:|---:|---:|
| full | 624/720 | 337/720 | 319/720 | 600/720 |
| window=64 | 323/720 | 72/720 | 72/720 | 71/720 |
| local_global=64:first:4 | 624/720 | 73/720 | 70/720 | 82/720 |
| analyzer_fwd=64 | 323/720 | 76/720 | 101/720 | 60/720 |
| analyzer_back=64 | 384/720 | 72/720 | 115/720 | 117/720 |
| analyzer_fwd_first4=64 | 624/720 | 445/720 | 282/720 | 342/720 |
| analyzer_back_first4=64 | 581/720 | 330/720 | 266/720 | 434/720 |

## merged/d/defslot: twin pairs both correct (pairs / 360)

| method | 32 (59) | 450 (449) | 1646 (1649) | 4051 (4049) |
|---|---:|---:|---:|---:|
| full | 289/360 | 144/360 | 143/360 | 275/360 |
| window=64 | 120/360 | 0/360 | 0/360 | 0/360 |
| local_global=64:first:4 | 285/360 | 0/360 | 0/360 | 0/360 |
| analyzer_fwd=64 | 120/360 | 8/360 | 17/360 | 1/360 |
| analyzer_back=64 | 137/360 | 3/360 | 16/360 | 24/360 |
| analyzer_fwd_first4=64 | 285/360 | 190/360 | 110/360 | 138/360 |
| analyzer_back_first4=64 | 250/360 | 153/360 | 105/360 | 189/360 |

### Base-program cluster intervals (95% CI)

| mode | contrast | metric | estimate [95% CI] |
|---|---|---|---:|
| full | near-far | single | +0.033 [-0.001, +0.071] |
| full | near-far | twin | +0.039 [-0.006, +0.089] |
| window=64 | near-far | single | +0.350 [+0.303, +0.400] |
| window=64 | near-far | twin | +0.333 [+0.286, +0.378] |
| local_global=64:first:4 | near-far | single | +0.753 [+0.719, +0.786] |
| local_global=64:first:4 | near-far | twin | +0.792 [+0.753, +0.831] |
| analyzer_fwd=64 | near-far | single | +0.365 [+0.321, +0.412] |
| analyzer_fwd=64 | near-far | twin | +0.331 [+0.283, +0.375] |
| analyzer_back=64 | near-far | single | +0.371 [+0.322, +0.418] |
| analyzer_back=64 | near-far | twin | +0.314 [+0.261, +0.367] |
| analyzer_fwd_first4=64 | near-far | single | +0.392 [+0.354, +0.431] |
| analyzer_fwd_first4=64 | near-far | twin | +0.408 [+0.358, +0.461] |
| analyzer_back_first4=64 | near-far | single | +0.204 [+0.164, +0.243] |
| analyzer_back_first4=64 | near-far | twin | +0.169 [+0.117, +0.219] |
| analyzer_fwd=64 | analyzer-window@4051 | single | -0.015 [-0.033, +0.003] |
| analyzer_fwd=64 | analyzer-window@4051 | twin | +0.003 [+0.000, +0.008] |
| analyzer_back=64 | analyzer-window@4051 | single | +0.064 [+0.031, +0.097] |
| analyzer_back=64 | analyzer-window@4051 | twin | +0.067 [+0.039, +0.097] |
| analyzer_fwd_first4=64 | analyzer-window@4051 | single | +0.376 [+0.336, +0.415] |
| analyzer_fwd_first4=64 | analyzer-window@4051 | twin | +0.383 [+0.344, +0.419] |
| analyzer_back_first4=64 | analyzer-window@4051 | single | +0.504 [+0.471, +0.537] |
| analyzer_back_first4=64 | analyzer-window@4051 | twin | +0.525 [+0.497, +0.556] |

## merged/d/permuted: main (correct / 720)

| method | 32 (59) | 450 (449) | 1646 (1649) | 4051 (4049) |
|---|---:|---:|---:|---:|
| full | 608/720 | 346/720 | 357/720 | 446/720 |
| window=64 | 232/720 | 65/720 | 65/720 | 66/720 |
| local_global=64:first:4 | 556/720 | 66/720 | 68/720 | 70/720 |
| analyzer_fwd=64 | 232/720 | 65/720 | 55/720 | 50/720 |
| analyzer_back=64 | 313/720 | 81/720 | 88/720 | 97/720 |
| analyzer_fwd_first4=64 | 556/720 | 402/720 | 390/720 | 273/720 |
| analyzer_back_first4=64 | 551/720 | 338/720 | 340/720 | 297/720 |

## merged/d/permuted: twin pairs both correct (pairs / 360)

| method | 32 (59) | 450 (449) | 1646 (1649) | 4051 (4049) |
|---|---:|---:|---:|---:|
| full | 285/360 | 159/360 | 158/360 | 188/360 |
| window=64 | 83/360 | 0/360 | 0/360 | 0/360 |
| local_global=64:first:4 | 256/360 | 0/360 | 0/360 | 0/360 |
| analyzer_fwd=64 | 83/360 | 11/360 | 8/360 | 1/360 |
| analyzer_back=64 | 124/360 | 9/360 | 13/360 | 22/360 |
| analyzer_fwd_first4=64 | 256/360 | 173/360 | 159/360 | 109/360 |
| analyzer_back_first4=64 | 252/360 | 145/360 | 144/360 | 121/360 |

### Base-program cluster intervals (95% CI)

| mode | contrast | metric | estimate [95% CI] |
|---|---|---|---:|
| full | near-far | single | +0.225 [+0.172, +0.275] |
| full | near-far | twin | +0.269 [+0.211, +0.328] |
| window=64 | near-far | single | +0.231 [+0.178, +0.283] |
| window=64 | near-far | twin | +0.231 [+0.186, +0.278] |
| local_global=64:first:4 | near-far | single | +0.675 [+0.632, +0.714] |
| local_global=64:first:4 | near-far | twin | +0.711 [+0.667, +0.756] |
| analyzer_fwd=64 | near-far | single | +0.253 [+0.204, +0.300] |
| analyzer_fwd=64 | near-far | twin | +0.228 [+0.183, +0.275] |
| analyzer_back=64 | near-far | single | +0.300 [+0.249, +0.347] |
| analyzer_back=64 | near-far | twin | +0.283 [+0.231, +0.331] |
| analyzer_fwd_first4=64 | near-far | single | +0.393 [+0.343, +0.440] |
| analyzer_fwd_first4=64 | near-far | twin | +0.408 [+0.350, +0.467] |
| analyzer_back_first4=64 | near-far | single | +0.353 [+0.308, +0.397] |
| analyzer_back_first4=64 | near-far | twin | +0.364 [+0.308, +0.417] |
| analyzer_fwd=64 | analyzer-window@4051 | single | -0.022 [-0.040, -0.006] |
| analyzer_fwd=64 | analyzer-window@4051 | twin | +0.003 [+0.000, +0.008] |
| analyzer_back=64 | analyzer-window@4051 | single | +0.043 [+0.008, +0.079] |
| analyzer_back=64 | analyzer-window@4051 | twin | +0.061 [+0.036, +0.089] |
| analyzer_fwd_first4=64 | analyzer-window@4051 | single | +0.287 [+0.239, +0.339] |
| analyzer_fwd_first4=64 | analyzer-window@4051 | twin | +0.303 [+0.256, +0.350] |
| analyzer_back_first4=64 | analyzer-window@4051 | single | +0.321 [+0.275, +0.367] |
| analyzer_back_first4=64 | analyzer-window@4051 | twin | +0.336 [+0.292, +0.381] |

# Numbering effects (paired by base)

| scope | naming | mode | group | defslot-original single | permuted-original single | defslot-original twin | permuted-original twin |
|---|---|---|---:|---:|---:|---:|---:|
| b1 | n | full | 32 | -0.139 [-0.197, -0.086] | +0.197 [+0.117, +0.278] | -0.094 [-0.150, -0.044] | +0.261 [+0.172, +0.344] |
| b1 | n | full | 450 | -0.511 [-0.578, -0.442] | -0.367 [-0.444, -0.294] | -0.567 [-0.639, -0.494] | -0.394 [-0.483, -0.311] |
| b1 | n | full | 1646 | -0.400 [-0.481, -0.319] | -0.319 [-0.394, -0.239] | -0.406 [-0.494, -0.322] | -0.317 [-0.406, -0.228] |
| b1 | n | full | 4051 | -0.428 [-0.506, -0.347] | -0.306 [-0.383, -0.225] | -0.461 [-0.550, -0.378] | -0.350 [-0.439, -0.261] |
| b1 | n | window=64 | 32 | +0.033 [-0.014, +0.081] | -0.231 [-0.308, -0.153] | +0.022 [-0.044, +0.089] | -0.189 [-0.261, -0.111] |
| b1 | n | window=64 | 450 | -0.028 [-0.058, +0.003] | -0.014 [-0.053, +0.022] | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] |
| b1 | n | window=64 | 1646 | -0.006 [-0.036, +0.025] | -0.017 [-0.056, +0.019] | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] |
| b1 | n | window=64 | 4051 | -0.025 [-0.058, +0.006] | -0.014 [-0.053, +0.022] | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] |
| b1 | n | analyzer_fwd=64 | 32 | +0.033 [-0.014, +0.081] | -0.231 [-0.308, -0.153] | +0.022 [-0.044, +0.089] | -0.189 [-0.261, -0.111] |
| b1 | n | analyzer_fwd=64 | 450 | -0.200 [-0.256, -0.142] | -0.222 [-0.286, -0.161] | -0.128 [-0.189, -0.072] | -0.144 [-0.206, -0.089] |
| b1 | n | analyzer_fwd=64 | 1646 | -0.064 [-0.106, -0.025] | -0.069 [-0.119, -0.022] | -0.033 [-0.061, -0.011] | -0.017 [-0.050, +0.017] |
| b1 | n | analyzer_fwd=64 | 4051 | -0.064 [-0.103, -0.031] | -0.031 [-0.072, +0.008] | -0.022 [-0.044, -0.006] | -0.022 [-0.044, -0.006] |
| b1 | n | analyzer_back=64 | 32 | +0.094 [+0.039, +0.150] | +0.014 [-0.058, +0.089] | +0.100 [+0.028, +0.167] | +0.039 [-0.050, +0.122] |
| b1 | n | analyzer_back=64 | 450 | -0.292 [-0.358, -0.225] | -0.344 [-0.422, -0.269] | -0.239 [-0.311, -0.167] | -0.267 [-0.350, -0.189] |
| b1 | n | analyzer_back=64 | 1646 | -0.292 [-0.350, -0.233] | -0.322 [-0.386, -0.256] | -0.239 [-0.306, -0.178] | -0.228 [-0.294, -0.161] |
| b1 | n | analyzer_back=64 | 4051 | -0.139 [-0.192, -0.089] | -0.108 [-0.164, -0.056] | -0.083 [-0.133, -0.039] | -0.056 [-0.111, -0.006] |
| b1 | n | analyzer_fwd_first4=64 | 32 | +0.050 [+0.000, +0.103] | +0.050 [-0.022, +0.125] | +0.056 [-0.006, +0.122] | +0.050 [-0.022, +0.122] |
| b1 | n | analyzer_fwd_first4=64 | 450 | -0.394 [-0.456, -0.336] | -0.311 [-0.372, -0.247] | -0.300 [-0.367, -0.239] | -0.239 [-0.306, -0.172] |
| b1 | n | analyzer_fwd_first4=64 | 1646 | -0.400 [-0.450, -0.347] | -0.317 [-0.378, -0.253] | -0.317 [-0.372, -0.261] | -0.278 [-0.333, -0.217] |
| b1 | n | analyzer_fwd_first4=64 | 4051 | -0.339 [-0.397, -0.283] | -0.242 [-0.300, -0.183] | -0.233 [-0.289, -0.178] | -0.150 [-0.211, -0.089] |
| b1 | n | analyzer_back_first4=64 | 32 | +0.136 [+0.094, +0.178] | +0.222 [+0.158, +0.286] | +0.089 [+0.044, +0.133] | +0.206 [+0.139, +0.267] |
| b1 | n | analyzer_back_first4=64 | 450 | -0.269 [-0.317, -0.222] | -0.058 [-0.125, +0.008] | -0.217 [-0.267, -0.167] | -0.056 [-0.128, +0.017] |
| b1 | n | analyzer_back_first4=64 | 1646 | -0.233 [-0.281, -0.189] | -0.144 [-0.197, -0.097] | -0.183 [-0.233, -0.133] | -0.111 [-0.167, -0.056] |
| b1 | n | analyzer_back_first4=64 | 4051 | -0.222 [-0.267, -0.181] | -0.150 [-0.200, -0.103] | -0.117 [-0.161, -0.072] | -0.094 [-0.139, -0.050] |
| b1 | d | full | 32 | -0.069 [-0.106, -0.033] | -0.103 [-0.161, -0.050] | -0.072 [-0.128, -0.017] | -0.100 [-0.172, -0.033] |
| b1 | d | full | 450 | -0.156 [-0.219, -0.092] | -0.200 [-0.283, -0.122] | -0.122 [-0.200, -0.044] | -0.156 [-0.239, -0.078] |
| b1 | d | full | 1646 | -0.203 [-0.269, -0.139] | -0.186 [-0.261, -0.117] | -0.139 [-0.217, -0.067] | -0.128 [-0.211, -0.050] |
| b1 | d | full | 4051 | +0.011 [-0.050, +0.069] | -0.208 [-0.281, -0.142] | -0.011 [-0.089, +0.061] | -0.250 [-0.333, -0.172] |
| b1 | d | window=64 | 32 | -0.075 [-0.119, -0.031] | -0.181 [-0.247, -0.108] | -0.078 [-0.128, -0.028] | -0.178 [-0.261, -0.094] |
| b1 | d | window=64 | 450 | +0.011 [-0.011, +0.036] | -0.006 [-0.033, +0.022] | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] |
| b1 | d | window=64 | 1646 | +0.006 [-0.011, +0.022] | -0.014 [-0.042, +0.014] | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] |
| b1 | d | window=64 | 4051 | +0.011 [-0.008, +0.031] | -0.011 [-0.039, +0.017] | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] |
| b1 | d | analyzer_fwd=64 | 32 | -0.075 [-0.119, -0.031] | -0.181 [-0.247, -0.108] | -0.078 [-0.128, -0.028] | -0.178 [-0.261, -0.094] |
| b1 | d | analyzer_fwd=64 | 450 | -0.008 [-0.044, +0.025] | +0.019 [-0.022, +0.061] | -0.022 [-0.050, +0.000] | +0.006 [-0.033, +0.044] |
| b1 | d | analyzer_fwd=64 | 1646 | +0.014 [-0.008, +0.036] | -0.028 [-0.067, +0.014] | +0.017 [-0.006, +0.044] | +0.000 [-0.028, +0.028] |
| b1 | d | analyzer_fwd=64 | 4051 | -0.014 [-0.033, +0.006] | -0.033 [-0.064, -0.003] | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] |
| b1 | d | analyzer_back=64 | 32 | +0.119 [+0.067, +0.169] | +0.028 [-0.044, +0.097] | +0.117 [+0.056, +0.183] | +0.106 [+0.028, +0.183] |
| b1 | d | analyzer_back=64 | 450 | -0.025 [-0.053, +0.003] | -0.008 [-0.053, +0.036] | -0.028 [-0.056, -0.006] | +0.000 [-0.039, +0.033] |
| b1 | d | analyzer_back=64 | 1646 | -0.019 [-0.047, +0.008] | -0.061 [-0.111, -0.014] | -0.006 [-0.028, +0.011] | -0.017 [-0.056, +0.017] |
| b1 | d | analyzer_back=64 | 4051 | +0.003 [-0.031, +0.039] | -0.025 [-0.075, +0.022] | +0.033 [+0.000, +0.072] | +0.022 [-0.006, +0.050] |
| b1 | d | analyzer_fwd_first4=64 | 32 | +0.025 [-0.017, +0.067] | -0.044 [-0.114, +0.019] | +0.039 [-0.017, +0.100] | -0.022 [-0.106, +0.067] |
| b1 | d | analyzer_fwd_first4=64 | 450 | +0.008 [-0.033, +0.050] | -0.069 [-0.133, +0.000] | +0.061 [+0.006, +0.122] | -0.028 [-0.106, +0.056] |
| b1 | d | analyzer_fwd_first4=64 | 1646 | -0.153 [-0.200, -0.103] | -0.033 [-0.106, +0.036] | -0.133 [-0.200, -0.067] | -0.022 [-0.106, +0.056] |
| b1 | d | analyzer_fwd_first4=64 | 4051 | -0.133 [-0.183, -0.083] | -0.228 [-0.297, -0.161] | -0.094 [-0.161, -0.022] | -0.189 [-0.267, -0.111] |
| b1 | d | analyzer_back_first4=64 | 32 | -0.022 [-0.069, +0.028] | -0.064 [-0.133, +0.000] | -0.044 [-0.111, +0.022] | -0.039 [-0.133, +0.050] |
| b1 | d | analyzer_back_first4=64 | 450 | +0.047 [+0.014, +0.081] | +0.036 [-0.028, +0.100] | +0.072 [+0.017, +0.128] | +0.033 [-0.044, +0.111] |
| b1 | d | analyzer_back_first4=64 | 1646 | -0.050 [-0.094, -0.011] | +0.050 [-0.008, +0.108] | -0.044 [-0.111, +0.017] | +0.056 [-0.017, +0.128] |
| b1 | d | analyzer_back_first4=64 | 4051 | -0.047 [-0.089, -0.006] | -0.239 [-0.311, -0.169] | +0.028 [-0.033, +0.089] | -0.167 [-0.256, -0.083] |
| b2 | n | full | 32 | -0.117 [-0.172, -0.058] | +0.239 [+0.153, +0.319] | -0.072 [-0.139, -0.011] | +0.311 [+0.211, +0.406] |
| b2 | n | full | 450 | -0.583 [-0.642, -0.522] | -0.403 [-0.481, -0.328] | -0.611 [-0.689, -0.533] | -0.444 [-0.539, -0.350] |
| b2 | n | full | 1646 | -0.494 [-0.564, -0.419] | -0.400 [-0.481, -0.317] | -0.533 [-0.617, -0.444] | -0.428 [-0.522, -0.339] |
| b2 | n | full | 4051 | -0.508 [-0.586, -0.431] | -0.406 [-0.494, -0.325] | -0.583 [-0.661, -0.500] | -0.478 [-0.572, -0.383] |
| b2 | n | window=64 | 32 | -0.003 [-0.053, +0.044] | -0.206 [-0.286, -0.125] | +0.022 [-0.044, +0.094] | -0.122 [-0.217, -0.028] |
| b2 | n | window=64 | 450 | -0.025 [-0.053, +0.003] | +0.006 [-0.028, +0.039] | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] |
| b2 | n | window=64 | 1646 | -0.014 [-0.047, +0.019] | +0.008 [-0.025, +0.042] | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] |
| b2 | n | window=64 | 4051 | +0.003 [-0.031, +0.036] | +0.006 [-0.028, +0.039] | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] |
| b2 | n | analyzer_fwd=64 | 32 | -0.003 [-0.053, +0.044] | -0.206 [-0.286, -0.125] | +0.022 [-0.044, +0.094] | -0.122 [-0.217, -0.028] |
| b2 | n | analyzer_fwd=64 | 450 | -0.211 [-0.275, -0.150] | -0.228 [-0.292, -0.167] | -0.161 [-0.233, -0.094] | -0.178 [-0.244, -0.117] |
| b2 | n | analyzer_fwd=64 | 1646 | -0.094 [-0.144, -0.047] | -0.086 [-0.139, -0.036] | -0.033 [-0.072, +0.006] | -0.044 [-0.078, -0.017] |
| b2 | n | analyzer_fwd=64 | 4051 | -0.044 [-0.072, -0.019] | -0.025 [-0.058, +0.008] | -0.006 [-0.017, +0.000] | -0.017 [-0.039, +0.000] |
| b2 | n | analyzer_back=64 | 32 | +0.061 [+0.011, +0.117] | +0.008 [-0.067, +0.083] | +0.083 [+0.011, +0.156] | +0.050 [-0.044, +0.144] |
| b2 | n | analyzer_back=64 | 450 | -0.328 [-0.389, -0.264] | -0.325 [-0.394, -0.258] | -0.289 [-0.361, -0.217] | -0.283 [-0.356, -0.211] |
| b2 | n | analyzer_back=64 | 1646 | -0.283 [-0.353, -0.217] | -0.267 [-0.339, -0.200] | -0.250 [-0.322, -0.178] | -0.206 [-0.283, -0.133] |
| b2 | n | analyzer_back=64 | 4051 | -0.153 [-0.200, -0.108] | -0.114 [-0.167, -0.064] | -0.083 [-0.133, -0.039] | -0.050 [-0.100, -0.006] |
| b2 | n | analyzer_fwd_first4=64 | 32 | +0.064 [+0.025, +0.103] | +0.033 [-0.039, +0.108] | +0.039 [-0.011, +0.089] | +0.050 [-0.033, +0.133] |
| b2 | n | analyzer_fwd_first4=64 | 450 | -0.425 [-0.478, -0.372] | -0.289 [-0.344, -0.233] | -0.306 [-0.361, -0.250] | -0.233 [-0.289, -0.172] |
| b2 | n | analyzer_fwd_first4=64 | 1646 | -0.392 [-0.458, -0.322] | -0.267 [-0.333, -0.194] | -0.306 [-0.372, -0.239] | -0.233 [-0.300, -0.161] |
| b2 | n | analyzer_fwd_first4=64 | 4051 | -0.386 [-0.450, -0.325] | -0.281 [-0.347, -0.214] | -0.306 [-0.372, -0.239] | -0.239 [-0.311, -0.172] |
| b2 | n | analyzer_back_first4=64 | 32 | +0.100 [+0.061, +0.139] | +0.228 [+0.164, +0.292] | +0.033 [-0.006, +0.072] | +0.206 [+0.139, +0.272] |
| b2 | n | analyzer_back_first4=64 | 450 | -0.269 [-0.314, -0.222] | -0.031 [-0.089, +0.031] | -0.222 [-0.272, -0.167] | -0.072 [-0.139, -0.011] |
| b2 | n | analyzer_back_first4=64 | 1646 | -0.250 [-0.297, -0.200] | -0.097 [-0.156, -0.039] | -0.217 [-0.267, -0.167] | -0.111 [-0.172, -0.050] |
| b2 | n | analyzer_back_first4=64 | 4051 | -0.278 [-0.331, -0.228] | -0.214 [-0.267, -0.158] | -0.200 [-0.250, -0.150] | -0.172 [-0.228, -0.117] |
| b2 | d | full | 32 | -0.075 [-0.108, -0.044] | -0.086 [-0.139, -0.039] | -0.094 [-0.150, -0.039] | -0.089 [-0.161, -0.017] |
| b2 | d | full | 450 | -0.289 [-0.353, -0.219] | -0.219 [-0.292, -0.142] | -0.256 [-0.339, -0.167] | -0.139 [-0.222, -0.044] |
| b2 | d | full | 1646 | -0.253 [-0.319, -0.189] | -0.164 [-0.231, -0.097] | -0.206 [-0.283, -0.128] | -0.133 [-0.211, -0.056] |
| b2 | d | full | 4051 | -0.008 [-0.058, +0.042] | -0.217 [-0.292, -0.147] | -0.022 [-0.089, +0.044] | -0.267 [-0.350, -0.183] |
| b2 | d | window=64 | 32 | -0.061 [-0.100, -0.019] | -0.208 [-0.283, -0.139] | -0.067 [-0.122, -0.011] | -0.172 [-0.250, -0.100] |
| b2 | d | window=64 | 450 | +0.011 [-0.011, +0.033] | +0.008 [-0.017, +0.033] | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] |
| b2 | d | window=64 | 1646 | +0.006 [-0.014, +0.025] | +0.006 [-0.019, +0.031] | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] |
| b2 | d | window=64 | 4051 | +0.000 [-0.022, +0.025] | +0.008 [-0.017, +0.036] | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] |
| b2 | d | analyzer_fwd=64 | 32 | -0.061 [-0.100, -0.019] | -0.208 [-0.283, -0.139] | -0.067 [-0.122, -0.011] | -0.172 [-0.250, -0.100] |
| b2 | d | analyzer_fwd=64 | 450 | +0.000 [-0.047, +0.044] | -0.058 [-0.103, -0.017] | -0.022 [-0.056, +0.006] | -0.033 [-0.067, -0.006] |
| b2 | d | analyzer_fwd=64 | 1646 | +0.025 [-0.006, +0.056] | -0.061 [-0.111, -0.011] | +0.017 [-0.011, +0.044] | -0.017 [-0.056, +0.022] |
| b2 | d | analyzer_fwd=64 | 4051 | -0.006 [-0.031, +0.019] | -0.014 [-0.044, +0.017] | +0.000 [+0.000, +0.000] | +0.000 [-0.017, +0.017] |
| b2 | d | analyzer_back=64 | 32 | +0.122 [+0.072, +0.172] | +0.017 [-0.058, +0.094] | +0.089 [+0.033, +0.144] | +0.028 [-0.056, +0.117] |
| b2 | d | analyzer_back=64 | 450 | -0.019 [-0.053, +0.014] | -0.011 [-0.058, +0.036] | -0.028 [-0.056, -0.006] | -0.022 [-0.050, +0.000] |
| b2 | d | analyzer_back=64 | 1646 | -0.003 [-0.050, +0.042] | -0.036 [-0.089, +0.014] | -0.033 [-0.072, +0.000] | -0.039 [-0.089, +0.006] |
| b2 | d | analyzer_back=64 | 4051 | +0.008 [-0.036, +0.050] | -0.019 [-0.075, +0.036] | +0.017 [-0.022, +0.056] | +0.017 [-0.033, +0.067] |
| b2 | d | analyzer_fwd_first4=64 | 32 | +0.017 [-0.031, +0.061] | -0.103 [-0.156, -0.050] | +0.017 [-0.044, +0.083] | -0.083 [-0.156, -0.006] |
| b2 | d | analyzer_fwd_first4=64 | 450 | -0.003 [-0.047, +0.039] | -0.044 [-0.122, +0.031] | +0.033 [-0.028, +0.094] | +0.028 [-0.056, +0.111] |
| b2 | d | analyzer_fwd_first4=64 | 1646 | -0.136 [-0.183, -0.089] | +0.044 [-0.025, +0.114] | -0.106 [-0.167, -0.050] | +0.056 [-0.022, +0.133] |
| b2 | d | analyzer_fwd_first4=64 | 4051 | -0.131 [-0.183, -0.081] | -0.228 [-0.303, -0.156] | -0.078 [-0.144, -0.011] | -0.144 [-0.233, -0.061] |
| b2 | d | analyzer_back_first4=64 | 32 | -0.039 [-0.092, +0.014] | -0.081 [-0.144, -0.019] | -0.067 [-0.133, +0.000] | -0.061 [-0.144, +0.022] |
| b2 | d | analyzer_back_first4=64 | 450 | +0.039 [+0.008, +0.069] | +0.072 [+0.008, +0.133] | +0.083 [+0.039, +0.128] | +0.078 [+0.000, +0.156] |
| b2 | d | analyzer_back_first4=64 | 1646 | -0.017 [-0.056, +0.017] | +0.089 [+0.022, +0.156] | -0.039 [-0.094, +0.011] | +0.078 [+0.000, +0.156] |
| b2 | d | analyzer_back_first4=64 | 4051 | -0.075 [-0.122, -0.031] | -0.264 [-0.331, -0.197] | -0.017 [-0.078, +0.039] | -0.200 [-0.278, -0.122] |
| merged | n | full | 32 | -0.128 [-0.168, -0.088] | +0.218 [+0.161, +0.275] | -0.083 [-0.125, -0.042] | +0.286 [+0.219, +0.350] |
| merged | n | full | 450 | -0.547 [-0.592, -0.501] | -0.385 [-0.438, -0.328] | -0.589 [-0.642, -0.536] | -0.419 [-0.483, -0.353] |
| merged | n | full | 1646 | -0.447 [-0.503, -0.392] | -0.360 [-0.414, -0.304] | -0.469 [-0.531, -0.411] | -0.372 [-0.439, -0.306] |
| merged | n | full | 4051 | -0.468 [-0.524, -0.414] | -0.356 [-0.415, -0.296] | -0.522 [-0.581, -0.461] | -0.414 [-0.478, -0.347] |
| merged | n | window=64 | 32 | +0.015 [-0.018, +0.050] | -0.218 [-0.274, -0.158] | +0.022 [-0.025, +0.072] | -0.156 [-0.214, -0.092] |
| merged | n | window=64 | 450 | -0.026 [-0.047, -0.007] | -0.004 [-0.029, +0.021] | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] |
| merged | n | window=64 | 1646 | -0.010 [-0.032, +0.012] | -0.004 [-0.029, +0.021] | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] |
| merged | n | window=64 | 4051 | -0.011 [-0.035, +0.012] | -0.004 [-0.029, +0.021] | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] |
| merged | n | analyzer_fwd=64 | 32 | +0.015 [-0.018, +0.050] | -0.218 [-0.274, -0.158] | +0.022 [-0.025, +0.072] | -0.156 [-0.214, -0.092] |
| merged | n | analyzer_fwd=64 | 450 | -0.206 [-0.246, -0.167] | -0.225 [-0.269, -0.183] | -0.144 [-0.186, -0.103] | -0.161 [-0.206, -0.119] |
| merged | n | analyzer_fwd=64 | 1646 | -0.079 [-0.111, -0.050] | -0.078 [-0.113, -0.044] | -0.033 [-0.056, -0.011] | -0.031 [-0.056, -0.008] |
| merged | n | analyzer_fwd=64 | 4051 | -0.054 [-0.078, -0.033] | -0.028 [-0.054, -0.003] | -0.014 [-0.028, -0.003] | -0.019 [-0.033, -0.006] |
| merged | n | analyzer_back=64 | 32 | +0.078 [+0.040, +0.117] | +0.011 [-0.044, +0.068] | +0.092 [+0.044, +0.142] | +0.044 [-0.022, +0.111] |
| merged | n | analyzer_back=64 | 450 | -0.310 [-0.356, -0.265] | -0.335 [-0.383, -0.286] | -0.264 [-0.317, -0.217] | -0.275 [-0.331, -0.222] |
| merged | n | analyzer_back=64 | 1646 | -0.287 [-0.335, -0.246] | -0.294 [-0.344, -0.249] | -0.244 [-0.294, -0.200] | -0.217 [-0.269, -0.169] |
| merged | n | analyzer_back=64 | 4051 | -0.146 [-0.182, -0.113] | -0.111 [-0.150, -0.074] | -0.083 [-0.119, -0.053] | -0.053 [-0.092, -0.019] |
| merged | n | analyzer_fwd_first4=64 | 32 | +0.057 [+0.024, +0.092] | +0.042 [-0.013, +0.093] | +0.047 [+0.006, +0.086] | +0.050 [-0.006, +0.106] |
| merged | n | analyzer_fwd_first4=64 | 450 | -0.410 [-0.450, -0.371] | -0.300 [-0.340, -0.260] | -0.303 [-0.344, -0.261] | -0.236 [-0.281, -0.192] |
| merged | n | analyzer_fwd_first4=64 | 1646 | -0.396 [-0.439, -0.350] | -0.292 [-0.340, -0.242] | -0.311 [-0.356, -0.264] | -0.256 [-0.306, -0.206] |
| merged | n | analyzer_fwd_first4=64 | 4051 | -0.362 [-0.404, -0.319] | -0.261 [-0.306, -0.217] | -0.269 [-0.317, -0.225] | -0.194 [-0.239, -0.150] |
| merged | n | analyzer_back_first4=64 | 32 | +0.118 [+0.089, +0.147] | +0.225 [+0.182, +0.272] | +0.061 [+0.031, +0.092] | +0.206 [+0.158, +0.253] |
| merged | n | analyzer_back_first4=64 | 450 | -0.269 [-0.303, -0.235] | -0.044 [-0.086, -0.003] | -0.219 [-0.256, -0.181] | -0.064 [-0.111, -0.014] |
| merged | n | analyzer_back_first4=64 | 1646 | -0.242 [-0.275, -0.206] | -0.121 [-0.158, -0.081] | -0.200 [-0.236, -0.164] | -0.111 [-0.153, -0.069] |
| merged | n | analyzer_back_first4=64 | 4051 | -0.250 [-0.286, -0.214] | -0.182 [-0.219, -0.146] | -0.158 [-0.194, -0.125] | -0.133 [-0.172, -0.097] |
| merged | d | full | 32 | -0.072 [-0.094, -0.049] | -0.094 [-0.133, -0.056] | -0.083 [-0.119, -0.044] | -0.094 [-0.147, -0.042] |
| merged | d | full | 450 | -0.222 [-0.269, -0.174] | -0.210 [-0.268, -0.156] | -0.189 [-0.247, -0.128] | -0.147 [-0.211, -0.086] |
| merged | d | full | 1646 | -0.228 [-0.276, -0.181] | -0.175 [-0.225, -0.124] | -0.172 [-0.228, -0.119] | -0.131 [-0.189, -0.075] |
| merged | d | full | 4051 | +0.001 [-0.037, +0.039] | -0.213 [-0.261, -0.162] | -0.017 [-0.064, +0.033] | -0.258 [-0.317, -0.200] |
| merged | d | window=64 | 32 | -0.068 [-0.097, -0.037] | -0.194 [-0.243, -0.147] | -0.072 [-0.108, -0.036] | -0.175 [-0.231, -0.122] |
| merged | d | window=64 | 450 | +0.011 [-0.004, +0.028] | +0.001 [-0.017, +0.021] | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] |
| merged | d | window=64 | 1646 | +0.006 [-0.007, +0.018] | -0.004 [-0.024, +0.015] | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] |
| merged | d | window=64 | 4051 | +0.006 [-0.008, +0.019] | -0.001 [-0.021, +0.018] | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] |
| merged | d | analyzer_fwd=64 | 32 | -0.068 [-0.097, -0.037] | -0.194 [-0.243, -0.147] | -0.072 [-0.108, -0.036] | -0.175 [-0.231, -0.122] |
| merged | d | analyzer_fwd=64 | 450 | -0.004 [-0.032, +0.024] | -0.019 [-0.051, +0.010] | -0.022 [-0.044, -0.003] | -0.014 [-0.042, +0.008] |
| merged | d | analyzer_fwd=64 | 1646 | +0.019 [+0.000, +0.039] | -0.044 [-0.076, -0.012] | +0.017 [+0.000, +0.036] | -0.008 [-0.031, +0.014] |
| merged | d | analyzer_fwd=64 | 4051 | -0.010 [-0.026, +0.006] | -0.024 [-0.047, -0.003] | +0.000 [+0.000, +0.000] | +0.000 [-0.008, +0.008] |
| merged | d | analyzer_back=64 | 32 | +0.121 [+0.085, +0.158] | +0.022 [-0.032, +0.072] | +0.103 [+0.058, +0.147] | +0.067 [+0.006, +0.125] |
| merged | d | analyzer_back=64 | 450 | -0.022 [-0.044, -0.001] | -0.010 [-0.042, +0.021] | -0.028 [-0.044, -0.014] | -0.011 [-0.033, +0.011] |
| merged | d | analyzer_back=64 | 1646 | -0.011 [-0.038, +0.015] | -0.049 [-0.085, -0.014] | -0.019 [-0.042, +0.000] | -0.028 [-0.058, +0.000] |
| merged | d | analyzer_back=64 | 4051 | +0.006 [-0.022, +0.032] | -0.022 [-0.062, +0.014] | +0.025 [+0.000, +0.053] | +0.019 [-0.008, +0.050] |
| merged | d | analyzer_fwd_first4=64 | 32 | +0.021 [-0.010, +0.051] | -0.074 [-0.115, -0.032] | +0.028 [-0.014, +0.069] | -0.053 [-0.106, +0.000] |
| merged | d | analyzer_fwd_first4=64 | 450 | +0.003 [-0.028, +0.033] | -0.057 [-0.108, -0.007] | +0.047 [+0.006, +0.089] | +0.000 [-0.061, +0.058] |
| merged | d | analyzer_fwd_first4=64 | 1646 | -0.144 [-0.179, -0.110] | +0.006 [-0.047, +0.056] | -0.119 [-0.164, -0.075] | +0.017 [-0.042, +0.072] |
| merged | d | analyzer_fwd_first4=64 | 4051 | -0.132 [-0.169, -0.094] | -0.228 [-0.275, -0.176] | -0.086 [-0.133, -0.039] | -0.167 [-0.222, -0.111] |
| merged | d | analyzer_back_first4=64 | 32 | -0.031 [-0.065, +0.008] | -0.072 [-0.117, -0.028] | -0.056 [-0.103, -0.006] | -0.050 [-0.108, +0.011] |
| merged | d | analyzer_back_first4=64 | 450 | +0.043 [+0.021, +0.064] | +0.054 [+0.010, +0.097] | +0.078 [+0.042, +0.114] | +0.056 [+0.003, +0.108] |
| merged | d | analyzer_back_first4=64 | 1646 | -0.033 [-0.062, -0.007] | +0.069 [+0.025, +0.115] | -0.042 [-0.083, -0.003] | +0.067 [+0.014, +0.119] |
| merged | d | analyzer_back_first4=64 | 4051 | -0.061 [-0.092, -0.032] | -0.251 [-0.299, -0.201] | +0.006 [-0.036, +0.047] | -0.183 [-0.239, -0.122] |

# Mask decomposition (paired by base)

| scope | naming | numbering | group | back-fwd single | fwd4-fwd single | fwd4-first4 single | back4-fwd4 single | back-fwd twin | fwd4-fwd twin | fwd4-first4 twin | back4-fwd4 twin |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| b1 | n | original | 32 | +0.000 [-0.067, +0.064] | -0.167 [-0.250, -0.086] | +0.000 [+0.000, +0.000] | -0.189 [-0.242, -0.136] | +0.011 [-0.067, +0.083] | -0.150 [-0.239, -0.067] | +0.000 [+0.000, +0.000] | -0.139 [-0.194, -0.083] |
| b1 | n | original | 450 | +0.144 [+0.086, +0.206] | +0.164 [+0.083, +0.250] | +0.353 [+0.286, +0.419] | -0.189 [-0.236, -0.142] | +0.144 [+0.078, +0.217] | +0.150 [+0.067, +0.233] | +0.328 [+0.272, +0.383] | -0.111 [-0.167, -0.056] |
| b1 | n | original | 1646 | +0.256 [+0.197, +0.317] | +0.292 [+0.228, +0.353] | +0.314 [+0.256, +0.369] | -0.167 [-0.208, -0.125] | +0.211 [+0.150, +0.278] | +0.283 [+0.217, +0.350] | +0.328 [+0.272, +0.383] | -0.144 [-0.200, -0.094] |
| b1 | n | original | 4051 | +0.086 [+0.042, +0.133] | +0.250 [+0.186, +0.311] | +0.239 [+0.181, +0.300] | -0.128 [-0.172, -0.086] | +0.061 [+0.022, +0.106] | +0.211 [+0.150, +0.272] | +0.233 [+0.178, +0.289] | -0.117 [-0.172, -0.067] |
| b1 | n | defslot | 32 | +0.061 [+0.011, +0.114] | -0.150 [-0.222, -0.072] | +0.000 [+0.000, +0.000] | -0.103 [-0.144, -0.064] | +0.089 [+0.022, +0.156] | -0.117 [-0.200, -0.033] | +0.000 [+0.000, +0.000] | -0.106 [-0.161, -0.056] |
| b1 | n | defslot | 450 | +0.053 [+0.022, +0.086] | -0.031 [-0.072, +0.008] | -0.019 [-0.061, +0.022] | -0.064 [-0.094, -0.036] | +0.033 [+0.000, +0.067] | -0.022 [-0.056, +0.006] | +0.028 [+0.006, +0.050] | -0.028 [-0.056, -0.006] |
| b1 | n | defslot | 1646 | +0.028 [-0.003, +0.058] | -0.044 [-0.078, -0.011] | -0.061 [-0.092, -0.031] | +0.000 [-0.028, +0.025] | +0.006 [-0.011, +0.022] | +0.000 [-0.022, +0.022] | +0.011 [+0.000, +0.028] | -0.011 [-0.028, +0.000] |
| b1 | n | defslot | 4051 | +0.011 [-0.006, +0.031] | -0.025 [-0.047, -0.006] | -0.089 [-0.119, -0.058] | -0.011 [-0.025, +0.000] | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] |
| b1 | n | permuted | 32 | +0.244 [+0.186, +0.303] | +0.114 [+0.042, +0.178] | +0.000 [+0.000, +0.000] | -0.017 [-0.072, +0.033] | +0.239 [+0.172, +0.306] | +0.089 [+0.011, +0.161] | +0.000 [+0.000, +0.000] | +0.017 [-0.044, +0.078] |
| b1 | n | permuted | 450 | +0.022 [+0.000, +0.047] | +0.075 [+0.022, +0.128] | +0.072 [+0.019, +0.128] | +0.064 [+0.017, +0.108] | +0.022 [+0.006, +0.044] | +0.056 [+0.011, +0.100] | +0.089 [+0.050, +0.128] | +0.072 [+0.022, +0.122] |
| b1 | n | permuted | 1646 | +0.003 [-0.019, +0.025] | +0.044 [+0.000, +0.092] | +0.028 [-0.022, +0.081] | +0.006 [-0.036, +0.044] | +0.000 [-0.017, +0.017] | +0.022 [-0.017, +0.061] | +0.050 [+0.017, +0.083] | +0.022 [-0.011, +0.061] |
| b1 | n | permuted | 4051 | +0.008 [-0.022, +0.039] | +0.039 [-0.008, +0.092] | +0.028 [-0.025, +0.083] | -0.036 [-0.075, +0.000] | +0.028 [+0.006, +0.056] | +0.083 [+0.044, +0.128] | +0.083 [+0.044, +0.128] | -0.061 [-0.100, -0.022] |
| b1 | d | original | 32 | -0.094 [-0.164, -0.025] | +0.322 [+0.236, +0.411] | +0.000 [+0.000, +0.000] | -0.011 [-0.044, +0.019] | -0.144 [-0.222, -0.067] | +0.328 [+0.217, +0.428] | +0.000 [+0.000, +0.000] | -0.017 [-0.061, +0.028] |
| b1 | d | original | 450 | +0.039 [+0.008, +0.072] | +0.525 [+0.464, +0.581] | +0.494 [+0.431, +0.553] | -0.192 [-0.239, -0.144] | +0.000 [-0.033, +0.033] | +0.433 [+0.361, +0.500] | +0.472 [+0.406, +0.533] | -0.117 [-0.178, -0.056] |
| b1 | d | original | 1646 | +0.069 [+0.031, +0.108] | +0.442 [+0.383, +0.500] | +0.428 [+0.372, +0.483] | -0.131 [-0.172, -0.092] | +0.033 [+0.006, +0.067] | +0.406 [+0.344, +0.467] | +0.422 [+0.367, +0.478] | -0.094 [-0.150, -0.044] |
| b1 | d | original | 4051 | +0.047 [+0.008, +0.086] | +0.506 [+0.450, +0.561] | +0.486 [+0.428, +0.544] | +0.047 [+0.011, +0.086] | +0.028 [+0.006, +0.056] | +0.472 [+0.411, +0.533] | +0.472 [+0.411, +0.533] | +0.028 [-0.022, +0.083] |
| b1 | d | defslot | 32 | +0.100 [+0.036, +0.167] | +0.422 [+0.344, +0.497] | +0.000 [+0.000, +0.000] | -0.058 [-0.092, -0.025] | +0.050 [-0.028, +0.128] | +0.444 [+0.356, +0.539] | +0.000 [+0.000, +0.000] | -0.100 [-0.150, -0.050] |
| b1 | d | defslot | 450 | +0.022 [+0.000, +0.044] | +0.542 [+0.492, +0.589] | +0.522 [+0.472, +0.575] | -0.153 [-0.194, -0.111] | -0.006 [-0.028, +0.011] | +0.517 [+0.461, +0.567] | +0.533 [+0.483, +0.583] | -0.106 [-0.161, -0.050] |
| b1 | d | defslot | 1646 | +0.036 [+0.000, +0.075] | +0.275 [+0.225, +0.325] | +0.294 [+0.244, +0.344] | -0.028 [-0.064, +0.008] | +0.011 [-0.022, +0.044] | +0.256 [+0.194, +0.317] | +0.289 [+0.239, +0.339] | -0.006 [-0.061, +0.050] |
| b1 | d | defslot | 4051 | +0.064 [+0.017, +0.111] | +0.386 [+0.333, +0.439] | +0.356 [+0.294, +0.414] | +0.133 [+0.094, +0.178] | +0.061 [+0.028, +0.106] | +0.378 [+0.322, +0.433] | +0.378 [+0.322, +0.433] | +0.150 [+0.100, +0.200] |
| b1 | d | permuted | 32 | +0.114 [+0.061, +0.169] | +0.458 [+0.386, +0.531] | +0.000 [+0.000, +0.000] | -0.031 [-0.089, +0.025] | +0.139 [+0.083, +0.200] | +0.483 [+0.400, +0.567] | +0.000 [+0.000, +0.000] | -0.033 [-0.111, +0.039] |
| b1 | d | permuted | 450 | +0.011 [-0.017, +0.039] | +0.436 [+0.378, +0.494] | +0.469 [+0.406, +0.533] | -0.086 [-0.139, -0.036] | -0.006 [-0.033, +0.022] | +0.400 [+0.339, +0.467] | +0.444 [+0.383, +0.506] | -0.056 [-0.117, +0.006] |
| b1 | d | permuted | 1646 | +0.036 [+0.006, +0.069] | +0.436 [+0.358, +0.506] | +0.439 [+0.369, +0.508] | -0.047 [-0.108, +0.017] | +0.017 [-0.011, +0.044] | +0.383 [+0.311, +0.450] | +0.400 [+0.333, +0.467] | -0.017 [-0.083, +0.050] |
| b1 | d | permuted | 4051 | +0.056 [+0.019, +0.094] | +0.311 [+0.244, +0.378] | +0.300 [+0.231, +0.369] | +0.036 [-0.008, +0.078] | +0.050 [+0.017, +0.083] | +0.283 [+0.222, +0.350] | +0.283 [+0.222, +0.350] | +0.050 [-0.006, +0.106] |
| b2 | n | original | 32 | -0.006 [-0.061, +0.047] | -0.131 [-0.206, -0.061] | +0.000 [+0.000, +0.000] | -0.211 [-0.269, -0.158] | +0.000 [-0.067, +0.067] | -0.089 [-0.183, +0.000] | +0.000 [+0.000, +0.000] | -0.139 [-0.200, -0.083] |
| b2 | n | original | 450 | +0.150 [+0.100, +0.203] | +0.150 [+0.075, +0.219] | +0.372 [+0.306, +0.431] | -0.203 [-0.244, -0.161] | +0.144 [+0.089, +0.206] | +0.106 [+0.028, +0.172] | +0.328 [+0.272, +0.383] | -0.106 [-0.156, -0.061] |
| b2 | n | original | 1646 | +0.231 [+0.169, +0.294] | +0.269 [+0.197, +0.339] | +0.308 [+0.236, +0.375] | -0.150 [-0.197, -0.106] | +0.222 [+0.156, +0.289] | +0.261 [+0.194, +0.328] | +0.317 [+0.250, +0.378] | -0.100 [-0.144, -0.056] |
| b2 | n | original | 4051 | +0.106 [+0.061, +0.150] | +0.308 [+0.244, +0.375] | +0.289 [+0.219, +0.358] | -0.117 [-0.158, -0.078] | +0.072 [+0.028, +0.117] | +0.289 [+0.222, +0.356] | +0.306 [+0.239, +0.372] | -0.106 [-0.156, -0.061] |
| b2 | n | defslot | 32 | +0.058 [+0.008, +0.108] | -0.064 [-0.122, -0.006] | +0.000 [+0.000, +0.000] | -0.175 [-0.214, -0.131] | +0.061 [-0.006, +0.128] | -0.072 [-0.144, -0.006] | +0.000 [+0.000, +0.000] | -0.144 [-0.189, -0.100] |
| b2 | n | defslot | 450 | +0.033 [-0.003, +0.069] | -0.064 [-0.111, -0.022] | -0.053 [-0.094, -0.011] | -0.047 [-0.075, -0.019] | +0.017 [-0.017, +0.050] | -0.039 [-0.078, +0.000] | +0.022 [+0.006, +0.044] | -0.022 [-0.044, -0.006] |
| b2 | n | defslot | 1646 | +0.042 [+0.011, +0.075] | -0.028 [-0.064, +0.008] | -0.075 [-0.108, -0.036] | -0.008 [-0.039, +0.017] | +0.006 [-0.022, +0.033] | -0.011 [-0.044, +0.017] | +0.011 [+0.000, +0.028] | -0.011 [-0.028, +0.000] |
| b2 | n | defslot | 4051 | -0.003 [-0.028, +0.022] | -0.033 [-0.061, -0.008] | -0.106 [-0.136, -0.075] | -0.008 [-0.019, +0.000] | -0.006 [-0.028, +0.011] | -0.011 [-0.028, +0.000] | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] |
| b2 | n | permuted | 32 | +0.208 [+0.150, +0.269] | +0.108 [+0.025, +0.186] | +0.000 [+0.000, +0.000] | -0.017 [-0.061, +0.031] | +0.172 [+0.100, +0.250] | +0.083 [+0.000, +0.167] | +0.000 [+0.000, +0.000] | +0.017 [-0.033, +0.067] |
| b2 | n | permuted | 450 | +0.053 [+0.017, +0.092] | +0.089 [+0.036, +0.144] | +0.072 [+0.019, +0.125] | +0.056 [+0.008, +0.103] | +0.039 [+0.006, +0.072] | +0.050 [+0.000, +0.106] | +0.094 [+0.050, +0.139] | +0.056 [+0.006, +0.111] |
| b2 | n | permuted | 1646 | +0.050 [+0.011, +0.092] | +0.089 [+0.039, +0.139] | +0.039 [-0.014, +0.092] | +0.019 [-0.019, +0.058] | +0.061 [+0.028, +0.100] | +0.072 [+0.033, +0.117] | +0.083 [+0.050, +0.122] | +0.022 [-0.022, +0.067] |
| b2 | n | permuted | 4051 | +0.017 [-0.011, +0.047] | +0.053 [+0.006, +0.103] | -0.003 [-0.050, +0.044] | -0.050 [-0.089, -0.017] | +0.039 [+0.017, +0.072] | +0.067 [+0.028, +0.106] | +0.067 [+0.028, +0.106] | -0.039 [-0.078, -0.006] |
| b2 | d | original | 32 | -0.114 [-0.189, -0.039] | +0.336 [+0.261, +0.411] | +0.000 [+0.000, +0.000] | -0.006 [-0.044, +0.036] | -0.111 [-0.194, -0.033] | +0.389 [+0.300, +0.478] | +0.000 [+0.000, +0.000] | -0.011 [-0.067, +0.044] |
| b2 | d | original | 450 | -0.014 [-0.064, +0.033] | +0.486 [+0.422, +0.550] | +0.486 [+0.428, +0.547] | -0.208 [-0.250, -0.164] | -0.017 [-0.050, +0.017] | +0.439 [+0.367, +0.511] | +0.489 [+0.422, +0.556] | -0.150 [-0.211, -0.094] |
| b2 | d | original | 1646 | +0.031 [-0.019, +0.083] | +0.389 [+0.325, +0.453] | +0.392 [+0.336, +0.447] | -0.136 [-0.175, -0.097] | +0.033 [-0.006, +0.072] | +0.383 [+0.317, +0.444] | +0.428 [+0.367, +0.483] | -0.089 [-0.139, -0.044] |
| b2 | d | original | 4051 | +0.081 [+0.042, +0.125] | +0.522 [+0.467, +0.581] | +0.475 [+0.419, +0.531] | +0.067 [+0.033, +0.103] | +0.050 [+0.017, +0.089] | +0.461 [+0.394, +0.528] | +0.467 [+0.400, +0.533] | +0.072 [+0.028, +0.117] |
| b2 | d | defslot | 32 | +0.069 [+0.011, +0.128] | +0.414 [+0.347, +0.478] | +0.000 [+0.000, +0.000] | -0.061 [-0.097, -0.025] | +0.044 [-0.028, +0.111] | +0.472 [+0.394, +0.556] | +0.000 [+0.000, +0.000] | -0.094 [-0.156, -0.039] |
| b2 | d | defslot | 450 | -0.033 [-0.069, +0.003] | +0.483 [+0.433, +0.536] | +0.511 [+0.458, +0.561] | -0.167 [-0.208, -0.125] | -0.022 [-0.050, +0.000] | +0.494 [+0.444, +0.544] | +0.522 [+0.472, +0.572] | -0.100 [-0.156, -0.044] |
| b2 | d | defslot | 1646 | +0.003 [-0.042, +0.044] | +0.228 [+0.172, +0.286] | +0.294 [+0.242, +0.347] | -0.017 [-0.050, +0.014] | -0.017 [-0.056, +0.022] | +0.261 [+0.200, +0.322] | +0.322 [+0.267, +0.378] | -0.022 [-0.067, +0.017] |
| b2 | d | defslot | 4051 | +0.094 [+0.050, +0.144] | +0.397 [+0.344, +0.450] | +0.367 [+0.311, +0.425] | +0.122 [+0.083, +0.167] | +0.067 [+0.028, +0.111] | +0.383 [+0.328, +0.433] | +0.389 [+0.339, +0.439] | +0.133 [+0.089, +0.183] |
| b2 | d | permuted | 32 | +0.111 [+0.050, +0.169] | +0.442 [+0.356, +0.525] | +0.000 [+0.000, +0.000] | +0.017 [-0.033, +0.067] | +0.089 [+0.022, +0.150] | +0.478 [+0.383, +0.567] | +0.000 [+0.000, +0.000] | +0.011 [-0.050, +0.072] |
| b2 | d | permuted | 450 | +0.033 [+0.003, +0.064] | +0.500 [+0.436, +0.564] | +0.464 [+0.397, +0.528] | -0.092 [-0.139, -0.042] | -0.006 [-0.028, +0.017] | +0.500 [+0.428, +0.567] | +0.517 [+0.450, +0.583] | -0.100 [-0.167, -0.033] |
| b2 | d | permuted | 1646 | +0.056 [+0.014, +0.100] | +0.494 [+0.425, +0.561] | +0.456 [+0.397, +0.514] | -0.092 [-0.142, -0.042] | +0.011 [-0.028, +0.050] | +0.456 [+0.378, +0.528] | +0.483 [+0.411, +0.550] | -0.067 [-0.128, +0.000] |
| b2 | d | permuted | 4051 | +0.075 [+0.028, +0.125] | +0.308 [+0.233, +0.386] | +0.264 [+0.194, +0.336] | +0.031 [-0.014, +0.075] | +0.067 [+0.028, +0.111] | +0.317 [+0.250, +0.389] | +0.322 [+0.256, +0.394] | +0.017 [-0.028, +0.061] |
| merged | n | original | 32 | -0.003 [-0.044, +0.039] | -0.149 [-0.200, -0.096] | +0.000 [+0.000, +0.000] | -0.200 [-0.242, -0.162] | +0.006 [-0.042, +0.056] | -0.119 [-0.178, -0.058] | +0.000 [+0.000, +0.000] | -0.139 [-0.183, -0.097] |
| merged | n | original | 450 | +0.147 [+0.107, +0.185] | +0.157 [+0.103, +0.207] | +0.362 [+0.318, +0.407] | -0.196 [-0.226, -0.165] | +0.144 [+0.094, +0.192] | +0.128 [+0.075, +0.178] | +0.328 [+0.286, +0.367] | -0.108 [-0.150, -0.072] |
| merged | n | original | 1646 | +0.243 [+0.203, +0.287] | +0.281 [+0.231, +0.329] | +0.311 [+0.264, +0.356] | -0.158 [-0.189, -0.126] | +0.217 [+0.172, +0.264] | +0.272 [+0.222, +0.319] | +0.322 [+0.278, +0.367] | -0.122 [-0.158, -0.089] |
| merged | n | original | 4051 | +0.096 [+0.064, +0.129] | +0.279 [+0.233, +0.326] | +0.264 [+0.218, +0.310] | -0.122 [-0.151, -0.094] | +0.067 [+0.039, +0.100] | +0.250 [+0.206, +0.297] | +0.269 [+0.225, +0.314] | -0.111 [-0.147, -0.078] |
| merged | n | defslot | 32 | +0.060 [+0.025, +0.096] | -0.107 [-0.156, -0.061] | +0.000 [+0.000, +0.000] | -0.139 [-0.169, -0.111] | +0.075 [+0.028, +0.125] | -0.094 [-0.150, -0.039] | +0.000 [+0.000, +0.000] | -0.125 [-0.161, -0.092] |
| merged | n | defslot | 450 | +0.043 [+0.018, +0.067] | -0.047 [-0.078, -0.017] | -0.036 [-0.065, -0.007] | -0.056 [-0.076, -0.035] | +0.025 [+0.003, +0.050] | -0.031 [-0.056, -0.006] | +0.025 [+0.011, +0.042] | -0.025 [-0.042, -0.011] |
| merged | n | defslot | 1646 | +0.035 [+0.011, +0.058] | -0.036 [-0.060, -0.012] | -0.068 [-0.090, -0.046] | -0.004 [-0.024, +0.015] | +0.006 [-0.014, +0.022] | -0.006 [-0.025, +0.011] | +0.011 [+0.003, +0.022] | -0.011 [-0.022, -0.003] |
| merged | n | defslot | 4051 | +0.004 [-0.011, +0.019] | -0.029 [-0.046, -0.014] | -0.097 [-0.119, -0.076] | -0.010 [-0.018, -0.003] | -0.003 [-0.011, +0.006] | -0.006 [-0.014, +0.000] | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] |
| merged | n | permuted | 32 | +0.226 [+0.185, +0.269] | +0.111 [+0.057, +0.164] | +0.000 [+0.000, +0.000] | -0.017 [-0.053, +0.018] | +0.206 [+0.156, +0.261] | +0.086 [+0.031, +0.142] | +0.000 [+0.000, +0.000] | +0.017 [-0.025, +0.058] |
| merged | n | permuted | 450 | +0.038 [+0.015, +0.060] | +0.082 [+0.043, +0.121] | +0.072 [+0.032, +0.114] | +0.060 [+0.025, +0.094] | +0.031 [+0.011, +0.050] | +0.053 [+0.017, +0.089] | +0.092 [+0.061, +0.122] | +0.064 [+0.028, +0.103] |
| merged | n | permuted | 1646 | +0.026 [+0.003, +0.050] | +0.067 [+0.035, +0.103] | +0.033 [-0.003, +0.071] | +0.013 [-0.017, +0.039] | +0.031 [+0.011, +0.053] | +0.047 [+0.019, +0.078] | +0.067 [+0.042, +0.094] | +0.022 [-0.008, +0.050] |
| merged | n | permuted | 4051 | +0.013 [-0.008, +0.033] | +0.046 [+0.012, +0.079] | +0.012 [-0.024, +0.049] | -0.043 [-0.069, -0.017] | +0.033 [+0.017, +0.050] | +0.075 [+0.047, +0.103] | +0.075 [+0.047, +0.103] | -0.050 [-0.075, -0.025] |
| merged | d | original | 32 | -0.104 [-0.154, -0.053] | +0.329 [+0.271, +0.387] | +0.000 [+0.000, +0.000] | -0.008 [-0.036, +0.017] | -0.128 [-0.186, -0.069] | +0.358 [+0.289, +0.425] | +0.000 [+0.000, +0.000] | -0.014 [-0.053, +0.025] |
| merged | d | original | 450 | +0.012 [-0.015, +0.040] | +0.506 [+0.462, +0.549] | +0.490 [+0.449, +0.533] | -0.200 [-0.233, -0.167] | -0.008 [-0.033, +0.014] | +0.436 [+0.386, +0.486] | +0.481 [+0.433, +0.528] | -0.133 [-0.172, -0.094] |
| merged | d | original | 1646 | +0.050 [+0.018, +0.082] | +0.415 [+0.371, +0.461] | +0.410 [+0.369, +0.451] | -0.133 [-0.162, -0.106] | +0.033 [+0.008, +0.058] | +0.394 [+0.350, +0.442] | +0.425 [+0.383, +0.469] | -0.092 [-0.128, -0.058] |
| merged | d | original | 4051 | +0.064 [+0.036, +0.093] | +0.514 [+0.471, +0.551] | +0.481 [+0.439, +0.521] | +0.057 [+0.032, +0.082] | +0.039 [+0.019, +0.061] | +0.467 [+0.419, +0.514] | +0.469 [+0.422, +0.514] | +0.050 [+0.017, +0.083] |
| merged | d | defslot | 32 | +0.085 [+0.042, +0.129] | +0.418 [+0.368, +0.465] | +0.000 [+0.000, +0.000] | -0.060 [-0.085, -0.035] | +0.047 [-0.006, +0.100] | +0.458 [+0.397, +0.517] | +0.000 [+0.000, +0.000] | -0.097 [-0.139, -0.056] |
| merged | d | defslot | 450 | -0.006 [-0.028, +0.017] | +0.513 [+0.475, +0.547] | +0.517 [+0.478, +0.554] | -0.160 [-0.190, -0.131] | -0.014 [-0.031, +0.000] | +0.506 [+0.467, +0.542] | +0.528 [+0.494, +0.564] | -0.103 [-0.144, -0.064] |
| merged | d | defslot | 1646 | +0.019 [-0.010, +0.047] | +0.251 [+0.213, +0.289] | +0.294 [+0.260, +0.331] | -0.022 [-0.046, +0.001] | -0.003 [-0.031, +0.022] | +0.258 [+0.217, +0.303] | +0.306 [+0.269, +0.344] | -0.014 [-0.047, +0.019] |
| merged | d | defslot | 4051 | +0.079 [+0.046, +0.114] | +0.392 [+0.353, +0.428] | +0.361 [+0.321, +0.401] | +0.128 [+0.099, +0.158] | +0.064 [+0.036, +0.094] | +0.381 [+0.339, +0.419] | +0.383 [+0.344, +0.419] | +0.142 [+0.108, +0.178] |
| merged | d | permuted | 32 | +0.112 [+0.072, +0.153] | +0.450 [+0.397, +0.504] | +0.000 [+0.000, +0.000] | -0.007 [-0.044, +0.029] | +0.114 [+0.067, +0.156] | +0.481 [+0.422, +0.539] | +0.000 [+0.000, +0.000] | -0.011 [-0.058, +0.039] |
| merged | d | permuted | 450 | +0.022 [+0.001, +0.043] | +0.468 [+0.426, +0.512] | +0.467 [+0.421, +0.513] | -0.089 [-0.124, -0.051] | -0.006 [-0.025, +0.014] | +0.450 [+0.406, +0.497] | +0.481 [+0.433, +0.528] | -0.078 [-0.122, -0.031] |
| merged | d | permuted | 1646 | +0.046 [+0.019, +0.072] | +0.465 [+0.417, +0.515] | +0.447 [+0.403, +0.492] | -0.069 [-0.108, -0.028] | +0.014 [-0.008, +0.039] | +0.419 [+0.369, +0.469] | +0.442 [+0.394, +0.489] | -0.042 [-0.089, +0.003] |
| merged | d | permuted | 4051 | +0.065 [+0.033, +0.097] | +0.310 [+0.261, +0.361] | +0.282 [+0.233, +0.331] | +0.033 [+0.003, +0.065] | +0.058 [+0.033, +0.086] | +0.300 [+0.253, +0.347] | +0.303 [+0.256, +0.350] | +0.033 [-0.003, +0.072] |
