# Week 5 实验计划

**状态（2026-12-16）：原始协议结果已提交；修正版 v2 程序已写好并通过 CPU 级检查，但尚未运行新的 v2 LLM 推理或训练。** 下一步按运行手册在实验室执行。

**修正说明（2026-12-16）：** 提交 `088a986` 的结果保留为修正前诊断。外部审查指出的测量错误（PPL 平均、两跳答案抵消、按行与按位置的可见性/预算不一致、缺少对照）已由 `w5_hard_v2.py`、`w5_lcc_eval_v2.py`、`w5_reaggregate.py` 以及更新后的共享模块修正。新实验必须使用 v2 入口并遵循[修正指南](WEEK5_EXPERIMENT_CORRECTION_GUIDE_ZH.md)；本文件其余部分记录原始计划/历史。

本计划对应 [Week 4 总结](../../week4/docs/summary/WEEK4_WORK_SUMMARY_ZH.md) 最后给出的三个后续方向：

1. 在 LCC 真实长代码上端到端评估 `analyzer_fwd_first4` 类掩码；
2. 收紧真实代码候选生成与排序，并补充非复制型依赖证据评测；
3. 在更复杂的非饱和任务与更多模型家族上验证“Attention Sink + 前向稀疏证据边”的结论。

**范围说明：** 当前实验保留为 Week 4 发现的深入研究。查询驱动的学习型联合/证据组选择器与共享证据成本去重尚未实现，仍是 Week 6 的核心工作。Week 5 的两跳任务中，查询 A/B 只切换本地分支，并且需要相同的两个远端定义；因此该任务不测试查询驱动的不同远端证据组选择。

## 共同约定

- **证据掩码**保持每行 64 个 key 的因果滑窗；可选把前 4 个 prompt token 设为双向 attention sink；可选把选中的证据 token 设为对所有后续位置可见（`fwd`）。也可把证据 token 设为双向（`back`），对应 Week 4 网格的构造。
- **选择只看前缀。** 选择器不读取 `gt`；人工标注只用于描述/评估证据和标记可复制样本。
- **预算口径：** 用于排除候选的免费局部窗口仍按 64 个 Qwen token 做行扩展（Week 4 约定）；远端 token 预算改为按完整上下文分词后所选 token 位置的并集计费。因此所选证据 token 永远不会超过声明预算；注意力掩码本身是 token 级 64 滑窗。
- **本分支尚无推理结果。** 结果目录只会在脚本运行时生成。

## A. LCC 端到端掩码评估

程序：`week5/w5_lcc_eval.py`（依赖 `w5_candidates.py`、`w5_masks.py`、`w5_model.py`）。

### 数据与提示
- 输入为人工核验的 LCC-Python validation 样本（`week4/results/lcc_sample_30/sample.jsonl`；30 条，其中 27 条有远端证据，3 条整行可复制 / 24 条依赖型）。样本上下文只保存在本地，不提交进仓库；运行手册给出重建命令。
- 模型看到原始代码补全前缀 `context`，目标是 `gt`。`context` 与 `gt` 分别 tokenize，并与一次性的 `context + gt` 编码核对；若边界不一致则跳过该行并记录。
- 超过 `--max-tokens`（默认 12,288）的行会被跳过并记录。

### 选择方法
| 名称 | 候选池 / 规则 |
|---|---|
| `lexical` | Week 4 子串匹配基线 |
| `lexical_v2` | 精确标识符集合匹配（新） |
| `distance` | 在 v2 候选池上最近优先 |
| `learned` | 由 `w5_ranker.py` 训练的 v2 线性排序器 |

### 评估条件
- 基线：`full`、`window=64`、`local_global=64:first:4`。
- 选择掩码：`selected_fwd_first4`（LCC 中对应 Week 4 `analyzer_fwd_first4`：滑窗 + first:4 sink + 前向选中的远端行 token）、`selected_fwd`（无 sink），以及可选的 `selected_back_first4` / `selected_back`。
- 每个选择条件记录方法、预算、变体、所选行号、所选 token 数与 token 成本。

### 指标
- 主指标：目标行的 teacher-forced NLL / perplexity、目标 token top-1 准确率、teacher-forced 整行 exact accuracy（一次前向中所有目标 token 都被预测正确）。
- 可选 `--score generate|both`：贪心生成下一行，报告 exact match 与 edit similarity。
- 输出：`per_item.csv`、`summary.csv`、`metrics.json`（含各条件汇总与相对 `full` 的逐样本 NLL 配对比较）。

### 控制与边界
- 基线使用相同提示与样本；配对比对按样本进行。
- 记录 `copyable` / dependency 标记以便分开报告，但总体评估不剔除可复制样本。
- 免费局部窗口按行扩展用于排除候选，而远端预算使用完整上下文 token 位置；写报告时需要明确说明这一约定。

## B. 真实代码选择器与非复制依赖 benchmark

程序：`week5/w5_candidates.py`、`w5_rank_data.py`、`w5_ranker.py`、`w5_dep_bench.py`。

### 候选生成（v2）
- 标识符匹配改为完整标识符集合（`[A-Za-z_]\w*`），不再做子串匹配；例如 `alpha` 不再匹配 `alphabet`。
- 词法 v2 基线按以下顺序排序：匹配到的不同标识符数、是否定义匹配名、出现次数、到补全点的距离。
- Week 4 的子串候选池保留为 `lexical`，用于直接对照。

### 线性排序器
- 特征：精确匹配数、该行是否定义匹配名、到补全点的归一化距离、行 token 成本。
- 截距作为独立标量 bias，不再作为标准化特征矩阵中的常数列，修复 Week 4 的常数列/截距问题。bias 不做 L2 惩罚并单独接收梯度。
- 训练数据：`w5_rank_data.py` **复用 Week 4 的划分**（train 873 / val 201 / test 199），在相同样本上重建精确标识符候选池。train/validation 只保留 Week 5 候选池同时含至少一个正例和一个负例的行；test 保留全部 199 条源 test 行，包括证据未进入候选池的样本，这些样本仍计入最终分母。不再重新扫描 LCC；由于该划分在 Week 4 已经观察过，Week 5 test 数字属于复测/诊断比较。
- 输出 JSON 含拟合模型（`features`、`mean`、`std`、`w`、`b`），供 `w5_lcc_eval.py --ranker` 加载。

### 非复制依赖 benchmark
- `w5_dep_bench.py build` 将人工核验行转换成 manifest（`context_sha256`、`gt_sha256`、行级证据、local/remote 行、reviewer/date、候选池统计）。上下文不放进提交的 manifest；评估时与本地 `sample.jsonl` 按索引和哈希合并。
- `w5_dep_bench.py sample` 从 LCC validation/test 按固定 seed 生成盲标 worksheet，用于扩充 benchmark。
- `w5_dep_bench.py audit` 核对哈希、非复制状态、行号范围、标注一致性以及至少一条远端证据。
- 评估结果与可复制 held-out 分开报告。在实验运行完成前不声称 Week 4 的 learned 排序器在依赖集上有所提升。

### 指标
- 32/64/128/256 token 预算（主预算 64）下的 pool coverage、hit rate、line recall、平均选择成本。
- 主预算 64 下的成对 hit 比较（learned vs lexical_v2、learned vs distance、distance vs lexical_v2、lexical_v2 vs legacy lexical）。
- 报告：`LCC_Ranker_v2.md` 与 JSON 中各预算汇总。

## C. 跨任务 / 跨模型验证

程序：`week5/w5_hard.py`、`w5_cross_eval.py`、`w5_analyze.py`、`w5_masks.py`。

### 更复杂的非饱和任务
`w5_hard.py` 生成两跳、查询切换的任务：

```python
n<...> = d                    # 远端定义 A
... 填充行 ...
n<...> = n<...> + p           # 远端定义 B（第二跳）
... 填充行 ...
n<...> = n<...> + q           # 本地链 A
n<...> = n<...> - r           # 本地链 B
result = n<...>               # 查询 A 或查询 B
```

- 两个远端定义都必需；本地查询在两个链之间切换。
- 双胞胎程序只在定义 A 的一个数字上不同，答案不同；每个答案都由 Week 1 解释器重新核对。
- 距离是 Qwen token 下从读出位置到最近远端证据（定义 B）的间隔；另记录更远证据 A 的间隔。
- 同时支持统一 `n` 命名与填充行标记 `d` 命名，对应 Week 4 的命名对照。
- 生成器还校验同一 base 的四个实例 token 长度一致以及 base 级 split 完整性。
- **局限：** 查询 A 与查询 B 只在两个本地链之间切换，但需要完全相同的两个远端定义；该任务检验多跳远端证据与 sink 几何，而不是查询驱动的远端证据组选择。这一区别留待 Week 6。

### 掩码条件
- 基线：`full`、`window=64`、`local_global=64:first:4`。
- 证据来源：`gold`（gold spans）、`analyzer`（依赖锥最深叶子，沿用 Week 4 语义）、`cone`（依赖锥全部节点，包含中间远端定义）。
- 方向：`fwd` 或 `back`；可选 `_first4` sink；可选 `random_fwd[_first4]=W:COUNT` 控制。
- Week 4 paired 数据与 Week 3 needle 数据也可作为通用 JSONL 输入；`hops`、`position`、`distance_target`、`target_tokens` 会作为独立汇总分组保留。

### 模型与指标
- 任何 Hugging Face causal LM 都可通过 `AutoModelForCausalLM` 加载；tokenizer 可用模型自带或 bundled Qwen（Qwen 模型建议 `--tokenizer ../week3/_ref/tokenizer`）。可用 `--adapter` 加载 PEFT adapter。
- 读出方式与 Week 3/4 相同，为 10 类数字读出。单样本准确率、双胞胎整对准确率、Wilson 区间、相对 `full` 的配对比较、sink 与无 sink 的配对比较均输出到 CSV/JSON。
- 目的是在 full attention 未饱和的任务与其他模型家族上验证 sink + 前向稀疏边的结论，而不是替代 Week 4 的 3B 验证。

## 无需模型推理的验证
```bash
cd week5
python -m unittest -v test_week5
```
测试覆盖候选匹配、掩码的因果性/sink/前向边、任务生成器不变量以及 benchmark 构建；不加载模型权重、不训练任何参数。

GPU/CPU 运行命令见[实验室运行手册](runbooks/LAB_SETUP_ZH.md)。
