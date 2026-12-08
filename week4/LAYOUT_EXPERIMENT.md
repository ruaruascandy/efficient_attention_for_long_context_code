# Four-layout frozen test set

This experiment places the same base program at four definition positions while
keeping the full prompt token count fixed within each base.

## Design

- 90 base programs, new seed base 20261208;
- 2 query variants x 2 numeric twins x 4 positions = 1,440 rows per naming;
- two naming sets: uniform n and filler-marked d;
- positions: window, ~450, ~1646, ~4051 tokens;
- total prompt target: 4,300 tokens;
- definition moves by replacing a different independent filler line; the total
  line count and token count stay fixed;
- compact assignment syntax is used so the window definition is directly visible.

## Development smoke

```bash
cd week4
python w4_layout.py --bases 3 --seed-base 1 --out results/layout_dev_n --split-name dev
python w4_layout_audit.py --data-dir results/layout_dev_n --split layout_dev --out results/layout_dev_n/audit.json

python w4_layout.py --bases 3 --seed-base 1 --filler-prefix d --out results/layout_dev_d --split-name dev
python w4_layout_audit.py --data-dir results/layout_dev_d --split layout_dev --out results/layout_dev_d/audit.json
```

Expected audit summary: token lengths equal, all answers equal across positions,
window direct, remote not direct, analyzer spans/tokens equal, twins one digit
and different answers.

## Freeze the 90-base test set

```bash
python w4_layout.py --bases 90 --seed-base 20261208 --filler-prefix n --out results/layout_test_n --split-name test
python w4_layout_audit.py --data-dir results/layout_test_n --split layout_test --out results/layout_test_n/audit.json

python w4_layout.py --bases 90 --seed-base 20261208 --filler-prefix d --out results/layout_test_d --split-name test
python w4_layout_audit.py --data-dir results/layout_test_d --split layout_test --out results/layout_test_d/audit.json
```

Each output directory gets `layout_test.jsonl` and `manifest.json` with the data
SHA-256, per-base target/actual distances and token counts. Do not regenerate the
test set after viewing results; keep the manifest hashes.

## 11,520 frozen forwards

Per naming set: 1,440 rows x 4 modes = 5,760 forwards.

```bash
export MODEL="${MODEL:-$HOME/models/Qwen2.5-Coder-3B-Instruct}"

python w4_run.py --model "$MODEL" \
  --data-dir results/layout_test_n --split layout_test \
  --modes full,window=64,local_global=64:first:4,analyzer_union=64 \
  --out results/layout_n

export MODEL="${MODEL:-$HOME/models/Qwen2.5-Coder-3B-Instruct}"

python w4_run.py --model "$MODEL" \
  --data-dir results/layout_test_d --split layout_test \
  --modes full,window=64,local_global=64:first:4,analyzer_union=64 \
  --out results/layout_d
```

Do not run this before both audits pass and the test manifests are frozen.
