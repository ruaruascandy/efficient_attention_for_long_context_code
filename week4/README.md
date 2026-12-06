# week4 — paired counterfactual baseline on a frozen Qwen

**语言 / Language:** [中文](#中文) · [English](#english)

<a id="english"></a>

## English

Step 1 of Week 4: build the paired counterfactual data and measure the **frozen**
Qwen baseline under four visibility controls plus the gold oracle. Nothing here
trains a model.

The data fix the two Week-3 shortcuts:

1. **the naming leak** — evidence identifiers are n<3-digit salt><3-digit index>
   and filler identifiers are d<6-digit counter>. The salt comes from a separate
   *names* stream and the values from a *values* stream, so a name never exposes
   the seed, the step or the digit; the n/d split follows Week-3 and stops name
   resolution from replacing evidence reading as the bottleneck;
2. **the layout shortcut** — the remote definition is placed at a randomised
   line position, and the audit shows that "first line + last two lines" covers
   the remote gold in **0/720** programs.

And they add the counterfactual pair Week 3 asked for: two programs with the
same names, the same distractor lines and the same layout, **differing only in
one remote digit**, with different answers. A model that cannot read that digit
must give the same answer to both twins, so it can be right on at most one; the
"pair accuracy" (both twins correct) is therefore a clean evidence test.

### Program shape (1 hop, 4 instances per base program)

    n482003 = 4            <- the only remote number; twins differ here (4 vs 3)
    d000001 = 6            <- filler lines: d-prefix, random values
    n482009 = n482003 + 2  <- chain A, next to the query, visible in a 64-token window
    n482010 = n482003 - 1  <- chain B, the other query's chain
    result = n482009       <- query variant A (variant B: result = n482010)

Each base program yields 2 twins x 2 query variants = 4 instances. Splits are
by **base program**: both twins and both variants stay in the same split, so the
test split never shares a base program (or a template) with train.

Committed data: `data/` — 180 base programs (90 train / 90 test), 720 instances,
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
| `test_week4.py` | 17 tests: data invariants, mask semantics, rename, paired maths |
| `run_w4.sh` | end-to-end: check -> data -> audit -> gate -> baseline -> analysis |
| `LAB_SETUP_ZH.md` | step-by-step Linux lab procedure (detailed, in Chinese) |

### Diagnostics

`w4_bind.py` answers "why is full attention wrong?": it keeps the definition, the
fillers, the remote digit and every token position, and renames only the two
candidate variables (half the programs x/y, half swapped). If the renamed
condition is much better and answers-to-the-other-candidate drop, the failure is
binding; if nothing changes, the failure is finding the definition among filler
names. It runs on `paired_train` at 450 tokens by default, so the frozen test
numbers are untouched:

```bash
python w4_bind.py --model "$MODEL" --out results/bind.json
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
    --out results/frozen_3b
python w4_paired.py --per-item results/frozen_3b/per_item.csv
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

1. **命名泄漏**：证据行是 n<3 位盐><3 位序号>，填充行是 d<6 位序号>；
   盐来自独立的 *names* 流，数值来自 *values* 流，名字不再暴露 seed / step / 答案；
   n/d 前缀沿用第 3 周约定，避免"名字解析"取代"读远端数字"成为瓶颈；
2. **布局捷径**：远端定义的位置随机化，审计显示"第一行 + 最后两行"只命中
   远端 gold **0/720**；
3. 补上第 3 周报告要求的反事实对：**同名、同干扰行、同布局，只改一个远端数字**，
   答案不同。

模型若读不到那个数字，两个 twin 的输入在可见范围内完全相同，只能给出同一个
答案，最多对一半；因此"**pair accuracy**（两个 twin 都对）"是干净的证据检验。

### 程序形状（1 跳，每个基础程序 4 个实例）

    n482003 = 4            <- 唯一的远端数字；twin 改这里（4 vs 3）
    d000001 = 6            <- 填充行：d 前缀、随机数值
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
python w4_bind.py --model "$MODEL" --out results/bind.json
```

### 常见坑

- 冻结基线只跑 `paired_test`；`paired_train` 留给 O2 的 LoRA。
- 不要用 `--limit` 跑配对分析：截断会拆散 twin 对（脚本会提示跳过不完整对）。
- `gold_union=64` 用 gold 标注，**不能**和有方法对照一起排名。
- mask 不省算力：这里报告的是"可见性"对准确率的影响，不是 wall-clock 加速。
- 生成器默认 `--per-distance 60`（180 个基础程序）；要更大样本加 `--per-distance 100`。
