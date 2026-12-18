# LCC 扩充集：Oracle70 与 3B/7B 基线实验配置

本文档记录 30 dev + 70 annotate + 200 test 扩充之后的评估入口、去重审计和固定实验配置。
原始 30 条 dev 保持不变（`week4/results/lcc_sample_30`），旧结果仍作为开发诊断参照。

## 1. 数据与去重审计（2026-12-18）

最终 70 条人工标注已放入：

```text
week5/annotations/lcc/LCC_Oracle70_Annotations_EN.csv   # 正式标注，英文说明
week5/annotations/lcc/LCC_Oracle70_Annotations_ZH.csv   # 中文说明版本
```

去重与标注完整性检查：

```bash
cd week5
python w5_lcc_audit.py --out manifests/lcc/LCC_Expand_Audit.json
```

审计脚本检查 index、context、target、20 行 shingle、manifest 哈希、标注 ID/证据行范围、
copyable 一致性和 EN/ZH 标签一致性。当前结果：

- dev 30 / annotate 70 / test 200 两两不重叠，selected 270 = annotate 70 + test 200；
- 每个子集内部及跨子集均无重复 index、重复 context、重复 target 或 20 行 shingle 重叠；
- 70 条标注全部 `verdict_target_ok=yes`：code 68、docstring 2；
- copyable yes 16 / no 54；evidence_strength 为 strong 16、partial 36、copy 16、docstring 2；
- 68 条非 docstring 行均至少有标注证据；2 条 docstring 行为空证据；
- 所有 evidence line 均在 context 范围内；EN 与 ZH 的标签字段完全一致。

审计报告：[`manifests/lcc/LCC_Expand_Audit.json`](../manifests/lcc/LCC_Expand_Audit.json)。

## 2. 评估器修改

`w5_lcc_eval_v2.py` 现在支持：

- 标注可选：`--no-annotations` 用于无标注的 Test 200；`--require-annotations` 用于 Oracle70；
- 有标注行保留完整 31 条件；无标注行自动省略 `oracle_lines`，保留 29 个不依赖标注的条件；
- 评估前检查重复 index/context，发现重复直接报错，不浪费 GPU 时间；
- `--condition-include` / `--condition-exclude` 正则过滤 `condition_label`；
- per-item 额外记录 `annotated`、`target_type`、`evidence_strength`、`evidence_lines`；
- metrics 记录 `n_annotated`、`n_unannotated`、条件过滤和协议变体。

`w5_reaggregate.py` 增加 `--no-annotations` / `--allow-missing-annotations`：
对 Test 200 只输出 `all` 子集；对 Oracle70 仍按标注输出 `all`、`remote`、
`noncopy_code`、`copy`、`docstring` 子集。

## 3. 固定实验配置

配置文件：[`configs/lcc_expand_v1.json`](../configs/lcc_expand_v1.json)（`config_id=lcc_expand_v1`）。

统一设置（3B 与 7B 完全相同）：

| 项目 | 值 |
|---|---|
| tokenizer | bundled Qwen tokenizer |
| dtype / attention | bfloat16 / sdpa |
| local window | 64 tokens（fixed prefix，remote 位置 `[4, cut)`） |
| methods | lexical_v2, distance, learned |
| budgets | 64, 128 |
| variants | fwd_first4, fwd |
| score | teacher-forced NLL |
| max tokens | 12,288 |
| ranker | `results/lcc_ranker_w5.json` |
| random seeds | 11, 29, 47 |

两个固定阶段：

| 阶段 | 数据 | 标注 | 条件数 | 每模型记录数 |
|---|---|---|---:|---:|
| `oracle70` | annotate 70 | EN annotations | 31（含 2 个 oracle_lines） | 70 × 31 = 2,170 |
| `baseline_test200` | test 200 | 无 | 29（无 oracle） | 200 × 29 = 5,800 |

`oracle70` 包含全部 31 个条件，因此同时提供 70 条上的 baselines、selectors、
pinned/recent/random 对照和 oracle 参照；`baseline_test200` 是独立的无标注测试。
旧 dev 30 的 v2 结果（`results/revision_20261216_215803/lcc_3b`、`lcc_7b`）
继续作为开发集参照，不重复运行。

## 4. 实验室运行命令

先确认实验室的原始样本文件存在（`results/lcc_expand/selected_270/` 下的
`sample.jsonl` 被 git 忽略；如果缺失，按 [LCC_EXPANSION_ZH.md](LCC_EXPANSION_ZH.md)
重新生成并核对哈希）。不要把 `RUN` 指向旧结果目录。

```bash
source "$HOME/venv-week3/bin/activate"
cd "$HOME/proj/efficient_attention_for_long_context_code/week5"
git pull --ff-only origin week5
git rev-parse --short HEAD
python -m unittest -q test_week5

export M3="$HOME/models/qwen25coder3b"
export M7="/scratch/$USER/models/qwen25coder7b"
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
export RUN="results/expand_$(date +%Y%m%d_%H%M%S)"
mkdir -p "$RUN"

# 审计 + dry-run（不加载模型）
python w5_lcc_audit.py --out manifests/lcc/LCC_Expand_Audit.json
python w5_expand_runner.py --run-dir "$RUN" --dry-run --skip-audit

# 先跑 Oracle70（3B + 7B）；也可以两个阶段一起跑
python w5_expand_runner.py --run-dir "$RUN" --models 3b 7b --stage oracle70

# 固定配置的 3B / 7B 基线实验（Test 200）
python w5_expand_runner.py --run-dir "$RUN" --models 3b 7b --stage baseline_test200

# 或一次按顺序跑完（建议放进 tmux/nohup 挂机）
python w5_expand_runner.py --run-dir "$RUN" --models 3b 7b --stage all \
  > "$RUN/runner_stdout.log" 2>&1
tail -f "$RUN/runner_stdout.log"
```

Runner 会：

- 先运行 `w5_lcc_audit.py`，要求 `status=ok`；
- 锁定配置文件并写入 `$RUN/run_manifest.json`（含 config 哈希、git commit、模型路径、
  版本、命令、审计信息）；
- 校验每个运行的实例数、条件数和逐题记录数（Oracle70 2,170；Test200 5,800）；
- 自动运行 `w5_reaggregate.py`，写出 `reports/summary_by_subset.csv` 和
  `reports/paired_nll.csv`；
- 已完成输出会跳过；已有完整评估但尚未汇总时复用评估并补汇总；半成品输出需换新
  `RUN` 或显式 `--force`。

输出结构：

```text
$RUN/
  oracle70_3b/       {per_item.csv,summary.csv,metrics.json,run.log,reports/}
  oracle70_7b/
  baseline_test200_3b/
  baseline_test200_7b/
  audit.log
  run_manifest.json
```

## 5. 运行位置

3B、7B 的 Oracle70 与基线实验都应在实验室机器上运行；本机不做模型推理。
如果实验室还没有 `results/lcc_expand/selected_270/` 下的原始 `sample.jsonl`，
先按 [LCC_EXPANSION_ZH.md](LCC_EXPANSION_ZH.md) 生成并核对 manifest 哈希。
