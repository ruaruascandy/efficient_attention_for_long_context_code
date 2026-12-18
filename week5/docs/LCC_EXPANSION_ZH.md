# LCC 数据集扩充：30 dev + 70 annotate + 200 test

本次扩充使用 `week4/lcc_sample.py` 的固定 seed 抽样逻辑，从 LCC-Python
validation 中先抽取 **500 条候选样本**，再经过重复、长度和无效样本过滤，
最终选出 **270 条新样本**：

| 子集 | 数量 | 用途 | 是否与旧 dev 重叠 |
|---|---:|---|---|
| `week4/results/lcc_sample_30` | 30 | 原开发集（保持不变） | — |
| `results/lcc_expand/selected_270/annotate_70` | 70 | 人工标注（evidence lines / copyable / target type） | 否 |
| `results/lcc_expand/selected_270/test_200` | 200 | 独立留出测试集，不需要人工标注 | 否 |

**重要：** 抽样时必须指定新的 `--manifest-out`，不要覆盖
`week4/manifests/lcc/LCC_Sample_Manifest.json`（原 30 条的 manifest）。

## 1. 抽取 500 条候选样本

```bash
cd week5
python ../week4/lcc_sample.py \
  --split validation \
  --n 500 \
  --seed 20261217 \
  --out results/lcc_expand/candidates_500 \
  --manifest-out manifests/lcc/LCC_Expand500_Manifest.json
```

`lcc_sample.py` 按单行请求 datasets-server；如果遇到 HTTP 429，可以用同一抽样
逻辑的批量预取包装脚本（内部仍调用 `lcc_sample.main`，输出格式相同）：

```bash
python w5_lcc_sample_batch.py \
  --split validation \
  --n 500 \
  --seed 20261217 \
  --out results/lcc_expand/candidates_500 \
  --manifest-out manifests/lcc/LCC_Expand500_Manifest.json
```

## 2. 过滤并选出 270 条

```bash
python w5_lcc_expand.py \
  --candidates results/lcc_expand/candidates_500/sample.jsonl \
  --candidate-manifest manifests/lcc/LCC_Expand500_Manifest.json \
  --dev-manifest ../week4/manifests/lcc/LCC_Sample_Manifest.json \
  --dev-sample ../week4/results/lcc_sample_30/sample.jsonl \
  --out results/lcc_expand/selected_270 \
  --manifest-dir manifests/lcc \
  --n-annotate 70 --n-test 200 \
  --selection-seed 20261217 \
  --dedup-shingle-lines 20
```

默认筛选条件（均可在脚本中调整）：

- 排除原 30 条 dev（按 index、context sha256 和规范化 context hash）；
- 排除重复 index / 重复 context / 20 行 shingle 近似重复；
- 无效样本：空白 context/target、多行 target（除非显式允许）；
- 长度检查：context ≥ 20 行、≥ 256 Qwen tokens，context+target ≤ 12,288 tokens，target ≤ 500 chars 且 ≤ 256 tokens。
- 评估器兼容性前置检查：`encode(ctx+gt) == encode(ctx)+encode(gt)`，且 `remote_map` 行数与 context 行数一致（与 `w5_lcc_eval_v2.py` 的准入条件一致）。

本次 500 候选的实际过滤结果：

```text
input                 500
rejected dev_overlap    1
rejected too_long       9
rejected near_dup       5
qualified             485
selected              270  (70 annotate + 200 test)
```

## 3. 产物

候选 500 和 dev30 的原始样本上下文不提交；为让实验室直接 pull 运行，
`selected_270/{annotate_70,test_200,selected_270}/sample.jsonl` 三份文件（约 6.7 MB）
已强制加入 `week5`。其余 manifest / 报告 / 标注表：

- `manifests/lcc/LCC_Expand500_Manifest.json`：500 候选 manifest（新文件，未覆盖原 30）。
- `manifests/lcc/LCC_Expand_Annotate70_Manifest.json`
- `manifests/lcc/LCC_Expand_Test200_Manifest.json`
- `manifests/lcc/LCC_Expand_Selected270_Manifest.json`
- `manifests/lcc/LCC_Expand300_Manifest.json`（dev 30 + annotate 70 + test 200）
- `manifests/lcc/LCC_Expand_FilterReport.json`：过滤原因、长度统计、未选中的合格样本索引。
- `annotations/lcc/LCC_Expand_Annotate70_Worksheet.csv`：人工标注表
- `annotations/lcc/LCC_Oracle70_Annotations_EN.csv`：70 条最终人工标注（英文说明，正式版本）
- `annotations/lcc/LCC_Oracle70_Annotations_ZH.csv`：同一批标注的中文说明版本
- `manifests/lcc/LCC_Expand_Audit.json`：去重与标注完整性审计报告

本地样本文件：

```text
results/lcc_expand/candidates_500/sample.jsonl
results/lcc_expand/selected_270/annotate_70/sample.jsonl
results/lcc_expand/selected_270/annotate_70/worksheet.csv
results/lcc_expand/selected_270/test_200/sample.jsonl
results/lcc_expand/selected_270/selected_270/sample.jsonl
```

三个最终子集（dev 30、annotate 70、test 200）两两不重叠，合计 300 条。
人工标注时沿用 Week 4 的字段：
`verdict_target_ok`（yes/no）、`verdict_target_type`（code/docstring）、
`verdict_copyable`（yes/no）、`evidence_lines`（一基行号，多行用 `;`，区间用 `a-b`）、
`evidence_note`、`reviewer`、`date`。

## 4. 70 条标注完成与去重审计

人工标注表已填写完成后，最终标注复制到 `annotations/lcc/`，并运行：

```bash
python w5_lcc_audit.py --out manifests/lcc/LCC_Expand_Audit.json
```

审计结果（2026-12-18）：`status=ok`，无错误、无警告。

- dev 30 / annotate 70 / test 200 两两不重叠；`selected_270 = annotate_70 + test_200`；
- 各子集内部及跨子集没有重复 index、重复 context、重复 target 或 20 行 shingle 重叠；
- 70 条标注全部 `verdict_target_ok=yes`（code 68、docstring 2）；
- copyable yes 16 / no 54；evidence_strength：strong 16、partial 36、copy 16、docstring 2；
- 68 条非 docstring 行都有非空证据，2 条 docstring 行为空证据；
- 所有 evidence line 均在 context 行号范围内；copyable=yes 的证据均包含目标行；
- EN 与 ZH 的标签、证据行、reviewer、date 等字段完全一致。
- 审计同时检查 dev30 / annotate70 / test200 的 tokenization boundary、`remote_map` 行数与 12,288 token 上限，全部通过；CSV 文件哈希对 CRLF/LF 做归一化。

下一步的 Oracle70 与 3B/7B 基线实验配置见
[LCC_ORACLE70_BASELINE_ZH.md](LCC_ORACLE70_BASELINE_ZH.md)。
