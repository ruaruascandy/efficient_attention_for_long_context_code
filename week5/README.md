# Week 5 — remote evidence on real code

**Language / 语言:** [English](#english) · [中文](#中文)

## English

Week 5 follows the three next steps in the [Week 4 English summary](../week4/docs/summary/WEEK4_WORK_SUMMARY_EN.md). The original 3B/7B results are committed (`results/`), and the corrected v2 protocol has been implemented after external review; **no new v2 GPU run is recorded in this checkout yet**.

### Corrected v2 protocol (2026-12-16)

The original `088a986` protocol had known measurement errors (legacy PPL averaging, two-hop answer cancellation, line-based visibility/budget mismatch, and missing matched controls). New experiments must use:

- `w5_hard_v2.py`: 2 d x 2 p x 2 query design, `--no-fillers`, and `validate_axes`;
- `w5_lcc_eval_v2.py`: fixed completion prefix, actual remote-position budgets, pinned/continuous/random/oracle controls, and corrected PPL aggregation via `w5_reaggregate.py`;
- updated `w5_candidates.py`, `w5_masks.py`, and `w5_cross_eval.py` (remote positions, `pin_context`, d/p/query axis statistics, program-level and layout-paired summaries);
- `w5_reaggregate.py`: CPU-only re-aggregation of old per-item CSVs (mean NLL, macro PPL, corpus PPL, legacy item-PPL).

The original `w5_hard.py`, `w5_lcc_eval.py`, and committed `results/` remain as the diagnostic record of the pre-correction protocol. Full implementation instructions are in the [correction guide](docs/WEEK5_EXPERIMENT_CORRECTION_GUIDE_EN.md) ([中文](docs/WEEK5_EXPERIMENT_CORRECTION_GUIDE_ZH.md)).

### What is implemented

| Workstream | Programs | Purpose |
|---|---|---|
| A. LCC end-to-end masks | `w5_lcc_eval.py`, `w5_candidates.py`, `w5_masks.py`, `w5_model.py` | Teacher-forced (and optional greedy) evaluation of `selected_fwd_first4` masks on reviewed LCC-Python rows |
| B. Real-code selector v2 | `w5_rank_data.py`, `w5_ranker.py`, `w5_dep_bench.py` | Exact identifier candidate pool, fixed-intercept linear ranker, automatic copy-completion data, non-copy dependency benchmark |
| C. Cross-task / cross-model | `w5_hard.py`, `w5_cross_eval.py`, `w5_analyze.py`, `w5_masks.py` | Two-hop non-saturated task and generic digit-readout mask evaluation for other tasks/models |

Shared helpers are in `w5_common.py`; unit tests are in `test_week5.py`. The mask `selected_fwd_first4` is the LCC counterpart of Week 4's `analyzer_fwd_first4` (local window + first-4 attention sinks + forward selected remote evidence). For synthetic tasks, `cone_fwd_first4` uses the complete dependency cone, needed for the two-hop task, while `analyzer_fwd_first4` keeps the Week-4 deepest-leaf analyzer semantics.

### Start here

- [Week 5 correction guide (English)](docs/WEEK5_EXPERIMENT_CORRECTION_GUIDE_EN.md) · [Week 5 实验修正指南（中文）](docs/WEEK5_EXPERIMENT_CORRECTION_GUIDE_ZH.md)
- [Week 5 experimental report (English)](docs/Week5_Experimental_Report_EN.md) · [Week 5 实验报告（中文）](docs/Week5_Experimental_Report_ZH.md)
- [LCC expansion dataset (English)](docs/LCC_EXPANSION_EN.md) · [LCC 数据集扩充说明（中文）](docs/LCC_EXPANSION_ZH.md)
- [Oracle70 and 3B/7B baseline configuration (English)](docs/LCC_ORACLE70_BASELINE_EN.md) · [Oracle70 与 3B/7B 基线实验配置（中文）](docs/LCC_ORACLE70_BASELINE_ZH.md)
- [Week 5 plan (English)](docs/WEEK5_PLAN_EN.md) · [Week 5 实验计划（中文）](docs/WEEK5_PLAN_ZH.md)
- [Lab runbook (English, all commands)](docs/runbooks/LAB_SETUP_EN.md) · [实验室运行手册（中文，全部命令）](docs/runbooks/LAB_SETUP_ZH.md)
- [Week 4 summary (English)](../week4/docs/summary/WEEK4_WORK_SUMMARY_EN.md) · [Week 4 总结（中文）](../week4/docs/summary/WEEK4_WORK_SUMMARY_ZH.md)
- Dependency benchmark manifest generated from the 24 reviewed non-copy rows: `manifests/lcc/W5_Dependency_Benchmark_Dev.json`

### Original 088a986 sequence (historical reproduction; use the correction guide for v2)

```bash
cd week5
python -m unittest -v test_week5

# 1) benchmark + ranking data + linear ranker (no LLM)
python w5_dep_bench.py build --sample ../week4/results/lcc_sample_30/sample.jsonl \
  --csv ../week4/annotations/lcc/LCC_Sample_Verification_ZH.csv \
  --out manifests/lcc/W5_Dependency_Benchmark_Dev.json \
  --out-jsonl results/w5_dep_bench_dev.jsonl
python w5_rank_data.py --week4-data ../week4/results/lcc_rank_data_v2 \
  --out results/lcc_rank_data_w5
python w5_ranker.py --data results/lcc_rank_data_w5

# 2) two-hop task data (no model)
python w5_hard.py --distances 450 1646 4051 --per-distance 60 --out data_hard

# 3) LLM evaluations (need MODEL; see runbook)
export MODEL=$HOME/models/Qwen2.5-Coder-3B-Instruct
python w5_lcc_eval.py --model "$MODEL" --methods lexical_v2,distance \
  --budgets 64 128 --variants fwd_first4 fwd --score nll --out results/lcc_eval_3b
python w5_cross_eval.py --model "$MODEL" --tokenizer ../week3/_ref/tokenizer \
  --data data_hard/hard_test.jsonl \
  --masks "full,window=64,local_global=64:first:4,cone_fwd=64,cone_fwd_first4=64" \
  --out results/cross_hard_3b
```

See the runbook for the full LCC annotation-benchmark commands, ranker options and multi-model commands. Results are written under `week5/results/` (ignored by git by default); manifests and reports are the intended committed artifacts.

Week-5 ranking data **reuses the observed Week-4 split** (873/201/199 rows) instead of rescanning LCC: train/validation keep rows whose exact-identifier pool has both a positive and a negative candidate; the test split keeps every Week-4 test row, including rows whose correct evidence misses the new pool, so it remains in the final denominator. These test numbers are therefore a re-test/diagnostic comparison.

**Week 6 scope note:** the current Week-5 experiments are retained as a deeper study of the Week-4 findings. The core learned query-driven joint/group selector with shared evidence-cost deduplication remains Week-6 work. In particular, `w5_hard.py` switches between two local query branches but both query variants require the same two remote definitions; it does not test query-driven selection of different remote evidence groups.

### File layout

- `w5_common.py`: paths, tokenization/line-offset helpers, statistics wrappers.
- `w5_candidates.py`: exact identifier matching, v2 features, selector orders, linear-ranker container.
- `w5_masks.py`: `full`, `window`, `local_global`, evidence (`fwd`/`back`, optional first-4 sinks), mask parser and audit.
- `w5_analyze.py`: Week-4 deepest-leaf analyzer and full dependency-cone spans.
- `w5_model.py`: tokenizer/model loading, hidden extraction, digit readout, token NLL, greedy decoding.
- `w5_lcc_eval.py`: workstream A evaluation.
- `w5_lcc_eval_v2.py`: corrected fixed-prefix LCC protocol with 31 conditions.
- `w5_reaggregate.py`: corrected PPL/NLL subset and paired re-aggregation.
- `w5_lcc_audit.py`: expanded-LCC dedup and annotation audit.
- `w5_expand_runner.py`, `configs/lcc_expand_v1.json`: frozen Oracle70 / Test200 lab runner and configuration.
- `w5_rank_data.py`, `w5_ranker.py`: workstream B automatic ranking data and v2 ranker.
- `w5_dep_bench.py`: workstream B non-copy dependency benchmark (`sample` / `build` / `audit`).
- `w5_hard.py`, `w5_hard_v2.py`, `w5_cross_eval.py`: original and corrected v2 task generators/evaluation.

## 中文

Week 5 按 [Week 4 中文总结](../week4/docs/summary/WEEK4_WORK_SUMMARY_ZH.md) 的三个后续方向展开。原始的 3B/7B 结果已提交（`results/`）；外部审查后已实现修正版 v2 协议；**当前检出尚无新的 v2 GPU 运行结果**。

### 修正版 v2 协议（2026-12-16）

原始 `088a986` 协议存在已知测量错误（旧 PPL 平均、两跳答案抵消、按行与按位置的可见性/预算不一致、缺少匹配对照）。新实验必须使用：

- `w5_hard_v2.py`：2 d × 2 p × 2 query 设计、`--no-fillers`、`validate_axes`；
- `w5_lcc_eval_v2.py`：固定补全前缀、按真实远端位置计费、pinned/连续/随机/oracle 对照，并通过 `w5_reaggregate.py` 修正 PPL 聚合；
- 更新后的 `w5_candidates.py`、`w5_masks.py`、`w5_cross_eval.py`（远端位置、`pin_context`、d/p/query 轴统计、程序级与布局配对汇总）；
- `w5_reaggregate.py`：仅 CPU 的旧逐题 CSV 复算（mean NLL、macro PPL、corpus PPL、旧逐样本 PPL）。

原始 `w5_hard.py`、`w5_lcc_eval.py` 与已提交的 `results/` 保留为修正前协议的诊断记录。完整实现说明见 [修正指南](docs/WEEK5_EXPERIMENT_CORRECTION_GUIDE_ZH.md)。

### 已实现内容

| 工作流 | 程序 | 用途 |
|---|---|---|
| A. LCC 端到端掩码 | `w5_lcc_eval.py`、`w5_candidates.py`、`w5_masks.py`、`w5_model.py` | 在人工核验的 LCC-Python 样本上 teacher-forced（可选贪心）评估 `selected_fwd_first4` 掩码 |
| B. 真实代码选择器 v2 | `w5_rank_data.py`、`w5_ranker.py`、`w5_dep_bench.py` | 精确标识符候选池、修复截距的线性排序器、自动整行复制数据、非复制依赖 benchmark |
| C. 跨任务 / 跨模型 | `w5_hard.py`、`w5_cross_eval.py`、`w5_analyze.py`、`w5_masks.py` | 两跳非饱和任务与通用数字读出掩码评估 |

共享工具在 `w5_common.py`，单元测试在 `test_week5.py`。`selected_fwd_first4` 是 LCC 中对 Week 4 `analyzer_fwd_first4` 的对应（局部窗口 + 前 4 个 attention sink + 前向选中的远端证据）。合成任务里 `cone_fwd_first4` 使用完整依赖锥（两跳任务需要），`analyzer_fwd_first4` 保持 Week 4 的最深叶子分析器语义。

### 从这里开始

- [Week 5 correction guide (English)](docs/WEEK5_EXPERIMENT_CORRECTION_GUIDE_EN.md) · [Week 5 实验修正指南（中文）](docs/WEEK5_EXPERIMENT_CORRECTION_GUIDE_ZH.md)
- [Week 5 experimental report (English)](docs/Week5_Experimental_Report_EN.md) · [Week 5 实验报告（中文）](docs/Week5_Experimental_Report_ZH.md)
- [LCC expansion dataset (English)](docs/LCC_EXPANSION_EN.md) · [LCC 数据集扩充说明（中文）](docs/LCC_EXPANSION_ZH.md)
- [Oracle70 and 3B/7B baseline configuration (English)](docs/LCC_ORACLE70_BASELINE_EN.md) · [Oracle70 与 3B/7B 基线实验配置（中文）](docs/LCC_ORACLE70_BASELINE_ZH.md)
- [Week 5 plan (English)](docs/WEEK5_PLAN_EN.md) · [Week 5 实验计划（中文）](docs/WEEK5_PLAN_ZH.md)
- [Lab runbook (English, all commands)](docs/runbooks/LAB_SETUP_EN.md) · [实验室运行手册（中文，全部命令）](docs/runbooks/LAB_SETUP_ZH.md)
- [Week 4 summary (English)](../week4/docs/summary/WEEK4_WORK_SUMMARY_EN.md) · [Week 4 总结（中文）](../week4/docs/summary/WEEK4_WORK_SUMMARY_ZH.md)
- 由 24 条人工核验非复制行生成的依赖 benchmark manifest：`manifests/lcc/W5_Dependency_Benchmark_Dev.json`

### 原始 088a986 执行顺序（历史复现；新实验见修正指南）

```bash
cd week5
python -m unittest -v test_week5

# 1) benchmark + 排序数据 + 线性排序器（不涉及 LLM）
python w5_dep_bench.py build --sample ../week4/results/lcc_sample_30/sample.jsonl \
  --csv ../week4/annotations/lcc/LCC_Sample_Verification_ZH.csv \
  --out manifests/lcc/W5_Dependency_Benchmark_Dev.json \
  --out-jsonl results/w5_dep_bench_dev.jsonl
python w5_rank_data.py --week4-data ../week4/results/lcc_rank_data_v2 \
  --out results/lcc_rank_data_w5
python w5_ranker.py --data results/lcc_rank_data_w5

# 2) 两跳任务数据（不涉及模型）
python w5_hard.py --distances 450 1646 4051 --per-distance 60 --out data_hard

# 3) LLM 评估（需要 MODEL，完整命令见运行手册）
export MODEL=$HOME/models/Qwen2.5-Coder-3B-Instruct
python w5_lcc_eval.py --model "$MODEL" --methods lexical_v2,distance \
  --budgets 64 128 --variants fwd_first4 fwd --score nll --out results/lcc_eval_3b
python w5_cross_eval.py --model "$MODEL" --tokenizer ../week3/_ref/tokenizer \
  --data data_hard/hard_test.jsonl \
  --masks "full,window=64,local_global=64:first:4,cone_fwd=64,cone_fwd_first4=64" \
  --out results/cross_hard_3b
```

benchmark 扩充、排序器选项与多模型命令见运行手册。结果默认写在 `week5/results/`（被 git 忽略）；manifest 与报告是预期提交的产物。

Week 5 排序数据**复用已经观察过的 Week 4 划分**（873/201/199 条），不再重新扫描 LCC：train/validation 只保留精确标识符候选池同时包含正例和负例的行；test 保留全部 Week 4 test 行，包括正确证据未进入新候选池的样本，这些样本仍计入最终分母。因此 test 上的数字属于复测/诊断比较。

**Week 6 范围说明：** 当前 Week 5 实验保留为 Week 4 发现的深入研究。学习型查询驱动联合/证据组选择器与共享证据成本去重仍是 Week 6 的核心工作。特别是 `w5_hard.py` 只在两个本地查询分支间切换，A/B 两个查询变体都需要相同的两个远端定义；它不测试查询驱动的远端证据组选择差异。

### 文件布局

- `w5_common.py`：路径、tokenize/行偏移工具、统计封装。
- `w5_candidates.py`：精确标识符匹配、v2 特征、选择器排序、线性排序器容器。
- `w5_masks.py`：`full`、`window`、`local_global`、证据掩码（`fwd`/`back`，可选 `first:4` sink）、解析与审计。
- `w5_analyze.py`：Week 4 最深叶子分析器与完整依赖锥 spans。
- `w5_model.py`：tokenizer/模型加载、hidden 提取、数字读出、token NLL、贪心解码。
- `w5_lcc_eval.py`：工作流 A 推理评估。
- `w5_lcc_eval_v2.py`：修正后的固定前缀 LCC 协议（31 个条件）。
- `w5_reaggregate.py`：修正后的 PPL/NLL 子集与配对复算。
- `w5_lcc_audit.py`：LCC 扩充集去重与标注审计。
- `w5_expand_runner.py`、`configs/lcc_expand_v1.json`：冻结的 Oracle70 / Test200 实验室运行器与配置。
- `w5_rank_data.py`、`w5_ranker.py`：工作流 B 自动排序数据与 v2 排序器。
- `w5_dep_bench.py`：工作流 B 非复制依赖 benchmark（`sample` / `build` / `audit`）。
- `w5_hard.py`、`w5_hard_v2.py`、`w5_cross_eval.py`：原始与修正版 v2 任务生成/评估。
