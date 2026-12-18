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
- 审计同时调用与评估器相同的 tokenizer 前置检查：`encode(ctx+gt) == encode(ctx)+encode(gt)`、
  `remote_map` 行数与 context 行数一致、总 token 不超过 12,288；dev 30 / annotate 70 / test 200
  全部通过（没有 boundary mismatch 或 mapping mismatch）。
- 文件哈希对 CRLF/CR 做 LF 归一化，Windows 与 Linux checkout 的 `file_sha256` 一致。

审计报告：[`manifests/lcc/LCC_Expand_Audit.json`](../manifests/lcc/LCC_Expand_Audit.json)。

## 2. 评估器修改

`w5_lcc_eval_v2.py` 现在支持：

- 标注可选：`--no-annotations` 用于无标注的 Test 200；`--require-annotations` 用于 Oracle70；
- 有标注行保留完整 31 条件；无标注行自动省略 `oracle_lines`，保留 29 个不依赖标注的条件；
- 评估前检查重复 index/context，发现重复直接报错，不浪费 GPU 时间；
- `--condition-include` / `--condition-exclude` 正则过滤 `condition_label`；
- `--preflight-only` / `--preflight-out`：不加载模型，用与正式评估完全相同的行准入和条件构造逻辑做 CPU 预检；
  一旦有 skipped 或条件错误直接返回非零；
- `--random-seeds` 从配置传入随机对照种子（不再依赖函数默认值）；
- per-item 额外记录 `annotated`、`target_type`、`evidence_strength`、`evidence_lines`；
- metrics 记录 `n_annotated`、`n_unannotated`、条件过滤和协议变体。

`w5_reaggregate.py` 增加 `--no-annotations` / `--allow-missing-annotations`：
对 Test 200 只输出 `all` 子集；对 Oracle70 仍按标注输出 `all`、`remote`、
`noncopy_code`、`copy`、`docstring` 子集，并按 `evidence_strength` 追加
`strength_strong` / `strength_partial` / `strength_copy` / `strength_docstring` 子集。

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
| audit inputs | `audit_required_files` 列出 dev30 与新增 4 份本地 `sample.jsonl`、标注和 manifest |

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

审计默认会读 4 份 `sample.jsonl`：dev30，以及 annotate70、test200、selected270。
后三份已随 `week5` 推送，实验室 `git pull` 即可得到；dev30 是之前 Week 4 的本地
样本（仓库仍不提交它）。另外还会读 `week4` 标注/manifest、两份 Oracle70 标注和新增
manifest；这些路径列在 `configs/lcc_expand_v1.json` 的 `audit_required_files` 中。
如果 dev30 缺失，按 [LCC_EXPANSION_ZH.md](LCC_EXPANSION_ZH.md) 恢复并核对哈希；
若只想先跳过审计，可加 `--skip-audit`（runner 仍会做 stage 预检）。
不要把 `RUN` 指向旧结果目录。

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
python w5_lcc_audit.py --out "$RUN/audit_report.json"
python w5_expand_runner.py --run-dir "$RUN" --dry-run --skip-audit

# 可选：单独做 CPU 预检（runner 也会自动执行相同的预检）
python w5_lcc_eval_v2.py --model "$M3" \
  --sample results/lcc_expand/selected_270/annotate_70/sample.jsonl \
  --annotations annotations/lcc/LCC_Oracle70_Annotations_EN.csv \
  --require-annotations --out "$RUN/_preflight_unused" \
  --preflight-only --preflight-out "$RUN/preflight_oracle70_manual.json"
python w5_lcc_eval_v2.py --model "$M3" \
  --sample results/lcc_expand/selected_270/test_200/sample.jsonl \
  --no-annotations --out "$RUN/_preflight_unused" \
  --preflight-only --preflight-out "$RUN/preflight_test200_manual.json"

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

- 把审计输出写到 `$RUN/audit_report.json`（不修改 git 跟踪的
  `manifests/lcc/LCC_Expand_Audit.json`），要求 `status=ok` 且 `file_sha256`
  与提交的参考审计一致；Linux 上的 CSV/JSON 行尾差异不会导致误判；
- GPU 前对每个 stage 运行 `w5_lcc_eval_v2.py --preflight-only`：
  只要出现 `tokenization_boundary_mismatch`、`remote_map` 行数不一致、annotation
  错误或任意 skipped，就直接退出，不会等到 GPU 跑完才在收尾报错；
- 锁定配置文件并写入 `$RUN/run_manifest.json`（含 config 哈希、git commit、模型路径、
  版本、命令、审计与预检信息）；分阶段多次调用时，之前会话保存在
  `run_manifest.json` 的 `history` 中，不会互相抹掉；
- 校验每个运行的实例数、条件数和逐题记录数（Oracle70 2,170；Test200 5,800）；
- 自动运行 `w5_reaggregate.py`，写出 `reports/summary_by_subset.csv` 和
  `reports/paired_nll.csv`；
- 已完成输出会跳过；已有完整评估但尚未汇总时复用评估并补汇总；半成品输出需换新
  `RUN` 或显式 `--force`；
- 如果 `per_item.csv` 已完整写完但 `metrics.json` / `summary.csv` 在收尾阶段失败，
  重跑 runner 会自动调用 `w5_lcc_eval_v2.py --finalize-only` 重建元数据和汇总，
  **不需要重新跑模型**（`per_item.csv` 记录数必须等于预期值）。

输出结构：

```text
$RUN/
  oracle70_3b/       {per_item.csv,summary.csv,metrics.json,run.log,reports/}
  oracle70_7b/
  baseline_test200_3b/
  baseline_test200_7b/
  audit_report.json
  audit.log
  preflight_oracle70.json
  preflight_baseline_test200.json
  run_manifest.json
```

如果实验室模型路径不是默认的 `M3` / `M7`，可用
`--model-path 3b=/path/to/model --model-path 7b=/path/to/model` 覆盖；
`--model-path` 是通用接口，后续增加新模型键不需要改 runner 的参数缩写。

## 5. 运行位置

3B、7B 的 Oracle70 与基线实验都应在实验室机器上运行；本机不做模型推理。
`annotate_70`、`test_200`、`selected_270` 三份 `sample.jsonl` 已随 `week5` 推送；
如果实验室缺少 dev30 的 `week4/results/lcc_sample_30/sample.jsonl`，先按
[LCC_EXPANSION_ZH.md](LCC_EXPANSION_ZH.md) 恢复并核对 manifest 哈希；
只想跳过审计时可给 runner 加 `--skip-audit`（GPU 前的 stage 预检仍会执行）。
