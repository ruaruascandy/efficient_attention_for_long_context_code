# 第五周实验报告｜长上下文代码补全中的稀疏注意力与证据选择

**核心结论**　人工标注的证据能让两个冻结模型在真实代码补全中取得接近完整注意力的平均负对数似然（NLL）。目前的自动选择器仍未稳定超过等预算的连续近邻。下一步值得检验的是，联合保留相互依赖的代码行，能否比逐行排序更有效地利用有限预算。

## 1. 研究目标

本周研究三个问题。给定相同的远端 token 预算，自动选择相关代码行能否超过直接扩展近邻上下文？如果事先知道哪些代码行与目标有关，模型能在多大程度上保留完整注意力的补全质量？保留序列最初的四个 token（First4）是否会影响结果？

## 2. 实验设置与方法

| 项目 | 配置 |
| --- | --- |
| 模型 | Qwen2.5-Coder-3B-Instruct、Qwen2.5-Coder-7B-Instruct |
| 模型权重 | 两种模型均冻结，本轮未使用 LoRA |
| 硬件与计算配置 | NVIDIA RTX 4000 Ada Generation，BF16，PyTorch SDPA |
| 合成任务 | 两跳依赖预测，按单题准确率和同一程序的变体一致性评估 |
| 真实代码任务 | LCC-Python 单行补全，采用教师强制评分 |
| 选择预算 | 固定最近 64 个上下文 token，另选最多 64 或 128 个远端 token |
| 主要指标 | 平均 NLL、困惑度、token 准确率、注意力连接数和计时 |

Full Attention 允许每个位置访问全部可见前缀。Sliding Window 只保留最近的位置。Local–Global 在滑动窗口外额外保留 First4。

Lexical V2 根据代码标识符匹配程度排序。Distance 在同一候选池中优先选择最近的代码行。Learned 使用已训练的线性排序器。Recent Match 和 Random Match 分别选取连续近邻和随机远端位置，逐题匹配 Distance 实际使用的新增 token 数。Oracle 根据人工标注选择证据行，标注时可以看到目标代码，因此仅作为参考。

## 3. 评估方法修正

- **两跳任务。** 移除 `p == r` 导致的代数抵消捷径，分别改变两个依赖值和查询，检查同一基础程序的八种变体。
- **掩码与预算。** 使用完整上下文中的 token 位置划定局部和远端范围。评分时固定局部前缀，避免目标逐渐变长时丢失局部证据。重叠位置只计费一次。
- **指标。** 每题先计算目标 token 的平均 NLL，再对样本取平均。宏平均困惑度为 `exp(mean_nll)`，语料困惑度为 `exp(sum(nll_i × n_i) / sum(n_i))`，其中 `n_i` 为每题目标 token 数。逐题困惑度的算术平均仅用于对照旧结果。
- **统计。** 在相同样本上比较方法。双侧符号检验衡量逐题胜负是否失衡，平局不计入检验。报告的 p 值未经多重比较校正。平均差的 95% 置信区间来自按题配对的 10,000 次 bootstrap 重采样。

## 4. 合成两跳依赖实验

| 实验条件 | 3B 准确率 ↑ | 7B 准确率 ↑ |
| --- | ---: | ---: |
| Clean · Full Attention | 213/720 (29.58%) | 114/720 (15.83%) |
| Cross N · Full Attention | 62/720 (8.61%) | 80/720 (11.11%) |
| Cross D · Full Attention | 61/720 (8.47%) | 64/720 (8.89%) |
| Cross N · Gold + First4 | 51/720 (7.08%) | 60/720 (8.33%) |
| Cross D · Gold + First4 | 54/720 (7.50%) | 35/720 (4.86%) |

Clean 使用无干扰的训练划分做能力检查，未用它更新模型权重。Cross N 与 Cross D 使用测试划分，干扰变量的命名方式不同。每组包含 90 个基础程序，每个程序有 8 个变体。Gold + First4 让模型访问已知依赖位置和序列开头的四个 token。

即使在 Clean 条件下，两个模型也难以稳定完成两跳推理。带干扰时，在所测的各个掩码条件下，两种模型都没有在任何一个基础程序上答对全部 8 个变体。扩大到 7B 或直接提供依赖位置均未带来一致改善。

Clean 与 Cross 使用不同划分，分数差不能直接解释为干扰代码的因果效应。由于基础推理能力也会影响结果，后续将两跳任务保留为辅助诊断，主要使用真实代码补全评估选择策略。

## 5. LCC 数据集扩充

从 LCC-Python 的 validation 划分抽取 500 条候选样本，经过筛选和去重后选出 270 条新增样本，与原有 30 条共同构成 300 条评估数据。

| 子集 | 样本数 | 用途 |
| --- | ---: | --- |
| Dev30 | 30 | 开发、调试和协议检查 |
| Oracle70 | 70 | 人工标注证据，分析选择质量 |
| Test200 | 200 | 无人工证据标注的基线比较 |

Oracle70 的标注经 AI 辅助复核。Strong 和 Partial 分别表示证据对目标代码提供较强或部分支持。Copy 表示可以从上下文直接复制目标行，Docstring 表示目标位于文档字符串中。

| 证据类别 | 样本数 | 占比 |
| --- | ---: | ---: |
| Strong | 16 | 22.86% |
| Partial | 36 | 51.43% |
| Copy | 16 | 22.86% |
| Docstring | 2 | 2.86% |

扩展实验共得到 **15,940 条逐题记录**，由两个模型分别运行 Oracle70 的 31 个条件和 Test200 的 29 个条件产生。Test200 省略了两种 Oracle 预算。三个子集之间未发现重复索引、重复上下文、重复目标或连续 20 行片段重叠。逐题复算与 616 行汇总及 9,182 行配对统计一致。

## 6. 真实代码补全结果

以下各表的平均 NLL 越低越好。评分时模型可以看到目标行中此前的正确 token，因此结果衡量逐 token 预测质量。表中自动选择方法默认使用 128 个远端 token 的预算上限并保留 First4。滑窗与 Local–Global 后面的数字表示窗口宽度。

### 6.1 Test200 上的连续近邻对照

| Test200 上的方法 | 3B 平均 NLL ↓ | 7B 平均 NLL ↓ |
| --- | ---: | ---: |
| Full Attention | 1.1015 | 1.1032 |
| Sliding Window 64 | 2.3275 | 2.5013 |
| Sliding Window 192 | 1.8519 | 1.8674 |
| Local–Global 64 | 1.7367 | 1.7009 |
| Local–Global 192 | 1.4600 | 1.4398 |
| Lexical V2 | 1.5488 | 1.5150 |
| Learned | 1.4893 | 1.4763 |
| Distance | 1.4490 | 1.4389 |
| **Recent Match** | **1.4283** | **1.4289** |

Recent Match 在两种模型上都取得了所列稀疏方法中最低的平均 NLL。下表计算 Recent Match 减去 Distance 的差值，负数表示 Recent Match 更好。

| 模型 | 平均 NLL 差 | 95% 置信区间 | Recent 胜 / 负 / 平 | 双侧 p 值 |
| --- | ---: | ---: | ---: | ---: |
| 3B | −0.0207 | [−0.0718, 0.0292] | 96 / 101 / 3 | 0.7757 |
| 7B | −0.0100 | [−0.0550, 0.0341] | 93 / 104 / 3 | 0.4763 |

两个置信区间都包含零。现有数据无法确认两种策略中哪一种稳定占优。此前 Distance 相对短滑窗的部分收益，可能来自它让模型看到了更多附近代码。Week 6 应保留 Recent Match 作为主要对照。

### 6.2 Oracle70 上的人工证据参考

| Oracle70 上的方法 | 3B 平均 NLL ↓ | 7B 平均 NLL ↓ |
| --- | ---: | ---: |
| Full Attention | 1.0919 | 1.0746 |
| Local–Global 64 | 1.8079 | 1.7347 |
| Learned 128 | 1.5475 | 1.5127 |
| Distance 128 | 1.4904 | 1.4310 |
| Recent Match 128 | 1.4410 | 1.4000 |
| Oracle 64 | 1.1058 | 1.0698 |
| **Oracle 128** | **1.0493** | **1.0263** |

Oracle 128 平均每题只使用 63.11 个额外远端 token。将 70 题的连接数分别求和后，Oracle 128 的总连接数为 Full 的 **3.70%**。同一批样本上，Recent Match 平均使用 125.23 个新增 token，总连接数为 Full 的 3.03%。较远的位置可以被更多后续位置访问，所以选择更少的 token 仍可能产生更多连接。

去掉 16 条 Copy 和 2 条 Docstring 后，保留 52 条非复制代码，以检验 Oracle 的表现能否延续到无法直接复制目标行的样本。

| 非复制代码（52 条） | 3B 平均 NLL ↓ | 7B 平均 NLL ↓ |
| --- | ---: | ---: |
| Full Attention | 1.1291 | 1.1095 |
| Learned 128 | 1.5794 | 1.5586 |
| Distance 128 | 1.5343 | 1.4914 |
| Recent Match 128 | 1.5257 | 1.4852 |
| Oracle 128 | 1.1114 | 1.0811 |

Oracle 128 相对 Recent Match 在 3B 上取得 42 胜 10 负（p ≈ 0.000009），在 7B 上取得 38 胜 14 负（p ≈ 0.001195）。相对 Full，两种模型均为 32 胜 20 负（p = 0.1263）。这支持“人工证据下的平均 NLL 接近 Full”的描述，但尚未证明等效或稳定超越 Full。

### 6.3 保留序列开头四个 token 的效果

在 Test200 上固定 Distance 128 选择的远端位置，只改变是否保留 First4。

| 模型 | 不保留 First4 | 保留 First4 | NLL 相对降幅 | 改善题数 |
| --- | ---: | ---: | ---: | ---: |
| 3B | 1.7925 | 1.4490 | 19.2% | 161/200 |
| 7B | 1.8635 | 1.4389 | 22.8% | 178/200 |

保留 First4 在两种模型上都明显改善了补全质量。后续实验应固定这一设置，避免将初始 token 的收益归因于证据选择。若要解释注意力汇聚（attention sink）的机制，还需分析注意力权重或设置其他位置对照。

## 7. 证据命中率与补全质量

在 52 条非复制代码上，命中率表示至少选中一条人工标注证据行的样本比例。覆盖率先计算每题自动方法覆盖了 Oracle 128 所选远端 token 位置的多大比例，再对 52 题取平均。

| 方法 | 至少命中一行 | 命中率 | Oracle 远端 token 平均覆盖率 |
| --- | ---: | ---: | ---: |
| Distance | 32/52 | 61.54% | 23.71% |
| Lexical V2 | 34/52 | 65.38% | 23.22% |
| Learned | 40/52 | 76.92% | 22.82% |

Learned 在 40 题中命中至少一条证据行，但平均仅覆盖 Oracle 远端位置的 22.82%，其平均 NLL 也高于 Distance。既有排序器主要从可复制目标的样本中学习，可能更擅长找到单条匹配行。当前结果尚不能确定，性能差距来自候选池遗漏、排序错误，还是选中的证据不够完整。

**案例 2869**　目标行为 `for title in titles[section]:`。第 287–293 行定义各节的字段，第 300–302 行确定当前节，第 346–347 行进入相应处理分支。Learned 选了 124 个远端 token，只覆盖 Oracle 所选 126 个位置中的 6 个。7B 的 NLL 分别为 Learned 6.1294、Oracle 1.8257、Full 1.7554。该案例为检验联合选择提供了具体对象。

## 8. 计算成本与局限

| Test200 上的方法 | 总连接数占 Full 的比例 | 3B 秒/题 | 7B 秒/题 |
| --- | ---: | ---: | ---: |
| Full Attention | 100% | 0.3975 | 0.7530 |
| Recent Match 128 | 3.92% | 0.3963 | 0.7518 |
| Distance 128 | 4.30% | 0.3964 | 0.7517 |
| Learned 128 | 4.97% | 0.3963 | 0.7519 |

连接比例按整个子集的连接总数计算。当前实现通过四维掩码控制注意力可见性，记录的计时从候选选择和掩码构建之后开始。各方法记录的耗时接近，现阶段只能报告逻辑连接减少，尚无端到端推理加速的证据。

Test200 只有 22 条样本的上下文达到 4,096 tokens，较长上下文上的结果仍有较大不确定性。若使用 Test200 的结果指导 Week 6 设计，最终评估应另设按上下文长度分层抽样、与既有数据去重的独立留出集。

## 9. 结论与第六周计划

本周确定了两个参照。连续近邻体现了简单扩展上下文能够达到的水平，人工标注体现了模型获得针对性证据时的表现。两者之间的差距在排除直接复制后仍然存在。接下来需要验证，自动方法能否利用代码依赖关系缩小这一差距。

1. 从可见前缀提取变量定义、参数传递、返回值来源和控制条件，构建候选证据组。
2. 统计候选池在排序前能覆盖多少标注证据，区分候选缺失与排序问题。
3. 使用相同的候选池、结构信息、First4 和 token 预算，对比逐行选择与证据组联合选择。重叠部分只计一次成本。
4. 保留 Recent Match、Distance 和 Full，分别报告 NLL、证据覆盖率、总连接数和包含选择与建掩码开销的端到端耗时。

## 10. 实验记录

- [修正后的两跳实验与 Dev30 结果 (aa94ca9)](https://github.com/ruaruascandy/efficient_attention_for_long_context_code/tree/aa94ca9d5b9d9da149ac7007aa5b134dabeed813/week5/results/revision_20261216_215803)
- [Oracle70 与 Test200 实验目录 (355a746)](https://github.com/ruaruascandy/efficient_attention_for_long_context_code/tree/355a7463f0bdaf25dc4c5ee052cf66a4c125ca5d/week5/results/expand_20261218_202344)
- [运行清单](https://github.com/ruaruascandy/efficient_attention_for_long_context_code/blob/355a7463f0bdaf25dc4c5ee052cf66a4c125ca5d/week5/results/expand_20261218_202344/run_manifest.json)
- [数据去重与标注审计](https://github.com/ruaruascandy/efficient_attention_for_long_context_code/blob/355a7463f0bdaf25dc4c5ee052cf66a4c125ca5d/week5/results/expand_20261218_202344/audit_report.json)
- [英文标注表](https://github.com/ruaruascandy/efficient_attention_for_long_context_code/blob/355a7463f0bdaf25dc4c5ee052cf66a4c125ca5d/week5/annotations/lcc/LCC_Oracle70_Annotations_EN.csv)
- [评估脚本](https://github.com/ruaruascandy/efficient_attention_for_long_context_code/blob/355a7463f0bdaf25dc4c5ee052cf66a4c125ca5d/week5/w5_lcc_eval_v2.py)
- [统计汇总脚本](https://github.com/ruaruascandy/efficient_attention_for_long_context_code/blob/355a7463f0bdaf25dc4c5ee052cf66a4c125ca5d/week5/w5_reaggregate.py)
