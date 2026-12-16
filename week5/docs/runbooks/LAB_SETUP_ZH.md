# Week 5 实验室运行手册（Linux / GPU）

本手册只列出**后续**要运行的命令。当前分支保留了原始协议结果，并已加入修正版 v2 程序；本手册中的命令用于复现原始结果，新的 v2 实验尚未在本检出中执行。

> **2026-12-16 修正版：** 本手册主体描述的是 `088a986` 原始协议（旧 `w5_hard.py`/`w5_lcc_eval.py`），只能用于复现旧结果。新实验请使用 `w5_hard_v2.py`、`w5_lcc_eval_v2.py`、`w5_reaggregate.py` 以及更新后的共享模块，并按[Week 5 实验修正指南](../WEEK5_EXPERIMENT_CORRECTION_GUIDE_ZH.md)中的命令执行。

## 0. 环境与代码

与 Week 4 使用同一套环境（详见 [Week 4 运行手册](../../../week4/docs/runbooks/LAB_SETUP_ZH.md)）：

```bash
git clone -b week5 https://github.com/ruaruascandy/efficient_attention_for_long_context_code.git
cd efficient_attention_for_long_context_code
python3 -m venv ~/venvs/w5 && source ~/venvs/w5/bin/activate
pip install -U pip
pip install torch==2.6.0 --index-url https://download.pytorch.org/whl/cu124
pip install "transformers==4.57.1" "tokenizers==0.22.1" numpy huggingface_hub peft
cd week5
```

Qwen 权重的获取方式与 Week 4 相同，例如：

```bash
export MODEL=$HOME/models/Qwen2.5-Coder-3B-Instruct
python -c "from huggingface_hub import snapshot_download; snapshot_download('Qwen/Qwen2.5-Coder-3B-Instruct', local_dir='$MODEL')"
python ../week3/lab_check.py --model "$MODEL"
```

## 1. 不需要模型权重的检查

```bash
python -m unittest -v test_week5
```

测试不加载模型、不训练参数。通过后再继续。

LCC 的 30 条人工核验样本上下文不提交在仓库中。若本机还没有：
```bash
python ../week4/lcc_sample.py --n 30 --seed 20261207 \
  --out ../week4/results/lcc_sample_30
```
（使用 HuggingFace datasets-server，固定 seed 20261207；也可以从 Week 4 机器直接复制 `week4/results/lcc_sample_30/sample.jsonl`。）

## 2. 非复制依赖 benchmark

先把已经人工核验的 30 条样本转换成 Week 5 的依赖 benchmark（24 条非复制依赖行）：

```bash
python w5_dep_bench.py build \
  --sample ../week4/results/lcc_sample_30/sample.jsonl \
  --csv ../week4/annotations/lcc/LCC_Sample_Verification_ZH.csv \
  --out manifests/lcc/W5_Dependency_Benchmark_Dev.json \
  --out-jsonl results/w5_dep_bench_dev.jsonl \
  --source lcc_validation
python w5_dep_bench.py audit \
  --manifest manifests/lcc/W5_Dependency_Benchmark_Dev.json \
  --sample ../week4/results/lcc_sample_30/sample.jsonl \
  --csv ../week4/annotations/lcc/LCC_Sample_Verification_ZH.csv \
  --out results/w5_dep_audit_dev.json
```

### 可选：扩充非复制依赖 benchmark

```bash
python w5_dep_bench.py sample --n 100 --scan 1500 --split test \
  --seed 20261216 --skip-docstring \
  --exclude-sample ../week4/results/lcc_sample_30/sample.jsonl \
  --out-dir results/w5_dep_sample_100
```

人工填写 `results/w5_dep_sample_100/worksheet.csv` 的
`verdict_target_ok`（yes/no）、`verdict_copyable`（必须为 no）、
`evidence_lines`（行号；多行用 `;`，区间用 `a-b`）以及 `evidence_note`/`reviewer`/`date`。
然后把填写完成的 worksheet 作为 `--csv` 交给下一条命令：

```bash
python w5_dep_bench.py build \
  --sample results/w5_dep_sample_100/sample.jsonl \
  --csv results/w5_dep_sample_100/worksheet.csv \
  --out manifests/lcc/W5_Dependency_Benchmark_Test100.json \
  --out-jsonl results/w5_dep_bench_test100.jsonl \
  --source lcc_test
```

benchmark 的 manifest 只保存上下文/目标的哈希和行级标签；`sample.jsonl`
及 `out-jsonl` 中包含上下文，运行时仅保存在本地。

## 3. 自动排序数据与线性排序器

```bash
# 复用 Week 4 的 train/val/test 划分（873/201/199），只重建精确标识符候选池
python w5_rank_data.py \
  --week4-data ../week4/results/lcc_rank_data_v2 \
  --out results/lcc_rank_data_w5
```

Week 5 不再重新扫描 LCC：Week 4 已经观察过完整 10,000 条 test，且 Week 5 的精确标识符池更严格，
再次从 test 重新抽取并排除 Week 4 数据会得到 0 条。现在直接复用 Week 4 的
`lcc_rank_data_v2` 划分：train/validation 只保留 Week 5 候选池同时包含正例和负例的行；
test 保留全部 199 条源 test 行，正确证据未进入新候选池的样本仍计入最终评价。
由于该划分在 Week 4 已经观察过，Week 5 test 上的结果属于复测/诊断比较。
如果 `../week4/results/lcc_rank_data_v2` 不在本机，先从 Week 4 机器复制或按 Week 4 手册重建。

```bash
# 只训练一个小型线性排序器（CPU），不是 LLM/LoRA 训练
python w5_ranker.py \
  --data results/lcc_rank_data_w5 \
  --dep-manifest manifests/lcc/W5_Dependency_Benchmark_Dev.json \
  --dep-sample ../week4/results/lcc_sample_30/sample.jsonl \
  --out results/lcc_ranker_w5.json \
  --report docs/lcc/LCC_Ranker_v2.md
```

输出 JSON 同时保存拟合模型（`features`/`mean`/`std`/`w`/`b`），后续
`w5_lcc_eval.py --methods ...,learned --ranker results/lcc_ranker_w5.json`
直接加载它。

## 4. 更复杂的非饱和任务数据

```bash
python w5_hard.py --distances 450 1646 4051 --per-distance 60 --out data_hard
# 可选：填充行标记 d 的命名对照（与 Week 4 n/d 对照一致）
python w5_hard.py --distances 450 1646 4051 --per-distance 60 \
  --filler-prefix d --out data_hard_d
```

每个 base 生成 4 个实例（2 twins × 2 queries），split 按 base 划分。
注意：当前两跳任务的查询 A/B 只切换两个本地链，且都需要相同的两个远端定义；它检验多跳远端证据
与 Attention Sink，不检验查询驱动的不同远端证据组选择。后者是 Week 6 的核心工作。

## 5. LCC 端到端推理（workstream A）

以下命令会加载 3B 模型并做前向推理。所有条件共享同一批上下文与目标。

```bash
python w5_lcc_eval.py --model "$MODEL" \
  --methods lexical_v2,distance,learned \
  --ranker results/lcc_ranker_w5.json \
  --budgets 64 128 \
  --variants fwd_first4 fwd \
  --score nll --out results/lcc_eval_3b
```

- `--methods lexical_v2,distance` 可在不训练线性排序器时先跑；要包含 `learned` 必须提供 `--ranker`。
- `--variants fwd_first4 fwd` 同时给出有/无 first:4 sink 的对照；需要时可加 `back_first4`、`back`。
- 默认会跑 `full`、`window=64`、`local_global=64:first:4` 基线；可用 `--no-baselines` 关闭。
- 远端证据预算按完整上下文分词后的 token 位置并集计费，实际选中的 token 数不会超过 `budget`。
- 只做贪心生成下一行（exact match / edit similarity）时加 `--score both --gen-max-tokens 64`；生成比 teacher-forced 评分慢很多。
- 超过 `--max-tokens`（默认 12288）的行会跳过；结果 `metrics.json` 的 `skipped` 会列出原因。
- 若模型权重路径的 tokenizer 与 bundled Qwen 不一致，可用 `--tokenizer <path>` 指定；默认使用 bundled Qwen（与 Week 3/4 一致）。

输出：`results/lcc_eval_3b/{per_item.csv,summary.csv,metrics.json}`。

## 6. 跨任务 / 跨模型验证（workstream C）

Qwen 3B 上跑 Week 5 两跳任务和 Week 3 needle 任务（tokenizer 使用 bundled Qwen 以保持数据 token 距离口径）：

```bash
python w5_cross_eval.py --model "$MODEL" \
  --tokenizer ../week3/_ref/tokenizer \
  --data data_hard/hard_test.jsonl \
  --masks "full,window=64,local_global=64:first:4,analyzer_fwd=64,analyzer_fwd_first4=64,cone_fwd=64,cone_fwd_first4=64,gold_fwd_first4=64" \
  --out results/cross_hard_3b

python w5_cross_eval.py --model "$MODEL" \
  --tokenizer ../week3/_ref/tokenizer \
  --data ../week3/data/needle_test.jsonl \
  --masks "full,window=64,local_global=64:first:4,analyzer_fwd=64,analyzer_fwd_first4=64,cone_fwd=64,cone_fwd_first4=64,gold_fwd_first4=64" \
  --out results/cross_needle_3b
```

Week 4 的 paired 数据也可用同一脚本（例如 `--data ../week4/data_fillers_d/paired_test.jsonl`）。
两跳任务的关键条件是 `cone_fwd_first4=64`（依赖锥全部节点 + first:4 sink）对
`cone_fwd=64`（无 sink）以及 `analyzer_fwd_first4=64`（只取最深叶子，预期会漏掉中间远端定义）。

`w5_cross_eval.py` 会把输入文件路径作为 `source_file` 参与汇总分组；
`data_hard/hard_test.jsonl` 与 `data_hard_d/hard_test.jsonl` 即使文件名相同也不会合并统计。
批量脚本 `run_w5_cross.sh` 的输出子目录名包含父目录名，避免第二次运行覆盖第一次结果。

### 换模型家族

```bash
export MODEL=$HOME/models/Qwen2.5-Coder-7B-Instruct
python w5_cross_eval.py --model "$MODEL" \
  --tokenizer ../week3/_ref/tokenizer \
  --data data_hard/hard_test.jsonl \
  --masks "full,window=64,local_global=64:first:4,cone_fwd_first4=64,cone_fwd=64" \
  --out results/cross_hard_7b

export MODEL=/path/to/Llama-3.2-3B-Instruct
python w5_cross_eval.py --model "$MODEL" \
  --data data_hard/hard_test.jsonl \
  --masks "full,window=64,local_global=64:first:4,cone_fwd_first4=64,cone_fwd=64" \
  --out results/cross_hard_llama3b
```

不传 `--tokenizer` 时加载模型目录自带的 tokenizer。脚本首先检查 0–9 是否为单 token；
若某模型 tokenizer 不满足该条件会直接报错，需换用支持 10 类单 token 读出的模型。
不同 tokenizer 下同一代码的 token 距离可能变化；结果中记录了实际 `n_tokens` 和 `gold_gap`。

可选 PEFT adapter：在任一命令上加 `--adapter /path/to/adapter`。

## 7. 产出目录

| 命令 | 主要产出 |
|---|---|
| `w5_dep_bench.py build` | `manifests/lcc/W5_Dependency_Benchmark_*.json`；可选本地 `results/w5_dep_bench_*.jsonl` |
| `w5_rank_data.py` | `results/lcc_rank_data_w5/{train,val,test}.jsonl`、`manifest.json` |
| `w5_ranker.py` | `results/lcc_ranker_w5.json`、`docs/lcc/LCC_Ranker_v2.md` |
| `w5_lcc_eval.py` | `results/<tag>/{per_item.csv,summary.csv,metrics.json}` |
| `w5_cross_eval.py` | `results/<tag>/{per_item.csv,summary.csv,metrics.json,paired_vs_full.csv,paired_sink.csv}` |

仓库的 `.gitignore` 会忽略 `results/`；需要归档时请按 Week 4 的做法显式 `git add -f` 或只提交 manifest/报告。

## 8. 运行前检查清单

- [ ] `python -m unittest -v test_week5` 通过。
- [ ] `week4/results/lcc_sample_30/sample.jsonl` 存在（或已用固定 seed 重建）。
- [ ] benchmark manifest 已生成并通过 `w5_dep_bench.py audit`。
- [ ] `../week4/results/lcc_rank_data_v2/{train,val,test}.jsonl` 存在（Week 5 复用该划分）。
- [ ] `w5_rank_data.py` 输出目录含 `train/val/test.jsonl` 和 `manifest.json`。
- [ ] 至少先跑 `--methods lexical_v2,distance`；有排序器后再加入 `learned`。
- [ ] 长上下文显存不足时先减小 `--limit` 或降低 `--max-tokens`，并记录被跳过的样本。
- [ ] 记录模型路径、tokenizer 路径、环境版本和完整命令；脚本会把它们写入 `metrics.json` / per-item 输出。
