# Week 4 — paired counterfactuals, LCC evidence selection, and four-position layouts

**语言 / Language:** [中文](docs/summary/WEEK4_WORK_SUMMARY_ZH.md) · [English](docs/summary/WEEK4_WORK_SUMMARY_EN.md)

## Start here

| Read | Go to |
|---|---|
| The whole week, one document | [中文总结](docs/summary/WEEK4_WORK_SUMMARY_ZH.md) · [English summary](docs/summary/WEEK4_WORK_SUMMARY_EN.md) |
| Paired counterfactual baseline and O2 | [paired results index](docs/paired/RESULTS.md) · [O2 中文](docs/paired/O2_Results_ZH.md) · [O2 English](docs/paired/O2_Results_EN.md) |
| Four-position equal-length test | [design](docs/layout/LAYOUT_EXPERIMENT.md) · [result tables](docs/layout/Layout_Test_Results.md) |
| Numbering x mask grid (next phase) | [design and commands](docs/layout/GRID_EXPERIMENT.md) |
| LCC real-code evidence selection | [acceptance](docs/lcc/LCC_Acceptance_Report.md) · [coverage](docs/lcc/LCC_Coverage_Report.md) · [reranker](docs/lcc/LCC_Ranker_Report.md) · [stage metrics](docs/lcc/LCC_Stage_Metrics.md) |
| Run it on a fresh Linux box | [lab runbook (Chinese)](docs/runbooks/LAB_SETUP_ZH.md) |

## The three experiments

1. **O2 paired counterfactuals.** 180 base programs, 720 rows, 360 test questions / 180 twin pairs at 450, 1646 and 4051 tokens. Frozen Qwen2.5-Coder-3B-Instruct vs LoRA under `gold_union=64` and controls. Main finding: frozen gold_union 25/360 and 7/180; LoRA 360/360 and 180/180. This is an upper-bound visibility experiment.
2. **LCC real-code evidence selection.** 30 manually reviewed LCC-Python rows; strict analyzer 0/30; structural proxy 23/30 candidate coverage; lexical 30/30. On 199 internal held-out rows, nearest-first distance (0.261 hit rate) beats learned (0.161) and lexical (0.116).
3. **Four-position equal-length test.** 90 bases x 2 queries x 2 twins x 4 positions = 1,440 rows per naming; n and d naming; 11,520 frozen forwards. Prompt length is 4,300 tokens in every layout; window target 32 vs measured 59. Window collapses at the far end; full under n is anomalously low near; d raises the near end.

## Data, manifests, annotations

- Data: `data/` (uniform n) and `data_fillers_d/` (filler d), 180 bases / 720 rows each.
- Manifests: [LCC](manifests/lcc/) and [layout](manifests/layout/).
- Human LCC annotations: [annotations/lcc/](annotations/lcc/).
- Committed results: [results/](results/); large files are not tracked. The main adapter is tracked: `results/lora_gu/adapter/`.

## Reproduce

Start from the [lab runbook](docs/runbooks/LAB_SETUP_ZH.md). Frozen paired baseline:

```bash
cd week4
export MODEL="$HOME/models/qwen25coder3b"
python ../week3/lab_check.py --model "$MODEL"
python -m unittest -v test_week4
bash run_w4.sh
```

O2 LoRA and controls are documented in the paired index and the runbook. The four-position tables need only the committed per-item CSVs:

```bash
cd week4
python w4_layout_tables.py --data-root results \
  --out docs/layout/Layout_Test_Results.md
```

## Layout of this directory

- `docs/`: summaries, runbook, paired/layout/LCC reports.
- `manifests/`: data identity and audit records.
- `annotations/`: LCC human annotations.
- `results/`: committed per-item and comparison outputs; large weights/results not tracked.
- `w4_*.py` / `lcc_*.py`: experiment, evaluation and table-generation scripts; `build_w4_grid.sh` and `run_w4_grid.sh` build/run the numbering x mask grid.
- `test_week4.py`: unit tests.
