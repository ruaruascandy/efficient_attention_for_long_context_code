# LCC stage metrics

Remote evidence rows: 27; budget: 64 tokens; same rows for all methods.

## Overall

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
