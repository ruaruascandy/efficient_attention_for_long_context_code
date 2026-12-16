# Week 5 — remote evidence on real code

**Language / 语言:** [English](#english) · [中文](#中文)

## English

Week 5 follows the three next steps in the [Week 4 English summary](../week4/docs/summary/WEEK4_WORK_SUMMARY_EN.md). The Week-5 programs are written; **no LLM inference or LLM/LoRA training has been run in this branch yet**.

### What is implemented

| Workstream | Programs | Purpose |
|---|---|---|
| A. LCC end-to-end masks | `w5_lcc_eval.py`, `w5_candidates.py`, `w5_masks.py`, `w5_model.py` | Teacher-forced (and optional greedy) evaluation of `selected_fwd_first4` masks on reviewed LCC-Python rows |
| B. Real-code selector v2 | `w5_rank_data.py`, `w5_ranker.py`, `w5_dep_bench.py` | Exact identifier candidate pool, fixed-intercept linear ranker, automatic copy-completion data, non-copy dependency benchmark |
| C. Cross-task / cross-model | `w5_hard.py`, `w5_cross_eval.py`, `w5_analyze.py`, `w5_masks.py` | Two-hop non-saturated task and generic digit-readout mask evaluation for other tasks/models |

Shared helpers are in `w5_common.py`; unit tests are in `test_week5.py`. The mask `selected_fwd_first4` is the LCC counterpart of Week 4's `analyzer_fwd_first4` (local window + first-4 attention sinks + forward selected remote evidence). For synthetic tasks, `cone_fwd_first4` uses the complete dependency cone, needed for the two-hop task, while `analyzer_fwd_first4` keeps the Week-4 deepest-leaf analyzer semantics.

### Start here

- [Week 5 plan (English)](docs/WEEK5_PLAN_EN.md) · [Week 5 实验计划（中文）](docs/WEEK5_PLAN_ZH.md)
- [Lab runbook (Chinese, all commands)](docs/runbooks/LAB_SETUP_ZH.md)
- [Week 4 summary (English)](../week4/docs/summary/WEEK4_WORK_SUMMARY_EN.md) · [Week 4 总结（中文）](../week4/docs/summary/WEEK4_WORK_SUMMARY_ZH.md)
- Dependency benchmark manifest generated from the 24 reviewed non-copy rows: `manifests/lcc/W5_Dependency_Benchmark_Dev.json`

### Planned sequence (not run yet)

```bash
cd week5
python -m unittest -v test_week5

# 1) benchmark + ranking data + linear ranker (no LLM)
python w5_dep_bench.py build --sample ../week4/results/lcc_sample_30/sample.jsonl \
  --csv ../week4/annotations/lcc/LCC_Sample_Verification_ZH.csv \
  --out manifests/lcc/W5_Dependency_Benchmark_Dev.json \
  --out-jsonl results/w5_dep_bench_dev.jsonl
python w5_rank_data.py --n 10000 --split test --start 0 --batch 100 --sleep 2 \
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

### File layout

- `w5_common.py`: paths, tokenization/line-offset helpers, statistics wrappers.
- `w5_candidates.py`: exact identifier matching, v2 features, selector orders, linear-ranker container.
- `w5_masks.py`: `full`, `window`, `local_global`, evidence (`fwd`/`back`, optional first-4 sinks), mask parser and audit.
- `w5_analyze.py`: Week-4 deepest-leaf analyzer and full dependency-cone spans.
- `w5_model.py`: tokenizer/model loading, hidden extraction, digit readout, token NLL, greedy decoding.
- `w5_lcc_eval.py`: workstream A evaluation.
- `w5_rank_data.py`, `w5_ranker.py`: workstream B automatic ranking data and v2 ranker.
- `w5_dep_bench.py`: workstream B non-copy dependency benchmark (`sample` / `build` / `audit`).
- `w5_hard.py`, `w5_cross_eval.py`: workstream C task generator and evaluation.

## 中文

Week 5 按 [Week 4 中文总结](../week4/docs/summary/WEEK4_WORK_SUMMARY_ZH.md) 的三个后续方向展开。目前 **Week 5 程序已全部写好；本分支尚未运行任何 LLM 推理，也未运行 LLM/LoRA 训练**。

### 已实现内容

| 工作流 | 程序 | 用途 |
|---|---|---|
| A. LCC 端到端掩码 | `w5_lcc_eval.py`、`w5_candidates.py`、`w5_masks.py`、`w5_model.py` | 在人工核验的 LCC-Python 样本上 teacher-forced（可选贪心）评估 `selected_fwd_first4` 掩码 |
| B. 真实代码选择器 v2 | `w5_rank_data.py`、`w5_ranker.py`、`w5_dep_bench.py` | 精确标识符候选池、修复截距的线性排序器、自动整行复制数据、非复制依赖 benchmark |
| C. 跨任务 / 跨模型 | `w5_hard.py`、`w5_cross_eval.py`、`w5_analyze.py`、`w5_masks.py` | 两跳非饱和任务与通用数字读出掩码评估 |

共享工具在 `w5_common.py`，单元测试在 `test_week5.py`。`selected_fwd_first4` 是 LCC 中对 Week 4 `analyzer_fwd_first4` 的对应（局部窗口 + 前 4 个 attention sink + 前向选中的远端证据）。合成任务里 `cone_fwd_first4` 使用完整依赖锥（两跳任务需要），`analyzer_fwd_first4` 保持 Week 4 的最深叶子分析器语义。

### 从这里开始

- [Week 5 plan (English)](docs/WEEK5_PLAN_EN.md) · [Week 5 实验计划（中文）](docs/WEEK5_PLAN_ZH.md)
- [实验室运行手册（中文，全部命令）](docs/runbooks/LAB_SETUP_ZH.md)
- [Week 4 summary (English)](../week4/docs/summary/WEEK4_WORK_SUMMARY_EN.md) · [Week 4 总结（中文）](../week4/docs/summary/WEEK4_WORK_SUMMARY_ZH.md)
- 由 24 条人工核验非复制行生成的依赖 benchmark manifest：`manifests/lcc/W5_Dependency_Benchmark_Dev.json`

### 计划执行顺序（尚未运行）

```bash
cd week5
python -m unittest -v test_week5

# 1) benchmark + 排序数据 + 线性排序器（不涉及 LLM）
python w5_dep_bench.py build --sample ../week4/results/lcc_sample_30/sample.jsonl \
  --csv ../week4/annotations/lcc/LCC_Sample_Verification_ZH.csv \
  --out manifests/lcc/W5_Dependency_Benchmark_Dev.json \
  --out-jsonl results/w5_dep_bench_dev.jsonl
python w5_rank_data.py --n 10000 --split test --start 0 --batch 100 --sleep 2 \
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

### 文件布局

- `w5_common.py`：路径、tokenize/行偏移工具、统计封装。
- `w5_candidates.py`：精确标识符匹配、v2 特征、选择器排序、线性排序器容器。
- `w5_masks.py`：`full`、`window`、`local_global`、证据掩码（`fwd`/`back`，可选 `first:4` sink）、解析与审计。
- `w5_analyze.py`：Week 4 最深叶子分析器与完整依赖锥 spans。
- `w5_model.py`：tokenizer/模型加载、hidden 提取、数字读出、token NLL、贪心解码。
- `w5_lcc_eval.py`：工作流 A 推理评估。
- `w5_rank_data.py`、`w5_ranker.py`：工作流 B 自动排序数据与 v2 排序器。
- `w5_dep_bench.py`：工作流 B 非复制依赖 benchmark（`sample` / `build` / `audit`）。
- `w5_hard.py`、`w5_cross_eval.py`：工作流 C 任务生成与评估。
