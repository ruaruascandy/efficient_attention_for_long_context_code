# Week 5 — from synthetic remote evidence to real code

**Language / 语言:** [English](#english) · [中文](#中文)

## English

Week 5 starts from the conclusions and open questions in the [Week 4 English summary](../week4/docs/summary/WEEK4_WORK_SUMMARY_EN.md).

Week 4 closed the loop on why frozen sparse attention fails and what makes remote sparse evidence usable, and identified the bottlenecks of evidence selection on real code. Its recommended directions for this week are:

1. **End-to-end LCC evaluation** of `analyzer_fwd_first4`-style masks (local window + `first:4` sinks + selected remote lines) inside LLM inference on real long-context Python.
2. **Upgrade real-code candidate generation and ranking**: tighter lexical identifier matching, a corrected ranker design, and a non-copy dependency evaluation benchmark.
3. **Cross-task / cross-model validation** of the sink + forward sparse edge finding.

**Status (2026-12-16):** Week 5 directory and branch created. The experiment design, code, and results will be added as the week proceeds.

## 中文

Week 5 从 [Week 4 中文总结](../week4/docs/summary/WEEK4_WORK_SUMMARY_ZH.md) 的结论与未决问题出发。

Week 4 已完成“稀疏注意力为何失效 → 冻结与微调何时能读取远端证据 → 真实代码选择器的落地瓶颈”的闭环，并给出了本周可继续推进的方向：

1. **在 LCC 真实长代码上端到端评估 `analyzer_fwd_first4` 类掩码**（局部窗口 + `first:4` sink + 选中的远端行）在 LLM 推理中的实际收益。
2. **升级真实代码候选生成与排序**：收紧标识符精确匹配、修正排序器特征/截距设计，并构建非复制型依赖证据评测集。
3. **跨任务 / 跨模型验证**：在更复杂的非饱和任务与其他模型上检验“Attention Sink + 前向稀疏证据边”的普适性。

**状态（2026-12-16）：** 已建立 Week 5 目录与分支，实验设计、代码与结果将在本周逐步补充。
