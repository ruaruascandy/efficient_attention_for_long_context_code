# week4 — paired counterfactual baseline on a frozen Qwen

**语言 / Language:** [中文](#中文) · [English](#english)

<a id="english"></a>

## English

Step 1 of Week 4: build the paired counterfactual data and measure the **frozen**
Qwen baseline under four visibility controls plus the gold oracle. Nothing here
trains a model.

The data fix the two Week-3 shortcuts:

1. **the naming leak** — every identifier is n<3-digit salt><3-digit index> with
   one shared counter (fillers and evidence alike). The salt comes from a
   separate *names* stream and the values from a *values* stream, so a name never
   exposes the seed, the step or the digit. The main baseline keeps this uniform
   numbering; the two separate naming contrasts are described below;
2. **the layout shortcut** — the remote definition is placed at a randomised
   line position, and the audit shows that "first line + last two lines" covers
   the remote gold in **0/720** programs.

And they add the counterfactual pair Week 3 asked for: two programs with the
same names, the same distractor lines and the same layout, **differing only in
one remote digit**, with different answers. A model that cannot read that digit
must give the same answer to both twins, so it can be right on at most one; the
"pair accuracy" (both twins correct) is therefore a clean evidence test.

### Two naming contrasts (both against the same original data)

The main baseline keeps the uniform numbering. Two manipulations are measured
separately, each compared with the original data, never with each other:

| contrast | what changes | what it answers | tool |
|---|---|---|---|
| x/y | only the two candidate chains are renamed x…/y… (half of the bases swapped) | does separating the two candidates help? | w4_bind.py |
| n/d | only the first character of filler identifiers becomes d; the numbering is untouched | does marking filler lines help locate the remote definition? | w4_pair.py --filler-prefix d |

The n/d contrast is byte-controlled: replacing that leading d with n reproduces
the baseline program exactly, which test_week4.py asserts on every instance.

### Program shape (1 hop, 4 instances per base program)

    n482003 = 4            <- the only remote number; twins differ here (4 vs 3)
    n482004 = 6            <- filler line (d-prefixed only in the n/d contrast)
    n482009 = n482003 + 2  <- chain A, next to the query, visible in a 64-token window
    n482010 = n482003 - 1  <- chain B, the other query's chain
    result = n482009       <- query variant A (variant B: result = n482010)

Each base program yields 2 twins x 2 query variants = 4 instances. Splits are
by **base program**: both twins and both variants stay in the same split, so the
test split never shares a base program (or a template) with train.

Committed data: `data/` (uniform naming, the main baseline) and `data_fillers_d/` (same programs, filler-prefix contrast) — 180 base programs (90 train / 90 test), 720 instances,
distances 450 / 1646 / 4051 Qwen tokens.

### Controls measured

| mode | what it is |
|---|---|
| `full` | causal full attention |
| `window=64` | sliding window, at most 64 keys per row |
| `local_global=64:first:4` | window 64 + the first four tokens global (Longformer-style) |
| `block=4` | fixed 4-source-line chunks, block-diagonal, **true cutoff** (fixed SabreCoder-style chunk proxy) |
| `gold_union=64` | window 64 + every gold evidence token global — **oracle**, uses annotations, not deployable |

`window=64`, `local_global` and `block=4` cannot see the remote definition, so
their twin predictions must be identical; expect **pair accuracy 0**. The
interesting numbers are `full` versus `gold_union=64`: the gap is "visible but
unused", the Week-3 finding this data is built to test.

### Files

| File | Purpose |
|---|---|
| `w4_pair.py` | generator: twins, two query variants, layouts, splits |
| `w4_audit.py` | independent audit of every design claim (runs without a GPU) |
| `w4_gate.py` | readout gate on the new data: leak (must pass), full and pair accuracy |
| `w4_bind.py` | binding diagnostic: rename only the two candidate variables and compare |
| `w4_run.py` | frozen Qwen runner, one row per (instance, mode) |
| `w4_paired.py` | paired analysis: pair accuracy, flip rate, exact McNemar |
| `w4_compare.py` | paired comparison between two runs (e.g. uniform vs n/d contrast) |
| `w4_lora.py` | O2: LoRA training under a fixed mask (gold_union / window), with validation and test evaluation |
| `w4_lora_eval.py` | O2 controls: evaluate the frozen base or a saved adapter under a chosen mask |
| `w4_analyzer.py` | analyzer_union: Week-2 analyzer spans as deployable evidence, plus the span/token audit |
| `lcc_sample.py` | fixed-seed LCC-Python validation sample and manual-review sheet |
| `test_week4.py` | 19 tests: data invariants, naming contrasts, mask semantics, paired maths |
| `run_w4.sh` | end-to-end: check -> data -> audit -> gate -> baseline -> analysis |
| `RESULTS.md` | index of the committed results, the reproduced numbers and how to rerun |
| `LAB_SETUP_ZH.md` | step-by-step Linux lab procedure (detailed, in Chinese) |

### Diagnostics

`w4_bind.py` answers "why is full attention wrong?": it keeps the definition, the
fillers, the remote digit and every token position, and renames only the two
candidate variables (half the programs x/y, half swapped). If the renamed
condition is much better and answers-to-the-other-candidate drop, the failure is
binding; if nothing changes, the failure is finding the definition among filler
names. It runs on `paired_train`, samples base programs per distance, and
writes a per-distance breakdown to the JSON:

```bash
python w4_bind.py --model "$MODEL" --distances 450 1646 4051 --out results/bind_xy.json
```

### Run

```bash
export MODEL=/data/models/Qwen2.5-Coder-3B-Instruct
bash run_w4.sh                      # everything, results under results/<timestamp>/
```

or step by step (see `LAB_SETUP_ZH.md`):

```bash
python ../week3/lab_check.py --model "$MODEL"
python -m unittest -v test_week4
python w4_gate.py --model "$MODEL" --limit 16 --distances 450 --out results/gate4.json
python w4_audit.py --data data/paired_all.jsonl --out results/audit.json
python w4_run.py --model "$MODEL" --data-dir data --split paired_test \
    --modes full,window=64,local_global=64:first:4,block=4,gold_union=64 \
    --out results/main_uniform_frozen_3b

# n/d contrast: same runner, filler-prefixed data, then a paired comparison
python w4_run.py --model "$MODEL" --data-dir data_fillers_d --split paired_test \
    --modes full,window=64,local_global=64:first:4,block=4,gold_union=64 \
    --out results/nd_contrast_frozen_3b
python w4_compare.py --base results/main_uniform_frozen_3b/per_item.csv \
    --contrast results/nd_contrast_frozen_3b/per_item.csv --out results/compare_nd
python w4_paired.py --per-item results/main_uniform_frozen_3b/per_item.csv
```

### Metrics

- **accuracy** — single-instance accuracy with a Wilson interval.
- **pair accuracy** — share of twin pairs where *both* are correct. This is the
  evidence test: a model blind to the changed digit answers the same to both and
  scores 0 here.
- **pred flip rate** — share of pairs whose predicted digit changes when only
  the remote digit changes.
- **same prediction rate** — complement of the flip rate.
- **exact McNemar** — paired comparison between two modes on the same instances.

---

<a id="中文"></a>

## 中文

第 4 周第一步：构造**配对反事实数据**，测**冻结** Qwen 在四种可见性对照 +
gold oracle 下的基线。本目录**不训练任何模型**。

### 数据修掉了第 3 周的两条捷径

1. **命名泄漏**：所有变量名统一为 n<3 位盐><3 位序号>，填充行和证据行共用同一个
   递增计数器；盐来自独立的 *names* 流，数值来自 *values* 流，名字不再暴露
   seed / step / 答案。主基线保持这套统一编号，两个命名对照见下文；
2. **布局捷径**：远端定义的位置随机化，审计显示"第一行 + 最后两行"只命中
   远端 gold **0/720**；
3. 补上第 3 周报告要求的反事实对：**同名、同干扰行、同布局，只改一个远端数字**，
   答案不同。

模型若读不到那个数字，两个 twin 的输入在可见范围内完全相同，只能给出同一个
答案，最多对一半；因此"**pair accuracy**（两个 twin 都对）"是干净的证据检验。

### 两个命名对照（都对照同一份原版数据）

主基线保持统一编号。两个操作分开度量，各自与原版比较，彼此不比较：

| 对照 | 改什么 | 回答什么 | 工具 |
|---|---|---|---|
| x/y | 只把两条候选链改名 x…/y…（一半基础程序交换） | 把两个候选区分开有没有帮助？ | w4_bind.py |
| n/d | 只把填充行标识符首字符改成 d，编号完全不动 | 把填充行标出来，远端定义是否更容易定位？ | w4_pair.py --filler-prefix d |

n/d 对照是逐字节受控的：把首字母 d 换回 n 就逐字等于主基线程序，
test_week4.py 对每个实例都有断言。

### 程序形状（1 跳，每个基础程序 4 个实例）

    n482003 = 4            <- 唯一的远端数字；twin 改这里（4 vs 3）
    n482004 = 6            <- 填充行（只在 n/d 对照里把首字母改成 d）
    n482009 = n482003 + 2  <- 链 A，紧邻查询，64 token 窗口内可见
    n482010 = n482003 - 1  <- 链 B，另一个查询变体用
    result = n482009       <- 查询变体 A（变体 B：result = n482010）

每个基础程序 = 2 个 twin × 2 个查询变体 = 4 个实例；**按基础程序切分**，
train/test 不共享任何基础程序。

已提交数据：`data/` — 180 个基础程序（90 train / 90 test），720 个实例，
三个距离 450 / 1646 / 4051 Qwen token。

### 五种模式

| 模式 | 含义 |
|---|---|
| `full` | 因果全注意力 |
| `window=64` | 滑动窗口，每行最多 64 个 key |
| `local_global=64:first:4` | 窗口 64 + 前 4 个 token 全局（Longformer 风格） |
| `block=4` | 固定 4 行分块、块对角、**真切断**（固定 SabreCoder 风格分块代理） |
| `gold_union=64` | 窗口 64 + 全部 gold 证据 token 全局 —— **oracle，用标注，不可部署** |

`window`、`local_global`、`block` 都看不到远端定义，因此 twin 预测必然相同，
**pair accuracy 应为 0**；真正有信息的是 `full` 与 `gold_union=64` 的差距
（"看得见但用不上"，第 3 周的核心发现）。

### 指标

- **accuracy**：单实例准确率 + Wilson 区间；
- **pair accuracy**：两个 twin 都对的配对占比（核心证据指标）；
- **pred flip rate**：只改远端数字时预测发生翻转的配对占比；
- **same prediction rate**：翻转率的补；
- **exact McNemar**：两个模式在同一批实例上的配对检验。

### 诊断：full 为什么错

`w4_bind.py` 只改两个候选变量的名字（一半程序 x/y、一半交换），定义、填充行、
远端数字、所有 token 位置全部不动。改名后明显变好、且"答成另一候选"变少 → 是
候选绑定问题；改名后没变化 → 是"在填充行里找定义"的问题。默认在 `paired_train`
的 450 token 上跑，不碰冻结基线：

```bash
python w4_bind.py --model "$MODEL" --distances 450 1646 4051 --out results/bind_xy.json
```

### 常见坑

- 冻结基线只跑 `paired_test`；`paired_train` 留给 O2 的 LoRA。
- 不要用 `--limit` 跑配对分析：截断会拆散 twin 对（脚本会提示跳过不完整对）。
- `gold_union=64` 用 gold 标注，**不能**和有方法对照一起排名。
- mask 不省算力：这里报告的是"可见性"对准确率的影响，不是 wall-clock 加速。
- 生成器默认 `--per-distance 60`（180 个基础程序）；要更大样本加 `--per-distance 100`。
