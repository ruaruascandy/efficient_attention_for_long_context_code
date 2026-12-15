# Four-layout frozen test set

This experiment places the same base program at four definition positions while
keeping the full prompt token count fixed within each base.

## Design

- 90 base programs, new seed base 20261208;
- 2 query variants x 2 numeric twins x 4 positions = 1,440 rows per naming;
- two naming sets: uniform n and filler-marked d;
- positions: window (group target 32, measured 59), 450 (measured 449),
  1646 (measured 1649), 4051 (measured 4049) tokens;
- total prompt target: 4,300 tokens;
- definition is written into a designated filler slot and the filler that would
  have occupied that slot is omitted; all other fillers, the line count and the
  token count stay fixed;
- compact assignment syntax is used so the whole window definition is directly visible.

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
SHA-256, per-base target/actual distances and token counts. The audited copies are
archived under `../manifests/layout/`; the lab output manifest and the archived
manifest should be compared before reusing a result. Do not regenerate the test
set after viewing results; keep the manifest hashes.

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

Next phase: [numbering and mask grid](GRID_EXPERIMENT.md).

## Rebuild the result tables

The two committed per-item CSVs are sufficient; no GPU is needed.

```bash
cd week4
python w4_layout_tables.py --data-root results \
  --out docs/layout/Layout_Test_Results.md
```

The same command writes `docs/layout/Layout_Test_Results.json` next to the Markdown.
The tables use the labels "window (target 32, measured 59)" and the exact
per-position denominators; the JSON contains only the paired comparisons and
their base-program cluster intervals.
