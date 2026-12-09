# Week 4 工作汇总（2026-12-05 至 2026-12-09）

## 0. 一句话

Week 4 做了三组工作：O2 的配对反事实 LoRA 实验、LCC 真实代码上的证据选择分析、以及四位置等长冻结测试集（11,520 次前向）。主结论是：**冻结 3B 模型在远端定义上几乎失败；LoRA 在能看见定义时可以把 360/360、180/180 做对；本地窗口在远端会失去定义；在真实代码上，最近优先距离是一个比学习型重排更可靠的强基线。**

## 1. 统一设置

- 模型：Qwen2.5-Coder-3B-Instruct，冻结，bf16，sdpa，36 层，RTX 4000 Ada 19.5 GB。
- tokenizer：`week3/_ref/tokenizer/`。
- 读出：completion prompt，末位 10 路数字读出；不训练 tokenizer。
- 有效感受野：`1 + 36 × 63 = 2,269` tokens。
- 代码版本：当前 Week-4 分支；O2、LCC、四位置实验分别有独立脚本和结果。
- 数据、adapter 的提交策略：小文件/脚本/汇总进 git；`results/` 和 adapter 权重按既有规则处理。

## 2. O2：配对反事实 + LoRA

### 2.1 数据

- 90 个基础程序，每个 2 个查询版本 × 2 个数字 twin；测试 360 题 / 180 对 twin。
- 三个距离：450、1646、4051 tokens；数字 twin 只差远端定义中的一个数字。
- 可见性：`full`、`window=64`、`local_global=64:first:4`、`block=4`、`gold_union=64`、`analyzer_union=64`。
- 命名：统一 `n` 为主基线；填充行首字符改为 `d` 作为平行对照，编号不变。

### 2.2 结果

| 设置 | 单题正确 / 360 | twin 对两题全对 / 180 |
|---|---:|---:|
| 冻结 full | 25 | 7 |
| 冻结 window=64（全距离） | 89 | 2 |
| 冻结 window 450+1646 | 53/240 | 1/120 |
| 冻结 window 4051 | 5/120 | 0/60 |
| LoRA gold_union=64 | 360 | 180 |
| 冻结 analyzer_union=64 | 25 | 7 |
| gold adapter + analyzer_union | 360 | 180 |

配对检验（McNemar / 逐题）：

- gold adapter vs 冻结：0:335，p = 2.857e-101；程序级 90/0/0。
- window vs full：27:84，p = 5.462e-08；程序级 47/26/17。
- 4051 的 window vs full：6:5，p = 1.000；程序级 4/21/5。
- shuffle vs full：6:16，p = 5.248e-02；程序级 13/13/4。

LoRA：r=8，只挂 q_proj/v_proj，alpha=16，lr=1e-4，batch=1，grad accumulation=4，5 epochs；验证集 epoch 1 即 72/72，选 epoch 1。主 adapter 7,391,728 bytes，SHA-256 `7cb27194db9d9816897afdf4e2e486fde8280f44e7646c67dbbb3a6c89efc15e`。

### 2.3 解释

- 冻结 full 只有 25/360，说明远端数字读出本身是瓶颈，不是格式问题。
- LoRA 在 gold 可见性下 360/360、180/180：训练能教会模型使用可见定义。
- window 在所有距离 89/360，但 4051 只有 5/120：窗口的近端收益不能外推到超出感受野的远端。
- 4051 的 window vs full 不显著，说明旧距离上的“窗口失败”主要是 cutoff，不是全局能力。
- analyzer_union 的 720/720 审计通过，冻结仍是 25/360；gold adapter 在 analyzer 可见性下预测与 gold_union 完全一致，说明训练后的读出策略可以接到 analyzer 选出的证据上；但 analyzer 只覆盖受限合成程序，不能直接推广到真实 Python。

## 3. LCC：真实代码上的证据选择

### 3.1 样本与人工核验

- 从 `microsoft/LCC_python` validation 划分固定 seed 20261207 抽 30 条；完整 context 不提交，提交 manifest（indices + SHA-256）。
- 30/30 抓取成功；0 空 target、0 多行 target、0 缺尾换行。
- 人工核验：3 条 docstring（3713、5088、9707；9707 是 IOStream 类 docstring 里的 testcode 示例）；3 条整行可复制（2340、3277、5224）。
- 自动预检只标 2 条 docstring；人工确认 9707 后为 3 条；报告已同步。
- 1373 的整行不一致（等号前空格不同），`copyable=no`；2066 备注区分 357 行赋值与 373 行查询；2417 改为“部分支持，NINETH 阈值不可唯一确定”。

### 3.2 严格 analyzer 与覆盖率

- 严格 Week-2 analyzer：**0/30** 能产生候选；9 个 SyntaxError、8 个 IndentationError、13 个 ValueError（import/重复绑定/不是最终 result 等受限子集问题）。
- 宽松 structural 代理：30/30 有候选，但不是完整静态分析。
- lexical：30/30 有候选。
- 前缀模式：查询只取 context 最后 64 个 Qwen token，不读 gt；结构作用域也从前缀推断。同 context 配两个假 gt，候选与排序 30/30 完全一致。
- 免费局部窗口按整行扩展，实际 64–139 个逐行计费 token；32/64/128/256 只计额外远端 token。

| 方法 | 无预算证据 recall | 64 token 样本 hit | 64 token 行 recall | 256 token 行 recall |
|---|---:|---:|---:|---:|
| structural | 0.341 | 0.556 | 0.123 | 0.266 |
| lexical | 0.755 | 0.481 | 0.095 | 0.273 |

- structural 的 6/27 题始终未进候选集；lexical 0 个未进候选，但 ranking 失败从 17 降到 4。
- 结论：strict analyzer 的瓶颈首先是语法/子集支持；lexical 的瓶颈是排序/预算，而不是候选生成。
- 3 条验收（lexical，64 token）：2340 候选 yes、选中 no；3277 候选 yes、选中 no；5224 候选 no；gt 模式下三条都能选中；5224 是候选生成缺失，排序器无法修复。

### 3.3 排序器

- 训练数据来自 LCC 官方 test 的内部划分；训练 873、val 201、内部留出 199；dev 30 只做回归，不参与训练。
- 按共享 normalized 20-line shingles 分组后划分，避免跨集近重复；旧 2,000 条扫描的 295 条排除数据有 manifest 和 restore 脚本。
- 四种方法：lexical、最近优先 distance、learned（4 个 CPU 特征：尾部标识符匹配、距离、是否定义匹配变量、行 token 成本）。

内部留出 199 题：

| 方法 | hit rate | line recall |
|---|---:|---:|
| lexical | 0.116 | 0.081 |
| distance | **0.261** | **0.155** |
| learned | 0.161 | 0.135 |

配对：learned vs lexical 21:12，p = 0.1628；learned vs distance 18:38，p = 0.0105；distance vs lexical 41:12，p = 0.0001。

结论：**learned ranker 不成立；最近优先 distance 是当前最强、最可靠的真实代码选择基线。** 5224 这类题仍是候选生成问题。

## 4. 四位置等长冻结测试（11,520 次前向）

### 4.1 设计

- 90 个新基础程序，seed base 20261208；每个 2 查询 × 2 twin × 4 位置。
- 四个位置：window（实际 59）、约 450（449）、约 1646（1649）、约 4051（4049）tokens。
- 每个 base 的四个位置实际 prompt tokens 全部 **4,300**；定义行通过与不同填充行交换来移动，定义始终在首次使用前。
- n 和 n-d 两套命名；每套 1,440 行 × 4 modes = 5,760 次，两套共 **11,520** 次。
- 模型仍是同一个冻结 checkpoint；completion 读出，4 个 modes：full、window=64、local_global=64:first:4、analyzer_union=64。

### 4.2 验收

- 360 个 base/query/twin 组：token 长度相等 360、语义一致 360、window 全部直接可见 360、远端全部不可直接见 1080、analyzer span/token 全等 1440。
- twin：单数字差异 720、答案不同 720；0 failures。
- 数据 manifest 与 audit 已提交；n/d 两套均通过。
- 为了 window 内整条定义直接可见，生成器使用紧凑赋值语法（`na=nd+1`）；这是设计决定，已写进文档。

### 4.3 主表（正确 / 360）

n 命名：

| method | window 59 | 450 | 1646 | 4051 |
|---|---:|---:|---:|---:|
| full | 130 | 243 | 203 | 216 |
| window=64 | 174 | 39 | 39 | 39 |
| local_global=64:first:4 | 114 | 41 | 42 | 41 |
| analyzer_union=64 | 174 | 161 | 142 | 68 |

d 命名：

| method | window 59 | 450 | 1646 | 4051 |
|---|---:|---:|---:|---:|
| full | 332 | 236 | 235 | 291 |
| window=64 | 183 | 30 | 33 | 31 |
| local_global=64:first:4 | 299 | 41 | 41 | 41 |
| analyzer_union=64 | 149 | 44 | 61 | 51 |

### 4.4 twin 两题全对 / 180

n 命名：

| method | window | 450 | 1646 | 4051 |
|---|---:|---:|---:|---:|
| full | 35 | 108 | 80 | 94 |
| window=64 | 63 | 0 | 0 | 0 |
| local_global | 36 | 0 | 0 | 1 |
| analyzer_union | 65 | 58 | 46 | 15 |

d 命名：

| method | window | 450 | 1646 | 4051 |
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

### 4.6 发现

1. window 的近→远下降非常明确：n 48.3%→10.8%，d 50.8%→8.6%；远端 twin 全对为 0（analyzer 只有 n 15、d 5）。
2. n 的 full 不是“近端稳定”：36.1%→60.0%，near−far = −0.239，CI 不含 0。这与预期相反，是当前最需要解释的异常。
3. d 的 full 在近端 92.2%，远 80.8%，相对稳定；n/d 在 full 近端差 +0.561，在 window 近端只有 +0.025（不显著）。
4. analyzer_union 在 4051 只带来 +8.1pp（n）和 +5.6pp（d）的小幅提升，仍远低于 full。
5. twin 表更严格：远端的 window 全对 0，说明“碰巧猜对一个数字”不足以通过 twin 对。

## 5. 工程与复现

- 4051 的 4-D mask 会物化注意力导致 OOM；用 `--grad-checkpoint` 解决。
- `n_code_tokens` 曾误把 prompt 长度算进去、多 8；已修正并回填 1,320 行。
- 三个 split adapter 曾被误跟踪；已移除，只保留主 adapter。
- O2 seed 1/2 结果一致；LoRA 选择 epoch 1。
- LCC：30 条完整 sample 本地不提交；manifest + readable 脚本 + 人工核验 + 审计已提交；旧 295 条排除数据有 manifest/restore，干净检出可恢复。
- 四位置：生成器、审计、冻结 manifest、11,520 前向和主表脚本均已提交。

## 6. 局限与下一步

- O2 的 25/360 是测试集事实，说明冻结模型几乎不能读远端数字；LoRA 的 360/360 是在 gold/analyzer 可见性下，不能直接当作部署结果。
- LCC 的 strict analyzer 0/30；structural 只是代理；learned ranker 未通过 held-out，distance 是更强基线。
- 四位置实验只有 90 个 base、一个 checkpoint；n full 近端异常需要位置/注意力层面的解释，不能先写成结论。
- 下一步优先级：
  1. 解释 n full 近端异常（位置、注意力 sink、填充密度）；
  2. 对非整行复制样本做人工依赖证据评估；
  3. 明确论文主张：copy-completion 证据 vs 真实依赖证据分开。

## 7. 文件索引

- O2：[O2_Results_ZH.md](O2_Results_ZH.md)、[O2_Results_EN.md](O2_Results_EN.md)、[RESULTS.md](RESULTS.md)、[LAB_SETUP_ZH.md](LAB_SETUP_ZH.md)
- LCC：[LCC_Sample_Review_ZH.md](LCC_Sample_Review_ZH.md)、[LCC_Sample_Verification_ZH.csv](LCC_Sample_Verification_ZH.csv)、[LCC_Coverage_Report.md](LCC_Coverage_Report.md)、[LCC_Ranker_Report.md](LCC_Ranker_Report.md)、[LCC_Ranker_2000_Manifest.json](LCC_Ranker_2000_Manifest.json)
- 四位置：[LAYOUT_EXPERIMENT.md](LAYOUT_EXPERIMENT.md)、[Layout_Test_Results.md](Layout_Test_Results.md)、[Layout_Test_Manifest_n.json](Layout_Test_Manifest_n.json)、[Layout_Test_Manifest_d.json](Layout_Test_Manifest_d.json)、[w4_layout.py](w4_layout.py)、[w4_layout_audit.py](w4_layout_audit.py)
- adapter：`results/lora_gu/adapter`（本地，不提交权重）
