# LCC stage metrics

Dev remote evidence rows: 27; budget: 64 tokens; same rows for all methods.

## Internal held-out (199 rows from LCC test; n=199)

| method | pool rate | rank given pool | final hit |
|---|---:|---:|---:|
| lexical | 100.0% | 11.6% | 11.6% |
| distance | 100.0% | 26.1% | 26.1% |
| learned | 100.0% | 16.1% | 16.1% |

The 199-row internal pool rate is 100% **by construction**: `lcc_rank_data.py` filters to rows with lexical positive and negative candidates (`if not pos or not neg: continue`). It is not a recall estimate and is not comparable to the Dev 96.3% pool rate.

## Dev (30 reviewed; 27 with remote evidence)

| method | pool rate | rank given pool | final hit |
|---|---:|---:|---:|
| lexical | 96.3% | 46.2% | 44.4% |
| distance | 96.3% | 46.2% | 44.4% |
| learned | 96.3% | 65.4% | 63.0% |

## By evidence type

| type | n | method | pool rate | rank given pool | final hit |
|---|---:|---|---:|---:|---:|
| copyable | 3 | lexical | 66.7% | 0.0% | 0.0% |
| copyable | 3 | distance | 66.7% | 50.0% | 33.3% |
| copyable | 3 | learned | 66.7% | 50.0% | 33.3% |
| dependency | 24 | lexical | 100.0% | 50.0% | 50.0% |
| dependency | 24 | distance | 100.0% | 45.8% | 45.8% |
| dependency | 24 | learned | 100.0% | 66.7% | 66.7% |

## Not-in-pool failures (retained in final denominator)

5224

`rank given pool` is descriptive: not-in-pool rows are excluded from its denominator,
but they remain failures in `final hit`.
