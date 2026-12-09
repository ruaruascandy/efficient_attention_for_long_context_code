# Week 4 实验工作总结

## 1. 实验设置

- 模型：Qwen2.5-Coder-3B-Instruct，冻结，bf16，sdpa，36 层，RTX 4000 Ada 19.5 GB。
- tokenizer：`week3/_ref/tokenizer/`。
- 读出：completion prompt，末位 10 路数字读出；不训练 tokenizer。
- 有效感受野：`1 + 36 × 63 = 2,269` tokens。
- 实验共三条线：O2 配对反事实、LCC 真实代码证据选择、四位置等长冻结测试。
- 数据、脚本和小结果进 git；`results/` 大文件和 adapter 权重按仓库规则处理。

## 2. O2：配对反事实实验

### 2.1 研究问题与数据

研究问题：

1. 冻结 3B 在远端定义已经可见时，能否稳定读出定义中的数字？
2. LoRA 能否学会使用已经可见的定义，而不是依赖位置或答案先验？
3. `window=64`、`local_global=64:first:4`、`block=4` 与 `gold_union=64` 在近端、远端上的差异是什么？

数据：

- 180 个基础程序 / 720 条：训练 90 base、测试 90 base。
- 测试 360 题 / 180 对 twin，每个距离 120 题；三个距离为 450、1646、4051 tokens。
- 每个基础程序有 2 个 query 变体 × 2 个数字 twin；twin 只差远端定义中的一个数字。
- 主数据 `data/` 使用统一 n 命名；平行对照 `data_fillers_d/` 只把填充行的首字符改成 d，程序、编号和答案不变。
- 可见性：`full`、`window=64`、`local_global=64:first:4`、`block=4`、`gold_union=64`、`analyzer_union=64`。

### 2.2 命名对照实验

发现：初始统一 n 命名下，冻结 full 只有 76/360（21.1%），twin 26/180（14.4%），flip 86.1%。模型看见了远端数字，但无法在大量同款名字里稳定定位。

处理：分别做两个单变量对照。

| 对照 | 改什么 | 结果 |
|---|---|---|
| x/y 候选改名 | 只改最后两个候选变量的首字母，一半程序 x/y，一半 y/x | 450 twin 4/32→10/32；1646 2/32→13/32；4051 6/32→9/32 |
| n/d 填充对照 | 只把填充行首字符改成 d，证据行仍是 n，编号共享 | 冻结 full 从 76/360 到 333/360（92.5%）；twin 从 26/180 到 161/180（89.4%）；gold_union 从 6.9% 到 31.4% |
| 1.5B 诊断 | 同一批程序，只改填充前缀 | 450 62.5%→100%；4051 31%→94% |

结论：命名可定位性是主因，不是距离本身。最终以统一 n 为主基线，d 作为平行对照；两套使用同一批程序，共享 idx，把 d 换回 n 后每个 code 必须逐字相同。x/y 只作为独立的候选名字诊断。

### 2.3 冻结与 LoRA 结果

| 设置 | 单题正确 / 题数 | twin 两题全对 / 对数 |
|---|---:|---:|
| 初始统一命名 full（all attention） | 76/360 (21.1%) | 26/180 (14.4%) |
| 冻结 gold_union=64 | 25/360 | 7/180 |
| 冻结 window=64（全距离） | 32/360 | 0/180 |
| 冻结 analyzer_union=64 | 25/360 | 7/180 |
| LoRA gold_union=64 | **360/360** | **180/180** |
| LoRA window=64（全距离训练+评估） | 89/360 | 2/180 |
| LoRA window，仅 450+1646 训练（同域） | 53/240 | 1/120 |
| LoRA window，450+1646 训练 → 4051 未见 | 28/120 | 0/60 |
| gold adapter under window 4051 | 5/120 | 0/60 |
| label-shuffle 450 | 19/120 | 1/60 |

配对检验：

| 比较 | base-only : contrast-only | p | 程序级 improved / unchanged / worse |
|---|---:|---:|---:|
| gold adapter vs 冻结 gold_union | 0:335 | 2.857e-101 | 90 / 0 / 0 |
| 冻结 window vs LoRA window（全距离） | 27:84 | 5.462e-08 | 47 / 26 / 17 |
| 冻结 window 4051 vs gold adapter 换成 window 4051 | 6:5 | 1.000 | 4 / 21 / 5 |
| 冻结 gold_union 450 vs 打乱标签训练 450 | 6:16 | 5.248e-02 | 13 / 13 / 4 |

LoRA：r=8，只挂 `q_proj`/`v_proj`，alpha=16，lr=1e-4，batch=1，grad accumulation=4，5 epochs；验证集 epoch 1 即 72/72，选 epoch 1。主 adapter 7,391,728 bytes，SHA-256 `7cb27194db9d9816897afdf4e2e486fde8280f44e7646c67dbbb3a6c89efc15e`。

### 2.4 分析结论

- 冻结 gold_union 只有 25/360，说明冻结模型几乎不能稳定使用远端定义；初始 full 的 21.1% 进一步说明命名定位是重要瓶颈。
- LoRA 在 gold 可见性下 360/360、180/180，说明训练能教会模型使用已经可见的定义；这是上限实验，不是部署结果。
- window 全距离 89/360，但 4051 只有 33/120；只训练 450+1646 的 adapter 到未见 4051 掉到 28/120。窗口收益不能外推到感受野之外。
- gold adapter 在 window+4051 只有 5/120；4051 的 6:5 配对不显著，说明 cutoff 本身能解释大部分失败。
- analyzer_union 的 720/720 审计通过（span/token 全等，in_cone/deepest/unique/block_subset 也全过）；冻结仍是 25/360，gold adapter 在 analyzer 可见性下与 gold_union 预测完全一致。该结果只说明受限合成模板上的分析器选到了同一证据，不能直接推广到真实 Python。

## 3. LCC 真实代码上的证据选择

### 3.1 研究问题与样本

研究问题：

1. 严格 Week-2 analyzer 在真实 Python 上能产生多少候选？
2. lexical 与 structural 代理在 64/128/256 token 预算下能覆盖多少证据？
3. 用真实代码特征训练的 reranker 能否超过 lexical 和最近优先 distance？

样本：

- 从 `microsoft/LCC_python` validation 固定 seed 20261207 抽 30 条；完整 context 不提交，提交 manifest（indices + SHA-256）。
- 30/30 抓取成功；0 空 target、0 多行 target、0 缺尾换行。
- 人工核验结果：3 条 docstring（3713、5088、9707；9707 是 IOStream 类 docstring 里的 testcode 示例），其余 27 条为 code；3 条整行可复制（2340、3277、5224）。
- 1373 的整行不一致（等号前空格不同），`copyable=no`；2066 备注区分 357 行赋值与 373 行查询；2417 改为“部分支持，NINETH 阈值不可唯一确定”。

### 3.2 严格 analyzer 与覆盖率

- 严格 analyzer：0/30 能产生候选；9 个 SyntaxError、8 个 IndentationError、13 个 ValueError（import/重复绑定/不是最终 result 等受限子集问题）。
- 宽松 structural 代理：23/30 有候选，但不是完整静态分析；6 个 evidence 样本始终未进候选。
- lexical：30/30 有候选。
- 前缀模式：查询只取 context 最后 64 个 Qwen token，不读 gt；结构作用域也从前缀推断；同 context 配两个假 gt，候选与排序 30/30 完全一致。
- 免费局部窗口按整行扩展，实际 64–139 个逐行计费 token；32/64/128/256 只计额外远端 token。

| 方法 | 无预算证据 recall | 64 token 样本 hit | 64 token 行 recall | 256 token 行 recall |
|---|---:|---:|---:|---:|
| structural | 0.341 | 0.556 | 0.123 | 0.266 |
| lexical | 0.755 | 0.481 | 0.095 | 0.273 |

- structural 的 6/27 题始终未进候选集；lexical 0 个未进候选，但 ranking 失败从 17 降到 4。
- 3 条验收（lexical，64 token）：2340 候选 yes、选中 no；3277 候选 yes、选中 no；5224 候选 no；gt 模式下三条都能选中；5224 是候选生成缺失，排序器无法修复。

### 3.3 排序器

- 训练数据来自 LCC 官方 test 的内部划分；训练 873、val 201、内部留出 199；dev 30 只做回归，不参与训练。
- 按共享 normalized 20-line shingles 分组后划分，避免跨集近重复；旧 2,000 条扫描的 295 条排除数据有 manifest 和 restore 脚本。
- 三种方法（learned 用 4 个 CPU 特征：尾部标识符匹配、距离、是否定义匹配变量、行 token 成本）：lexical、最近优先 distance、learned。

内部留出 199 题：

| 方法 | hit rate | line recall |
|---|---:|---:|
| lexical | 0.116 | 0.081 |
| distance | **0.261** | **0.155** |
| learned | 0.161 | 0.135 |

配对：learned vs lexical 21:12，p = 0.1628；learned vs distance 18:38，p = 0.0105；distance vs lexical 41:12，p = 0.0001。

结论：learned reranker 未通过 held-out；最近优先 distance 是当前最强、最可靠的真实代码选择基线。5224 这类题仍是候选生成问题。

## 4. 四位置等长冻结测试

### 4.1 研究问题与设计

研究问题：冻结模型在定义距离变化时，full、window、local_global、analyzer_union 的表现如何？近端和远端的差异是否来自 mask，而不是 prompt 长度或内容？

设计：

- 90 个新基础程序，seed base 20261208；每个 2 查询 × 2 twin × 4 位置。
- 四个位置：window（实际 59）、约 450（449）、约 1646（1649）、约 4051（4049）tokens。
- 每个 base 的四个位置实际 prompt tokens 全部 4,300；定义行写入指定 filler 槽位，原槽位 filler 被省略，其他 filler、行数和 token 数不变；定义始终在首次使用前。
- n 和 n-d 两套命名；每套 1,440 行 × 4 modes = 5,760 次，两套共 11,520 次。
- 同一冻结 checkpoint；completion 读出；4 个 modes：full、window=64、local_global=64:first:4、analyzer_union=64。
- 为让 window 内整条定义直接可见，生成器使用紧凑赋值语法（`na=nd+1`）。

### 4.2 验收

- 360 个 base/query/twin 组：token 长度相等 360、语义一致 360、window 全部直接可见 360、远端全部不可直接见 1080、analyzer span/token 全等 1440。
- twin：单数字差异 720、答案不同 720；0 failures。
- n/d 两套 manifest 与 audit 均通过。

### 4.3 主表（正确 / 360）

n 命名：

| method | window (目标 32, 实测 59) | 450 (449) | 1646 (1649) | 4051 (4049) |
|---|---:|---:|---:|---:|
| full | 130 | 243 | 203 | 216 |
| window=64 | 174 | 39 | 39 | 39 |
| local_global=64:first:4 | 114 | 41 | 42 | 41 |
| analyzer_union=64 | 174 | 161 | 142 | 68 |

d 命名：

| method | window (目标 32, 实测 59) | 450 (449) | 1646 (1649) | 4051 (4049) |
|---|---:|---:|---:|---:|
| full | 332 | 236 | 235 | 291 |
| window=64 | 183 | 30 | 33 | 31 |
| local_global=64:first:4 | 299 | 41 | 41 | 41 |
| analyzer_union=64 | 149 | 44 | 61 | 51 |

### 4.4 twin 两题全对 / 180

n 命名：

| method | window (目标 32, 实测 59) | 450 (449) | 1646 (1649) | 4051 (4049) |
|---|---:|---:|---:|---:|
| full | 35 | 108 | 80 | 94 |
| window=64 | 63 | 0 | 0 | 0 |
| local_global | 36 | 0 | 0 | 1 |
| analyzer_union | 65 | 58 | 46 | 15 |

d 命名：

| method | window (目标 32, 实测 59) | 450 (449) | 1646 (1649) | 4051 (4049) |
|---|---:|---:|---:|---:|
| full | 155 | 101 | 98 | 134 |
| window=64 | 75 | 0 | 0 | 0 |
| local_global | 134 | 0 | 0 | 0 |
| analyzer_union | 49 | 7 | 9 | 5 |

### 4.5 关键 cluster bootstrap（按 90 个 base 重采样）

| 比较 | 估计 | 95% CI |
|---|---:|---:|
| n full near−far | −0.239 | [−0.322, −0.156] |
| n window near−far | +0.375 | [+0.297, +0.450] |
| n (window−full) near−far | +0.614 | [+0.494, +0.728] |
| d full near−far | +0.114 | [+0.069, +0.158] |
| d window near−far | +0.422 | [+0.344, +0.500] |
| d (window−full) near−far | +0.308 | [+0.217, +0.397] |
| n analyzer−window at 4051 | +0.081 | [+0.028, +0.133] |
| d analyzer−window at 4051 | +0.056 | [+0.017, +0.094] |
| n→d full at window | +0.561 | [+0.500, +0.619] |
| n→d full at 4051 | +0.208 | [+0.144, +0.281] |
| n→d analyzer at 450 | −0.325 | [−0.397, −0.253] |

### 4.6 结论

1. window 的近→远下降非常明确：n 48.3%→10.8%，d 50.8%→8.6%；远端 twin 全对为 0（analyzer 只有 n 15、d 5）。
2. n 的 full 不是“近端稳定”：36.1%→60.0%，near−far = −0.239，CI 不含 0。这是当前最需要解释的异常。
3. d 的 full 在近端 92.2%，远 80.8%，相对稳定；n/d 在 full 近端差 +0.561，在 window 近端只有 +0.025（不显著）。
4. analyzer_union 在 4051 只带来 +8.1pp（n）和 +5.6pp（d）的小幅提升，仍远低于 full。
5. twin 表更严格：远端 window 全对 0，说明“碰巧猜对一个数字”不足以通过 twin 对。

## 5. 已发现并解决的问题

- 4051 的 4-D mask 会物化注意力导致 OOM；用 `--grad-checkpoint` 解决。
- `n_code_tokens` 曾误把 prompt 长度算进去、多 8；已修正并回填 1,320 行。
- 三份 split adapter 曾被误跟踪（每份 7,391,728 bytes）；已在 4e4b60b 清理，只保留主 adapter。
- 4051 换遮罩的文档命令曾指向 `lora_gu_450`，实际应为三档联合 `lora_gu`；已修正。
- label-shuffle 的对照补齐正确标签训练 450 118/120、58/60 与打乱标签 19/120、1/60 的对比；训练 metrics 记录 `label_shuffle` 标志。
- p 值显示曾四舍五入到 0.0000；改为科学计数法，历史 `docs/paired/history/week4_step1_tables.txt` 标注为四舍五入快照。
- LCC CSV 曾保存为 GBK、日期写成 2026/12/8；改为 UTF-8 和 ISO 日期；9707/1373/2066/2417 的备注已修正。
- 数据与结果：O2 的配对数据、四位置 manifest/audit、LCC 30 条样本 manifest、旧 295 条排除 manifest/restore 均可复现；`results/` 大文件不提交。

## 6. 总结论与后续实验

- O2：冻结模型在远端定义上接近失败；LoRA 在 gold/analyzer 可见性下 360/360，但这是上限实验，不能当作部署结果；window 的远端失败主要是 cutoff。
- LCC：严格 analyzer 0/30，瓶颈是语法/子集支持；structural 只是代理；learned reranker 未通过，最近优先 distance 是更强基线。
- 四位置：window 远端崩溃；n 的 full 近端异常低；d 命名显著提高近端；analyzer_union 只有小幅远端收益。
- 后续实验：
  1. 解释 n/full 近端异常（位置、注意力 sink、填充密度）；
  2. 对非整行复制样本做人工依赖证据评估；
  3. 明确 copy-completion 证据与真实依赖证据的边界；
  4. 在真实代码上验证候选生成与排序器，而不是只依赖合成模板。

## 7. 文件索引

- O2：[O2_Results_ZH.md](../paired/O2_Results_ZH.md)、[O2_Results_EN.md](../paired/O2_Results_EN.md)、[RESULTS.md](../paired/RESULTS.md)、[LAB_SETUP_ZH.md](../runbooks/LAB_SETUP_ZH.md)
- LCC：[LCC_Sample_Manifest.json](../../manifests/lcc/LCC_Sample_Manifest.json)、[LCC_Sample_Review_ZH.md](../lcc/history/LCC_Sample_Review_ZH.md)、[LCC_Sample_Verification_ZH.csv](../../annotations/lcc/LCC_Sample_Verification_ZH.csv)、[LCC_Sample_Verification_EN.csv](../../annotations/lcc/LCC_Sample_Verification_EN.csv)、[LCC_Verification_Audit_ZH.md](../lcc/LCC_Verification_Audit_ZH.md)、[LCC_Verification_Audit_EN.md](../lcc/LCC_Verification_Audit_EN.md)、[LCC_Coverage_Report.md](../lcc/LCC_Coverage_Report.md)、[LCC_Ranker_Report.md](../lcc/LCC_Ranker_Report.md)、[LCC_Ranker_2000_Manifest.json](../../manifests/lcc/LCC_Ranker_2000_Manifest.json)
- 四位置：[LAYOUT_EXPERIMENT.md](../layout/LAYOUT_EXPERIMENT.md)、[Layout_Test_Results.md](../layout/Layout_Test_Results.md)、[Layout_Test_Results.json](../layout/Layout_Test_Results.json)、[Layout_Test_Manifest_n.json](../../manifests/layout/Layout_Test_Manifest_n.json)、[Layout_Test_Manifest_d.json](../../manifests/layout/Layout_Test_Manifest_d.json)、[Layout_Test_Audit_n.json](../../manifests/layout/Layout_Test_Audit_n.json)、[Layout_Test_Audit_d.json](../../manifests/layout/Layout_Test_Audit_d.json)、[w4_layout.py](../../w4_layout.py)、[w4_layout_audit.py](../../w4_layout_audit.py)、[w4_layout_tables.py](../../w4_layout_tables.py)
- adapter：仓库跟踪全距离 gold 主 adapter（`results/lora_gu/adapter`：权重、配置和卡片）；其他运行只保留已提交的指标和逐题记录，复评其 adapter 需实验室权重或重训。
