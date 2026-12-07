# LCC 人工核验结果填写说明

## 先看可读版（不要直接读 sample.jsonl）

`sample.jsonl` 是机器格式（一行一个 JSON，换行都是转义的），不适合人读。先生成每条一文件夹的可读版：

```bash
cd ~/proj/efficient_attention_for_long_context_code/week4
python lcc_export_readable.py
```

然后打开 `results/lcc_readable/README.md`，点进 `item_XX_index_NNNN/`：

- `context.py`：完整 context，真实换行，可直接用编辑器看行号；
- `context_numbered.txt`：同样的内容，每行前带 1-based 行号；
- `target.txt`：下一行 target；
- `review.md`：本条的填写模板。

证据行号用 `context.py` / `context_numbered.txt` 的 1-based 行号。

核验对象：`LCC_Sample_Review_ZH.md` 中的 30 条 LCC-Python 验证集样本
（seed `20261207`，indices 见 `LCC_Sample_Manifest.json`）。

## 写在哪里

- **结构化结果**：`LCC_Sample_Verification_ZH.csv`，一行一条，直接在空列里填；
- **自由备注**（可选）：`LCC_Sample_Verification_Notes_ZH.md`，按 index 分节写长备注。

CSV 中 `precheck_*` 是脚本预检，不是你的结论；`verdict_*` 才是人工核验。

## 列说明

| 列 | 怎么填 |
|---|---|
| `index` | 不要改，对应 LCC validation 的行号 |
| `target` | 不要改，下一行 target |
| `context_lines` / `target_chars` | 不要改 |
| `precheck_copyable` | 脚本预检：target 是否在 context 中出现过 |
| `precheck_docstring` | 脚本/摘录预检：是否为 docstring 续行（仅 3713、5088） |
| `precheck_analyzer` | week2 analyzer 的失败原因 |
| `verdict_target_ok` | `yes` / `no` / `unsure`：target 是否确实是原始代码的下一行、且是有效样本 |
| `verdict_target_type` | `code` / `docstring` / `comment` / `other` |
| `verdict_copyable` | `yes` / `no` / `unsure`：是否构成复制捷径 |
| `evidence_lines` | 预测 target 需要的 context 行号（1-based）；多段用 `;`，例如 `12-18;44`；不确定写 `?` |
| `evidence_note` | 一句话说明（为什么需要这些行、target 有什么歧义） |
| `reviewer` | 你的名字/缩写 |
| `date` | `YYYY-MM-DD` |

## 填写建议

- 先填 `verdict_target_ok` 和 `verdict_target_type`；这两列决定样本去留；
- `evidence_lines` 只在 target 是 `code` 时填；docstring/说明续行可留空并注明；
- 不确定就写 `unsure` 或 `?`，不要猜；
- 全部填完后：

```bash
cd ~/proj/efficient_attention_for_long_context_code
git add week4/LCC_Sample_Verification_ZH.csv
git commit -m "lcc: manual verification of the 30-sample validation subset"
git push
```

## 填写示例（不要照抄）

| index | verdict_target_ok | verdict_target_type | verdict_copyable | evidence_lines | evidence_note |
|---|---|---|---|---|---|
| 186 | yes | code | no | 120-126;200 | target 依赖 self.old_path 与 os.environ |
| 3713 | yes | docstring | no | ? | target 是 docstring 续行，不做证据标注 |

## 和现有表的关系

- `LCC_Sample_Review_ZH.md` 是**自动预检 + 摘录**，不用改；
- `LCC_Sample_Verification_ZH.csv` 是你的**人工核验结果**；
- 两者都提交后，下一步才能根据 `verdict_target_ok` / `verdict_target_type` / `verdict_copyable`
  过滤样本，并用 `evidence_lines` 评估 analyzer 的 recall。
