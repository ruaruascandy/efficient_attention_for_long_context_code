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

核验对象：`history/LCC_Sample_Review_ZH.md` 中的 30 条 LCC-Python 验证集样本
（seed `20261207`，indices 见 `manifests/lcc/LCC_Sample_Manifest.json`）。

## 写在哪里

- **结构化结果**：`annotations/lcc/LCC_Sample_Verification_ZH.csv`，一行一条，直接在空列里填；
- **自由备注**（可选）：`LCC_Sample_Verification_Notes_ZH.md`，按 index 分节写长备注。

CSV 中 `precheck_*` 是脚本预检，不是你的结论；`verdict_*` 才是人工核验。

## 列说明

| 列 | 怎么填 |
|---|---|
| `index` | 不要改，对应 LCC validation 的行号 |
| `target` | 不要改，下一行 target |
| `context_lines` / `target_chars` | 不要改 |
| `precheck_copyable` | 脚本预检：target 整行（去首尾空白）是否等于 context 中某一整行 |
| `precheck_docstring` | 自动预检：是否疑似 docstring 续行（仅 3713、5088；人工核验另确认 9707 也是 docstring 内 testcode 示例） |
| `precheck_analyzer` | week2 analyzer 的失败原因 |
| `verdict_target_ok` | `yes` / `no` / `unsure`：target 是否确实是原始代码的下一行、且是有效样本 |
| `verdict_target_type` | `code` / `docstring` / `comment` / `other` |
| `verdict_copyable` | `yes` / `no` / `unsure`：target 整行是否已在 context 中作为整行出现过（见下节） |
| `evidence_lines` | 预测 target 需要的 context 行号（1-based）；多段用 `;`，例如 `12-18;44`；不确定写 `?` |
| `evidence_note` | 一句话说明（为什么需要这些行、target 有什么歧义） |
| `reviewer` | 你的名字/缩写 |
| `date` | `YYYY-MM-DD` |

## `verdict_copyable` 的判定

- **yes**：`target.strip()` 与 context 中某一整行的 `.strip()` 完全相等；
- **no**：只有变量名/子表达式出现，或 target 只出现在更长行的内部；
- **unsure**：空白/注释差异导致无法确定。

变量名出现**不算**复制。例：第 1 条（index 186）的 `os.environ` 在 context 中出现很多次，
但整行 `self.old_path = os.environ['PATH']` 没有出现，所以是 `no`。

## 填写建议

- 先填 `verdict_target_ok` 和 `verdict_target_type`；这两列决定样本去留；
- `evidence_lines` 只在 target 是 `code` 时填；docstring/说明续行可留空并注明；
- `evidence_lines` 只写 context 行（1..`context_lines`）；target 是 context 之后的一行，不算证据行；
- `date` 用 `YYYY-MM-DD`（如 `2026-12-08`）；Excel 可能自动改成 `2026/12/8`，保存前检查；
- 不确定就写 `unsure` 或 `?`，不要猜；
- 全部填完后：

```bash
cd ~/proj/efficient_attention_for_long_context_code
git add week4/annotations/lcc/LCC_Sample_Verification_ZH.csv
git commit -m "lcc: manual verification of the 30-sample validation subset"
git push
```

## 保存格式（重要）

Excel 默认的 "CSV (逗号分隔)" 在中文 Windows 上会存成 GBK，仓库和 `read` 工具会读不了。
保存时选 **"CSV UTF-8 (逗号分隔) (*.csv)"**（"另存为" 对话框里往下找）。

## 示例：第 1 条（index 186）

打开 `results/lcc_readable/item_01_index_186/`：

- `context.py` 共 219 行；`context_numbered.txt` 中第 218 行是 `download._downloads = {}`，第 219 行是空行；
- `target.txt` 是 `\t\tself.old_path = os.environ['PATH']`（两个 tab 缩进）。

判断过程：

1. 第 182–183 行是 `class BaseTest` / `def setUp`，target 的两个 tab 与 `setUp` 内其它行一致，是合法的下一条赋值语句 → `verdict_target_ok = yes`；
2. target 是赋值代码，不是 docstring/注释 → `verdict_target_type = code`；
3. 整行 `self.old_path = os.environ['PATH']` 没有作为整行出现在 context 中（`os.environ` 出现多次，但变量名出现不算复制）→ `verdict_copyable = no`；
4. 预测 target 需要看 `setUp` 的结构和 `os.environ` 的写法：第 182–183 行（类/方法）、188–199 行（`self.*` 属性与 `os.environ` 赋值）、218 行（紧邻的上一行）→ `evidence_lines = 182-183;188-199;218`；
5. `evidence_note`：target 是 `setUp` 中新增的 `self.old_path` 赋值；context 提供 `setUp` 和 `os.environ` 用法，但 `old_path` 之前未出现，名字本身不能从 context 推出（弱证据）。

在 CSV 的 index=186 那一行，后七列这样填：

| 列 | 值 |
|---|---|
| `verdict_target_ok` | `yes` |
| `verdict_target_type` | `code` |
| `verdict_copyable` | `no` |
| `evidence_lines` | `182-183;188-199;218` |
| `evidence_note` | `setUp 中新增 self.old_path；context 有 setUp 和 os.environ 用法，但 old_path 未出现，名字不可推出` |
| `reviewer` | 你的名字/缩写 |
| `date` | `2026-12-08` |

> 这是示例判断，不是标准答案；如果你认为 target 不是有效的下一行，就把
> `verdict_target_ok` 改成 `no`，并在 `evidence_note` 说明原因。
> CSV 用 Excel 填时，保存为 UTF-8 CSV；英文逗号会被自动加引号。

## 英文版

英文表格：[LCC_Sample_Verification_EN.csv](../../annotations/lcc/LCC_Sample_Verification_EN.csv)；英文审计：
[LCC_Verification_Audit_EN.md](LCC_Verification_Audit_EN.md)。中文表是工作源，英文版是其翻译；
两边如有改动请同步。

## 覆盖率分析

实验室运行 `lcc_coverage.py` 得到的覆盖报告和逐样本结果已提交：
[LCC_Coverage_Report.md](LCC_Coverage_Report.md)；逐样本候选行、选中行和
实际花费见 `results/lcc_coverage.json`。

## 核验审计

30 条的逐行审计（范围有效性、target 名重叠、broad 标记）见
[LCC_Verification_Audit_ZH.md](LCC_Verification_Audit_ZH.md)。

## 和现有表的关系

- `history/LCC_Sample_Review_ZH.md` 是**自动预检 + 摘录**，不用改；
- `LCC_Sample_Verification_ZH.csv` 是你的**人工核验结果**；
- 两者都提交后，下一步才能根据 `verdict_target_ok` / `verdict_target_type` / `verdict_copyable`
  过滤样本，并用 `evidence_lines` 评估 analyzer 的 recall。
