# O2 实验结果 —— 已可见定义下的 LoRA

**日期：** 2026-12-07（第 4 周） · **代码：** `week4`（analyzer 模式在 `15df307`；O2 结果到
`1955ec9`） · **主 adapter：** `results/lora_gu/adapter`（已跟踪；SHA-256
`7cb27194db9d9816897afdf4e2e486fde8280f44e7646c67dbbb3a6c89efc15e`）

**模型：** Qwen2.5-Coder-3B-Instruct，bf16，sdpa，36 层，RTX 4000 Ada（19.5 GB），基座
权重冻结。**数据：** `week4/data/`（统一 `n` 命名），`paired_test` 360 实例 / 180 对，
距离 450、1646、4051 token；每个距离取 `paired_train` 前 24 个基础程序训练、后 6 个验证
（288 / 72 个实例）。

## 1. 问题与设置

掩码固定为 `gold_union=64`（64 token 窗口，加上所有 gold 定义 token 全局可见），LoRA
能否学会使用已经可见的定义？训练与评估使用同一掩码。LoRA r=8，挂在 `q_proj`/`v_proj`，
alpha 16，lr 1e-4，batch 1，梯度累计 4，训练 5 轮。验证集在 epoch 1 饱和（72/72），
因此保存第 1 轮 adapter；两个复制 seed（1、2）各训练 1 轮。

## 2. 主结果

| 条件 | 单题正确 / 题数 | 双题全对 / 对数 |
|---|---:|---:|
| 冻结，`gold_union=64` | 25/360（6.9%） | 7/180（3.9%） |
| 冻结，`analyzer_union=64` | 25/360（6.9%） | 7/180（3.9%） |
| LoRA，`gold_union=64`，seed 42 | **360/360（100%）** | **180/180（100%）** |
| LoRA，`gold_union=64`，seed 1 和 2 | **360/360** | **180/180** |
| gold adapter，`analyzer_union=64` | **360/360（100%）** | **180/180（100%）** |
| LoRA，`window=64`，三档 | 89/360（24.7%） | 2/180（1.1%） |
| gold adapter 在 4051 用 `window` | 5/120（4.2%） | 0/60 |
| 打乱标签，`gold_union=64`，450 | 19/120（15.8%） | 1/60（1.7%） |

## 3. 配对比较

同一批实例；逐题精确 McNemar。每个基础程序的四道题相关，因此同时给程序级计数。

| 比较 | 冻结对/错 : LoRA 对/错 | p | 改善 / 持平 / 变差 |
|---|---|---|---|
| `gold_union`，冻结 vs LoRA | 0 : 335 | 2.857e-101 | 90 / 0 / 0 |
| `window`，冻结 vs LoRA（三档） | 27 : 84 | 5.462e-08 | 47 / 26 / 17 |
| 冻结 `window` 4051 vs gold adapter 换成 `window` 4051 | 6 : 5 | 1.000 | 4 / 21 / 5 |
| 冻结 `gold_union` 450 vs 打乱标签训练 450 | 6 : 16 | 5.248e-02 | 13 / 13 / 4 |

分距离，`gold_union`：450 档 9/120 → 120/120（p = 7.704e-34），1646 档 10/120 →
120/120（p = 1.541e-33），4051 档 6/120 → 120/120（p = 9.630e-35）；每档 30/30 个
程序改善。冻结双题在 450 / 1646 / 4051 分别为 1/60、4/60、2/60；adapter 每档都是
60/60。两个复制 seed 复现 360/360 与 180/180，配对比较完全相同（0:335，
p = 2.857e-101，90/0/0）。

## 4. 对照

- **window，三档：** 单题从 32/360 升到 89/360（p = 5.462e-08），但双题只有 2/180。
  分距离：450 13 → 25（p = 5.761e-02），1646 13 → 31（p = 6.427e-03），4051 6 → 33
  （p = 7.428e-06）；双题 0 → 1、0 → 1、0 → 0。单题提升与答案先验（众数 4 占 450 测试集
  23/120 = 19.2%）和局部线索一致。
- **感受野内的 window（450+1646）：** 53/240 单题（450 23/120，1646 30/120），1/120
  双题；对冻结 window 19:46，p = 1.089e-03，程序级 24/27/9。4051 未见过且超出 2,269
  token 感受野：28/120 单题、0/60 双题；对冻结 5:27，p = 1.131e-04，程序级 19/8/3。
  多层间接可达没有变成可用的读出证据。
- **严格切断：** gold adapter 在 4051 用 `window` 评估为 5/120 单题、0/60 双题
  （6:5，p = 1.000，程序级 4/21/5）。
- **打乱标签（450，5 轮）：** 19/120 单题、1/60 双题（6:16，p = 5.248e-02，程序级
  13/13/4），即答案先验，不是任务本身。
- **冻结复现：** `gold_union=64` 在 450 为 9/120 单题、1/60 双题，与冻结基线一致；
  450 的 gold adapter 在 window 下为 8/120、0/60。

## 5. 发现

1. **LoRA 能解锁已可见的 oracle 定义。** 同一掩码下冻结模型 25/360 单题、7/180 双题；
   adapter 360/360、180/180，90/90 个程序改善、0 个变差。两个复制 seed 复现该结果。
2. **效应是证据特异的。** 去掉定义（window）后单题高于先验，但双题回到随机；4051
   严格切断为零；感受野内的 window 训练是负对照。
3. **打乱标签不能复现该效应。** 只达到答案先验，不是任务。
4. **任务在 3B 上已饱和。** 100% 意味着没有距离梯度；结论是定性的（训练适配可以让
   可见证据变得可用），不是校准过的效应量。
5. **可部署 analyzer 选出了同样的证据。** 在这个数据上，第 2 周 analyzer 的定义 span
   与 gold 在 720/720 个实例上完全一致；冻结与 adapter 在 `analyzer_union` 下的结果都
   与 `gold_union` 完全相同。零差距是这个模板任务的属性，不是真实代码的证据。

## 6. 边界

主条件三个 seed（42、1、2），每个对照一个 seed；单一模型、单一合成模板任务；
`gold_union` 是 oracle 可见性，不是可部署选择器；逐题 McNemar 假设每个程序的四道题
相关，所以同时给程序级计数；未做多重比较校正。window 和打乱标签对照是单 seed，
应作为方向性证据阅读。

## 7. Analyzer_union（源码检查与模型验证）

`w4_analyzer.py` 用第 2 周的 `week2_mvp.analyze()` 从源码构建依赖图，取依赖锥最深节点
（定义）的字符 span，替代 gold span，掩码规则与 `gold_union` 相同。720 个实例上
analyzer 的 span 与 token 集合都与 gold 完全一致。进一步检查确认正确证据在每一层
候选集中都出现：gold 定义在 720/720 个实例的依赖锥内、是唯一的最深节点，且其 block
是依赖锥 block 的子集。因此零差距不是最后一步的巧合。审计 JSON 按 split 记录
`failures`、`in_cone`、`deepest`、`unique_gold_node`、`block_subset`、`span_exact` 和
`token_equal`，跑一次脚本即可复现全部计数。

```
paired_train: n=360 failures=0 span_exact=360 token_equal=360 pass=True
paired_test:  n=360 failures=0 span_exact=360 token_equal=360 pass=True
```

因此 `analyzer_union=64` 与 `gold_union=64` 的掩码逐 token 相同（用 `torch.equal`
验证过）。实验室模型侧已验证：冻结 `analyzer_union` 为 25/360 单题、7/180 双题
（450 9/120，1646 10/120，4051 6/120），且逐题预测与 `gold_union` 完全一致；
gold adapter 在 `analyzer_union` 下为 360/360、180/180，预测同样完全一致。在这个
受控数据上 analyzer 代价为零；真实代码的泛化未测。

## 8. 复现

```bash
python w4_lora.py --model "$MODEL" --mask gold_union --distances 450 1646 4051 \
  --epochs 5 --grad-checkpoint --out results/lora_gu
python w4_lora.py --model "$MODEL" --mask window --distances 450 1646 4051 \
  --epochs 5 --grad-checkpoint --out results/lora_win
python w4_lora.py --model "$MODEL" --mask window --distances 450 1646 \
  --epochs 5 --out results/lora_win_450_1646
python w4_lora_eval.py --model "$MODEL" --adapter results/lora_gu/adapter \
  --mask window --distances 4051 --out results/eval_lora_win_4051
python w4_compare.py --base results/main_uniform_frozen_3b/per_item.csv \
  --contrast results/lora_gu/per_item_test.csv --modes gold_union=64 \
  --out results/compare_lora_gu
```

完整命令见 `week4/docs/runbooks/LAB_SETUP_ZH.md`。逐题记录与汇总：`results/compare_lora_gu/`、
`compare_lora_win/`、`compare_lora_win_4051/`、`compare_lora_win_450_1646/`、
`compare_lora_win_450_1646_on4051/`、`compare_shuffled_450/`，以及 seed 目录。
