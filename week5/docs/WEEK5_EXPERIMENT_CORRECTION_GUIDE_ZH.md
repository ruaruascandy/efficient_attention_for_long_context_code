# Week 5 实验修正指南

**适用版本**　[week5 · 088a986](https://github.com/ruaruascandy/efficient_attention_for_long_context_code/commit/088a986c595dcfa4daf921e5029899f4bddc014c)　｜　**对照版本**　[edc3d3d](https://github.com/ruaruascandy/efficient_attention_for_long_context_code/commit/edc3d3d4bab0fa331a2748123a1519147baa20d8)　｜　**模型**　冻结的 Qwen2.5-Coder 3B / 7B

先保留原始结果，再修正测量方式。新的两跳测试要回答“模型是否同时使用了两条远端定义”，LCC 要回答“同样多的上下文预算下，选择远端行能否优于直接多读邻近代码”。本轮不需要 LoRA，也不需要下载其他模型。

这是实施文档。第 1 节是独立可运行的复算脚本，后面的函数片段需要按标注接入项目。标有 **新增** 的参数和输出在 `088a986` 中还不存在。行号均指该提交，改完后按函数名定位。

**第一次打开时**，先完成第 0 节和第 1 节。看到 3B Distance 的宏平均 PPL 为 5.69 后，再分别改两跳与 LCC。两部分可以独立完成，卡在其中一部分时，另一部分仍可继续。

| 快速定位 | 入口 |
|---|---|
| 旧 CSV 复算 | [第 1 节](#recompute) |
| 两跳生成与评估 | [第 2 节](#two-hop) |
| 局部窗口与候选 | [第 3 节](#visibility) |
| 对照与预算 | [第 4 节](#baselines) |
| 单测和 GPU 命令 | [第 5 节](#run) |
| 提交检查 | [第 6 节](#archive) |

## 修改清单

| 顺序 | 位置（相对 `week5/`） | 动手改什么 | GPU |
|---|---|---|---|
| 1 | `w5_lcc_eval.py`、新增 `w5_reaggregate.py` | 重算 PPL、配对检验和子集，先建立回归参照 | 无 |
| 2 | `w5_hard.py`、`w5_cross_eval.py` | 排除抵消和固定推断捷径，分别改变 `d`、`p` | 生成和验证不需要 |
| 3 | `w5_candidates.py`、`w5_masks.py`、`w5_lcc_eval.py` | 统一按真实 token 位置划分候选和可见区 | 单测不需要 GPU |
| 4 | `w5_lcc_eval.py` | 增加连续近邻、随机、标注证据对照 | 新掩码需要 |
| 5 | `test_week5.py`、实验命令 | 先做无干扰验证，再跑 3B 和 7B | 需要 |

## 0. 准备工作与结果隔离

在实验室终端进入项目。下面各节默认工作目录为 `week5/`。本指南统一使用两个新入口 `w5_hard_v2.py` 和 `w5_lcc_eval_v2.py`。先核对分支和未提交文件。若本地已经有新修改，保留它们，按函数名合并本方案。

```bash
source "$HOME/venv-week3/bin/activate"
cd "$HOME/proj/efficient_attention_for_long_context_code/week5"
git status --short --branch
git rev-parse --short HEAD
python -m unittest -v test_week5

export M3="$HOME/models/qwen25coder3b"
export M7="/scratch/$USER/models/qwen25coder7b"
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
export RUN="results/revision_$(date +%Y%m%d_%H%M%S)"
mkdir -p results
mkdir "$RUN"
printf '输出目录 %s\n' "$RUN"
```

- 不覆盖 `data_hard/`、`data_hard_d/`、`results/cross_*` 和 `results/lcc_eval_*`。打开新终端后，恢复同一个 `RUN` 路径，避免重复运行覆盖结果。
- 旧结果保留为“原始任务诊断”。第 1 节只读原表。新任务和改变可见规则后的 LCC 都用新目录。
- `/scratch` 可能只在原机器上可用。切换实验室电脑时先检查 `ls "$M7"/config.json`。保留输出和数据清单在项目目录。

**创建两个新入口**。 以下命令只在目标文件不存在时复制。第 1、3、4 节中提及的 `w5_lcc_eval.py` 行号均定位到原文件，实际修改放入它的 v2 副本。其余共享模块按清单修改并保留兼容入口。

```bash
cp -n w5_hard.py w5_hard_v2.py
cp -n w5_lcc_eval.py w5_lcc_eval_v2.py
```

<a id="recompute"></a>

## 1. 先完成不需要 GPU 的复算

### 1.1 修正 2a 和 2d

[`w5_lcc_eval.py` 第 109–162 行](https://github.com/ruaruascandy/efficient_attention_for_long_context_code/blob/088a986/week5/w5_lcc_eval.py#L109-L162) 直接平均各条 PPL，离群行的影响很大。主表报告下表前三个指标，数值越小越好。`n_i` 是 `n_target_tokens`，不含上下文或 padding。

| 输出字段 | 定义 | 解读 |
|---|---|---|
| `mean_nll` | `mean(nll_i)` | 每条补全等权，作为主排序指标 |
| `macro_ppl` | `exp(mean_nll)` | 每条 PPL 的几何平均，排序应与 mean_nll 一致 |
| `corpus_ppl` | `exp(sum(n_i * nll_i) / sum(n_i))` | 每个目标 token 等权 |
| `mean_item_ppl_legacy` | `mean(teacher_ppl)` | 仅复现旧表，禁止用来选最优方法 |

保留 `mean_token_acc` 并注明按样本平均。`teacher_exact` 是在正确前缀下每个位置都答对，不能称为自由生成整行成功率。没有运行 `--score generate` 或 `both` 时，生成类指标保持空值。

### 1.2 可直接保存的复算脚本

在 `week5/` 新建 `w5_reaggregate.py`，复制下面整个代码块。只用 Python 标准库。输入是单次 LCC 运行的 `per_item.csv` 和人工标注。脚本拒绝重复行、缺标注、无效数值、方法之间缺样本及目标长度不一致。缺行时先核查 `metrics.json` 的 `skipped`，不要用 0 补齐。

```python
# w5_reaggregate.py
import argparse
import csv
import math
from collections import defaultdict
from itertools import combinations
from pathlib import Path
from statistics import fmean

def read_csv(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

def write_csv(path, rows):
    if not rows:
        raise ValueError(f"empty output: {path}")
    with path.open("x", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

def sign_p(w, l):
    n = w + l
    if not n:
        return 1.0
    tail = sum(math.comb(n, i) for i in range(min(w, l) + 1))
    return min(1.0, 2 * tail / (2 ** n))

def score_summary(rows):
    nll = [float(r["teacher_nll"]) for r in rows]
    nt = [int(r["n_target_tokens"]) for r in rows]
    if any(n <= 0 for n in nt) or not all(
            math.isfinite(v) and v >= 0 for v in nll):
        raise ValueError("invalid target length or NLL")
    avg = fmean(nll)
    micro = math.fsum(n * v for n, v in zip(nt, nll)) / sum(nt)
    return dict(n=len(rows), target_tokens=sum(nt), mean_nll=avg,
                macro_ppl=math.exp(avg), corpus_ppl=math.exp(micro),
                mean_token_acc=fmean(float(r["teacher_token_acc"]) for r in rows),
                tf_exact_rate=fmean(float(r["teacher_exact"]) for r in rows),
                mean_item_ppl_legacy=fmean(float(r["teacher_ppl"]) for r in rows))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--annotations", type=Path, default=Path(
        "../week4/annotations/lcc/LCC_Sample_Verification_ZH.csv"))
    args = ap.parse_args()
    ann = {}
    for a in read_csv(args.annotations):
        i = int(a["index"])
        if i in ann:
            raise ValueError(f"duplicate annotation {i}")
        ann[i] = a
    methods = defaultdict(dict)
    subsets = defaultdict(set)
    meta = {}
    for r in read_csv(args.source):
        i, name = int(r["index"]), r["condition_label"]
        if i not in ann or i in methods[name]:
            raise ValueError(f"missing annotation or duplicate: {i}, {name}")
        a = ann[i]
        kind = a["verdict_target_type"].strip().lower()
        copy = a["verdict_copyable"].strip().lower()
        remote = r["has_remote_evidence"].strip().lower()
        if (kind not in {"code", "docstring"} or copy not in {"yes", "no"}
                or remote not in {"true", "false"}):
            raise ValueError(f"check labels for {i}")
        identity = (int(r["n_target_tokens"]), int(r["n_ctx_tokens"]), remote)
        if meta.setdefault(i, identity) != identity:
            raise ValueError(f"condition mismatch {i}")
        methods[name][i] = r
        subsets["all"].add(i)
        if remote == "true":
            subsets["remote"].add(i)
        tag = ("docstring" if kind == "docstring" else
               "copy" if copy == "yes" else "noncopy_code")
        subsets[tag].add(i)
    if len(methods) < 2 or any(set(d) != subsets["all"] for d in methods.values()):
        raise ValueError("need at least two conditions with identical item IDs")
    summaries, pairs = [], []
    for sub, indices in subsets.items():
        ids = sorted(indices)
        for name, d in sorted(methods.items()):
            summaries.append(dict(subset=sub, condition=name,
                                  **score_summary([d[i] for i in ids])))
        for a, b in combinations(sorted(methods), 2):
            delta = [float(methods[a][i]["teacher_nll"]) -
                     float(methods[b][i]["teacher_nll"]) for i in ids]
            wins = sum(d < 0 for d in delta)
            losses = sum(d > 0 for d in delta)
            pairs.append(dict(subset=sub, method_a=a, method_b=b, n=len(ids),
                              delta_nll_a_minus_b=fmean(delta), wins_a=wins,
                              losses_a=losses, ties=len(ids)-wins-losses,
                              p_sign_raw=sign_p(wins, losses)))
    args.out.mkdir(parents=True, exist_ok=False)
    write_csv(args.out / "summary_by_subset.csv", summaries)
    write_csv(args.out / "paired_nll.csv", pairs)
    print({k: len(v) for k, v in subsets.items()})

if __name__ == "__main__":
    main()
```

运行复算，不需要权重。该脚本使用已有人工标注来确定目标类型，使用每轮 CSV 内的 `has_remote_evidence` 确定远端子集。`remote` 与另外三个分类重叠，不能把四组人数相加。

```bash
python w5_reaggregate.py results/lcc_eval_3b/per_item.csv "$RUN/legacy_3b"
python w5_reaggregate.py results/lcc_eval_7b/per_item.csv "$RUN/legacy_7b"
```

**接回主程序时**，在 `w5_lcc_eval.py` 导入 `from w5_reaggregate import score_summary`。在 `aggregate_rows()` 的 `out.append({...})` 中删掉旧 `mean_ppl`，把 `mean_nll`、`mean_token_acc`、`tf_exact_rate` 替换成 `**score_summary(rs)`，保留原有生成指标和选择成本。只有当整组都有 NLL 时才调用这个函数。纯 `generate` 模式保留 `n`，其余 NLL 类字段填 `None`。删除重复字段，避免后面的旧键覆盖新值。旧 `paired_nll()` 可保留作为快捷输出，把 `p_mcnemar` 改名为 `p_sign_raw`。新运行后仍可用上面的脚本生成完整的两两比较。

### 1.3 复算验收值

对照 [3B 逐题记录](https://github.com/ruaruascandy/efficient_attention_for_long_context_code/blob/088a986/week5/results/lcc_eval_3b/per_item.csv) 与 [7B 逐题记录](https://github.com/ruaruascandy/efficient_attention_for_long_context_code/blob/088a986/week5/results/lcc_eval_7b/per_item.csv)。以下四行都是 `b128`、`fwd_first4`，每行 30 条，共 404 个目标 token。保留 `index=2417`。

| 模型 | 方法 | mean_nll | 旧 PPL | macro_ppl | corpus_ppl |
|---|---|---:|---:|---:|---:|
| 3B | distance | 1.7379 | 42.97 | 5.69 | 5.56 |
| 3B | learned | 1.8811 | 33.79 | 6.56 | 6.41 |
| 7B | distance | 1.6433 | 25.66 | 5.17 | 4.95 |
| 7B | learned | 1.8173 | 29.11 | 6.16 | 5.80 |

旧表应得到 `all=30`、`remote=27`、`noncopy_code=24`、`copy=3`、`docstring=3`。脚本按标签字母顺序排列 A/B，`delta < 0` 表示 A 更好。若两列方向相反，交换胜负并给差值取反，p 值不变。

- 3B 全部 30 条，`distance|b128|fwd_first4` 对比 `baseline:local_global=64:first:4`，应为 24 胜 6 负，平均 NLL 差约 −0.4106，双侧符号检验 p≈0.00143。
- 固定 `distance|b128`，在 24 条非复制代码上比较有无 first4，3B 加 first4 后 22 胜 2 负，7B 为 24 胜 0 负。这个结果来自旧可见规则，修正后应重新验证。
- 这些数值仅用于检查复算实现。预先指定主要比较，其他结果作为探索性分析。多组检验若要同时作显著性声明，按预先定义的比较族做 Holm 校正。只有 3 条的子集只作描述。


<a id="two-hop"></a>

## 2. 修正两跳生成器和对应评估

### 2.1 为什么必须重新生成

原题有两条远端定义 `a = d`、`b = a + p`。本地查询 A 返回 `b + q`，查询 B 返回 `b - r`。仅当 **B 且 p 等于 r** 时，答案等于起始值 `d`。此时复制 `d` 也能同时通过原来的两道 twin。不要因为 `p == r` 把同一程序的 A 题也删掉。

旧结果可以按 `(source_file, id)` 将 `per_item.csv` 与相应的 `hard_test.jsonl` 对齐。`id` 在 n/d 两套数据中重复，必须保留来源。对照旧数据时用 `variant == "B" and values[1] == values[3]` 标记抵消，并断言它与 `answer == d_value` 一致。每种命名下应得到 102 道抵消题、258 道其余题。

| 去掉抵消题后，每格分母 258 | 3B n | 3B d | 7B n | 7B d |
|---|---:|---:|---:|---:|
| Full 答对 | 9 | 15 | 22 | 5 |
| Cone + first4 答对 | 8 | 19 | 20 | 9 |

这解释了为什么原来的总体优势不能作为两跳组合能力的证据。只对旧数据过滤也有局限。旧 `p,r` 都只取 1、2，若固定 `p != r`，本地 `r` 就能唯一推断 `p = 3-r`。因此过滤后的数字只用于诊断。

### 2.2 修改 `w5_hard.py`

建议保留旧生成入口，先复制为 `w5_hard_v2.py`。以下内容改新文件。原函数位置见 [make_values](https://github.com/ruaruascandy/efficient_attention_for_long_context_code/blob/088a986/week5/w5_hard.py#L46-L51) 和 [build_base](https://github.com/ruaruascandy/efficient_attention_for_long_context_code/blob/088a986/week5/w5_hard.py#L150-L186)。

**设计。** 每个基础程序固定变量名、填充、距离、`q` 和 `r`，生成 2 个 `d` × 2 个 `p` × 2 个查询，共 8 条。`r` 有三个可能值，排除相等后仍有两个合法 `p`，且两者都实际出现。`d` 在 2–4，`p,r` 在 1–3，`q` 在 1–2，因此 A 最大为 9，B 最小为 0。新题仍有数字分布偏差，应报告各分支的答案直方图和简单猜测基线。

**第一处**，替换 `make_values()` 及 `build_base()`。保留原文件中间的 `assemble()`、`gold_gap()`、`fit_gap()` 等函数。在 `assemble()` 的返回字典中新增 `"digit_p": [b_start + len(nd_b_line.encode()) - 2, b_start + len(nd_b_line.encode()) - 1],`。这个偏移假定 B 行以一位数字和换行符结尾，下一步会验证。

```python
def make_values(rng):
    d0 = rng.randint(3, 4)
    q = rng.randint(1, 2)
    r = rng.randint(1, 3)
    ps = [p for p in (1, 2, 3) if p != r]
    rng.shuffle(ps)
    return d0, d0 - 1, tuple(ps), q, r

def build_base(seed, distance, tok, filler_prefix="n", no_fillers=False):
    salt = random.Random(f"w5h-names-{seed}").randint(0, 999)
    rng = random.Random(f"w5h-v2-values-{seed}")
    d0, d1, ps, q, r = make_values(rng)
    prefix_n = rng.randint(1, 20)
    gap1_n = rng.randint(1, 20)
    if no_fillers:
        prefix_n = gap1_n = gap2_n = 0
    else:
        gap2_n = fit_gap(tok, seed, salt, (d0, ps[0], q, r),
                         prefix_n, gap1_n, distance, filler_prefix)[0]
    layout = "clean" if no_fillers else filler_prefix
    bid = f"w5v2_{layout}_{distance}_{seed}"
    instances = []
    for twin, d in enumerate((d0, d1)):
        for slot, p in enumerate(ps):
            for v in ("A", "B"):
                code, sp = assemble(seed, salt, (d, p, q, r), prefix_n,
                                    gap1_n, gap2_n, v, filler_prefix)
                answer = d + p + (q if v == "A" else -r)
                instances.append(dict(
                    id=f"{bid}_q{v}_p{slot}_t{twin}",
                    base_program_id=bid, paired_layout_id=f"{distance}_{seed}",
                    pair_id=f"{bid}_q{v}_p{slot}",
                    pair_p_id=f"{bid}_q{v}_t{twin}",
                    query_pair_id=f"{bid}_p{slot}_t{twin}",
                    twin=twin, p_slot=slot, variant=v, seed=seed, salt=salt,
                    d_value=d, p_value=p, q_value=q, r_value=r,
                    values=[d0, p, q, r, d1], layout=layout,
                    distance_target=distance,
                    distance_tokens=gold_gap(tok, code, sp["b"]),
                    far_evidence_tokens=gold_gap(tok, code, sp["a"]),
                    prefix_lines=prefix_n, gap1_lines=gap1_n, gap2_lines=gap2_n,
                    code=code, target="result", answer=answer,
                    byte_length=len(code.encode()), family="hard_chain2_v2",
                    hops=2, split=None,
                    gold_static_spans=[sp["a"], sp["b"]],
                    evidence_spans=[sp[k] for k in ("a","b","chain_a","chain_b")],
                    mutated_span=sp["digit_a"], mutated_p_span=sp["digit_p"]))
    return dict(base_program_id=bid, seed=seed, salt=salt,
                distance_target=distance, p_values=list(ps), instances=instances)
```

**第二处**，接入新选项并确保不会覆盖原始文件。

1. `generate_rows()` 签名末尾增加 `no_fillers: bool = False`。原来调用 `build_base(...)` 的地方同时传入 `no_fillers=no_fillers`。保留原有按基础程序划分 train/test 的逻辑。
2. `main()` 的 `parse_args()` 之前加 `ap.add_argument("--no-fillers", action="store_true")`。把 `--out` 改为 `type=Path, required=True`，`generate_rows(...)` 调用增加 `no_fillers=a.no_fillers`。
3. 原有 `a.out.mkdir(...)` 使用 `exist_ok=False`，目录必须是新的。更新 `manifest.json`，写明 `generator=w5_hard_v2.py`、`design=2d_x_2p_x_2queries`、`no_fillers`、随机种子规则和每个 split 的计数。无干扰版本的 `distance_target` 只用于匹配原程序，分析时统一标为 `clean`，不要解释为实际相隔 4051 tokens。
4. 保留 `validate()` 的解释器验标、长度和 split 互斥检查。在其末尾调用下面新增的 `validate_axes(rows)`。函数定义放在 `main()` 前。

```python
def validate_axes(rows):
    from collections import defaultdict
    assert len({x["id"] for x in rows}) == len(rows)
    bases = defaultdict(list)
    for x in rows:
        bases[x["base_program_id"]].append(x)
        assert x["p_value"] != x["r_value"]
        assert 0 <= x["answer"] <= 9 and x["answer"] != x["d_value"]
    for bid, a in bases.items():
        combos = {(x["twin"], x["p_slot"], x["variant"]) for x in a}
        assert len(a) == len(combos) == 8, bid
        assert len({x["split"] for x in a}) == 1
        assert len({(x["q_value"], x["r_value"]) for x in a}) == 1
        for key, field, span in [
                ("pair_id", "d_value", "mutated_span"),
                ("pair_p_id", "p_value", "mutated_p_span")]:
            pairs = defaultdict(list)
            for x in a:
                pairs[x[key]].append(x)
            assert len(pairs) == 4
            for pair in pairs.values():
                assert len(pair) == 2
                x, y = pair
                u, v = x["code"].encode(), y["code"].encode()
                s, e = x[span]
                assert x[span] == y[span] and e == s + 1
                assert u[:s] == v[:s] and u[e:] == v[e:]
                assert u[s:e] == str(x[field]).encode()
                assert v[s:e] == str(y[field]).encode()
                assert x["answer"] - y["answer"] == x[field] - y[field] != 0
        queries = defaultdict(list)
        for x in a:
            queries[x["query_pair_id"]].append(x)
        assert len(queries) == 4
        for pair in queries.values():
            x, y = sorted(pair, key=lambda z: z["variant"])
            assert (x["variant"], y["variant"]) == ("A", "B")
            assert x["code"].splitlines()[:-1] == y["code"].splitlines()[:-1]
            assert x["answer"] - y["answer"] == x["q_value"] + x["r_value"]
```

使用普通 `python` 执行验证，`python -O` 会跳过 `assert`。这套改动针对数值抵消和“只读一个变量”的捷径。A/B 仍共用远端定义，不能据此声称模型已经学会按查询选择不同证据组。

### 2.3 修改 `w5_cross_eval.py`

在 [构造 per_item 的位置](https://github.com/ruaruascandy/efficient_attention_for_long_context_code/blob/088a986/week5/w5_cross_eval.py#L214-L229) 加上下面的字典展开，旧任务用空值兼容。`row_group()` 在现有判断前对 `layout == "clean"` 返回 `"clean"`。

```python
# 放入 per_item.append({ ... }) 的字典内部
**{k: row.get(k, "") for k in (
    "base_program_id", "paired_layout_id", "pair_p_id", "query_pair_id",
    "layout", "d_value", "p_value", "q_value", "r_value", "p_slot",
    "distance_tokens", "far_evidence_tokens")},
```

原 `aggregate()` 只计算 `pair_id`。保留它作为 `d` 轴；新增 `p` 轴和查询轴统计。下面函数对每个 `(source_file, mode, group)` 内完整的 v2 记录分别调用，把返回值并入该组汇总。若要拆 A/B，再对各分支单独计算 d、p 两轴，查询轴只在包含 A/B 的完整组上算。

```python
def axis_stats(rows, key, prefix):
    from collections import defaultdict
    pairs = defaultdict(list)
    for row in rows:
        if not row.get(key):
            raise ValueError(f"missing {key}")
        pairs[row["source_file"], row[key]].append(row)
    if not pairs or any(len(v) != 2 for v in pairs.values()):
        raise ValueError(f"incomplete {key} pairs")
    both = shift = 0
    for a, b in pairs.values():
        both += int(a["correct"]) * int(b["correct"])
        shift += (int(a["pred"]) - int(b["pred"]) ==
                  int(a["gold"]) - int(b["gold"]))
    n = len(pairs)
    return {prefix + "_pairs": n, prefix + "_both_acc": both / n,
            prefix + "_shift_acc": shift / n}
```

- 分别调用 `axis_stats(rs, "pair_id", "d")`、`axis_stats(rs, "pair_p_id", "p")`、`axis_stats(rs, "query_pair_id", "query")`。写 CSV 时使用所有记录字段的并集，或给旧任务补齐空列。
- `both_acc` 要求同一对都正确。`shift_acc` 只表示预测差值随输入正确变化。若模型永远比正确答案小 1，后者仍能达到 100%。优先看前者，并补报 8 条全对的基础程序比例。
- 主要比较以 `base_program_id` 为配对单位。每个基础程序先计算两种掩码在 8 条上的平均正确率差，再对这些差做配对置换或按程序重采样的 95% bootstrap 区间。比较 n/d 时按 `paired_layout_id` 对齐，三个距离分层抽样。旧逐题 McNemar 仅供诊断。不得把同一个程序衍生的 8 条当成互相独立的 8 次实验。
- `--per-distance 60 --train-frac 0.5` 和 3 档距离，单种命名测试集有 90 个基础程序、720 条、每轴 360 对。每档 240 条。报告实际完成数和跳过原因。中途缺行应修正后再统计，避免悄悄丢掉不完整配对。


<a id="visibility"></a>

## 3. 修正 2c，统一候选范围与局部可见范围

### 3.1 采用固定的补全前缀

现有 [候选排除](https://github.com/ruaruascandy/efficient_attention_for_long_context_code/blob/088a986/week5/w5_candidates.py#L66-L85) 按整行累计。原 [滑窗](https://github.com/ruaruascandy/efficient_attention_for_long_context_code/blob/088a986/week3/w3_core.py#L136-L150) 按实际位置滚动。`w5_model.token_nll()` 从 `ctx_len - 1` 开始读 logits。预测第 `k` 个目标 token 时，64 宽滑窗直接可见的原上下文只剩 `max(0, 65-k)` 个，不含 first4 和另选证据。因此旧数据最后一步是 37–58 个。这里说的是单层直接可见性，未排除多层间接传递。

**建议实现。** 令 `C = len(ctx_ids)`、`W = 64`、`cut = max(0, C-W)`。补全前保留原始因果滑窗。从预测第一个目标的位置 `C-1` 起，每次保证可读 `[cut,C)`，以及此前已出现的目标 token。主对照和所有选择器共用同一策略。保留原始滚动窗口作为单独基线。

| 区域，左闭右开 | 处理规则 |
|---|---|
| `[0,4)` | 在全部配对方法里都预留，只有 first4 条件添加额外全局边；原滑窗本来就能读到的位置不屏蔽 |
| `[4,cut)` | 允许选择的远端位置。按实际位置并集计费 |
| `[cut,C)` | 固定可见的局部代码，远端选择不再计费 |
| `[C,n)` | 目标区域，因果可见，不参与选证、随机采样或窗口定宽 |

以 `C=100`、`W=64` 为例，局部区为 36–99。一行占 33–38 时，只允许选择 33、34、35，成本为 3。位置 36、37、38 已有局部可见性。不要把整行排除，也不要把整行重复计费。禁止用真实 `len(tgt_ids)` 决定推理时窗口大小。

### 3.2 改 `w5_candidates.py` 的 `prepare_context()`

给函数增加可选关键字 `remote_positions=None`。在 `lines = context.splitlines()` 后替换原来的 `local = ...`，后面的 `tnames`、特征和候选排序沿用原逻辑。这样旧训练和其他入口仍可复现。`local` 在新路径中代表“没有可收费位置的行”，包含空行和仅在开头的行，勿把它当作真实局部 token 数。

```python
if remote_positions is None:
    local = set(C.local_window(tok, lines, local_tokens))
else:
    if len(remote_positions) != len(lines):
        raise ValueError("line/token mapping mismatch")
    local = {i for i, positions in enumerate(remote_positions) if not positions}
```

在 `w5_lcc_eval.py` 加入下面的函数。`line_token_positions()` 已从 `w5_common` 导入。使用完整上下文的一次编码，不能逐行重新编码来计费。

```python
def remote_map(tok, context, ctx_len, width):
    cut = max(0, ctx_len - width)
    positions = line_token_positions(tok, context)
    return [[t for t in line if 4 <= t < cut] for line in positions]
```

同步更新 [`w5_lcc_eval.py` 的两处调用](https://github.com/ruaruascandy/efficient_attention_for_long_context_code/blob/088a986/week5/w5_lcc_eval.py#L205-L274)。

1. 在 `split_target()` 和原有空值、边界、长度检查通过后，计算 `remote = remote_map(tok, r["context"], len(ctx_ids), a.window)`。删除之前用 `C.local_window` 判断 `remote_evidence` 的语句。把人工证据的一基行号转成零基，按 `remote[i]` 非空判断新远端证据。对缺标注和越界行号显式报错或标为缺失，不要当成无证据。原始分组可另存为 `has_remote_evidence_v1`。保留 `r["evidence_lines"]`、`r["copyable"]` 和 `r["has_remote_evidence"]` 三个字段。
2. 把 `remote` 随 `rows.append((r, ctx_ids, tgt_ids, remote))` 带进推理循环，解包处也加上 `remote`。调用 `W5C.prepare_context(tok, r["context"], a.window, remote_positions=remote)`。把 `remote` 传给 `selected_condition_rows()`，替换原先未裁剪的 `line_positions`。`--window` 和 `--local-tokens` 均设为 64，若不相等则在 v2 入口报错。
3. 旧 `select_by_token_positions()` 在 `new_tokens = ...` 后加 `if not new_tokens: continue`，防止把空行算作选中证据。新增 `n_local_tokens=min(C,W)`、`n_eligible_lines=sum(bool(x) for x in remote)`，不要把 `len(prep["local_lines"])` 当作真实覆盖范围。
4. 首轮可固定使用旧 `lcc_ranker_w5.json`，记录 `ranker_version` 和候选规则已改变。若要重新拟合，在 `w5_rank_data.py` 同步传入相同位置映射和预算规则，仅用原 train/validation 训练与选择参数。不要在这 30 条人工样本上拟合。

### 3.3 改 `w5_masks.py` 与推理入口

将下列函数放在 `w5_masks.py`。它在已有布尔掩码上原地补边。`True` 表示可以读取。调用端传入独立新建的 mask，避免不同条件之间污染。

```python
def pin_context(mask, ctx_len, width=64):
    n = mask.shape[0]
    if not (1 <= ctx_len <= n and width > 0 and mask.shape == (n, n)):
        raise ValueError("invalid causal mask / context boundary")
    start = max(0, ctx_len - width)
    mask[ctx_len - 1:, start:ctx_len] = True
    return mask
```

将 v2 副本里的旧 `mask_for_condition` 的逻辑封装为 `_base_mask_for_condition`，保留其原参数。外层替换为以下实现。每个条件用 `pin` 明确标识是否固定前缀。

```python
def mask_for_condition(cond, n, device, window, ctx_len):
    m = _base_mask_for_condition(cond, n, device, window)
    if cond.get("pin", False):
        W5M.pin_context(m, ctx_len, window)
    return m
```

- teacher forcing 调用改为 `mask_for_condition(cond, n, device, a.window, len(ctx_ids))`。
- `generate_line()` 内改为 `lambda n: mask_for_condition(cond, n, device, window, len(ctx_ids))`。固定值是解码前的上下文长度，`n` 才随生成增长。
- 当前目标长度最高 28，旧 64 窗口足以容纳所有已生成前缀。更长目标若需要读取全部历史，请单独定义并报告该规则，不能把未来 token 放进来。
- 在建掩码后记录 `connections=int(mask.sum().item())`、`readout_connections=int(mask[C-1:n-1].sum().item())`，其中 `C=len(ctx_ids)`。后者覆盖恰好 `n-C` 个预测位置，不含最后一个未使用的 logits。布尔连接数不能直接当作 GPU 加速倍数。

<a id="baselines"></a>

## 4. 修正 2b，接入对照实验

### 4.1 分开比较原始滑窗与固定前缀

用下表替换 `w5_lcc_eval.py` 第 254–272 行硬编码的条件列表。下表是本指南建议的默认配置。`B` 是远端预算上限；`K` 是该条样本的 `distance` 在预算 B 下实际选中的唯一 token 数。原始 b128 的 K 为 109–128，均值约 126.17。

| 条件 | 数量 | `pin` | 作用 |
|---|---:|---|---|
| `full` | 1 | 否 | 全注意力参照 |
| `window=W`、`local_global=W:first:4`，W 为 64、128、192 | 6 | 否 | 常规连续滚动窗口，以 128、192 对照名义预算 |
| `pinned64`、`pinned64_first4` | 2 | 是 | 固定补全前缀，零远端预算 |
| `distance`、`lexical_v2`、`learned` × 两个 B × 有无 first4 | 12 | 是 | 选择器与 first4 配对 |
| `recent_match` × 两个 B | 2 | 是 | 在最近的 K 个连续远端位置上加相同 forward 边和 first4 |
| `random_match` × 两个 B × 三个种子 | 6 | 是 | 随机选 K 个位置，固定 first4 |
| `oracle_lines` × 两个 B | 2 | 是 | 只用人工标注远端行和 first4，作为诊断参照 |

共 31 个条件。普通 128/192 滑窗改变所有行的局部宽度，不保证总连接数与稀疏掩码相等。**主要近邻对照是 `recent_match`**，它与 Distance 共用局部策略、K、first4 和 forward 规则；两者仍可能因证据位置不同而有不同的全序列连接数。若论文主张 Learned 的等预算收益，为 Learned 按其自己的 K 另建匹配对照。

### 4.2 可直接接入的条件构造函数

加入 `w5_lcc_eval.py`。以下函数适用于上表的默认配置，`r["evidence_lines"]` 应保持原来的一基整数列表。它复用 `selected_condition_rows`、`W5C.select_by_token_positions` 和现有 `_base_mask_for_condition` 对 baseline / 非 baseline 的分支。

```python
def conditions_v2(prep, remote, ctx_len, r, ranker, methods, budgets,
                  variants, width=64, seeds=(11, 29, 47)):
    import random
    if width != 64 or "distance" not in methods or "fwd_first4" not in variants:
        raise ValueError("v2 requires width=64, distance and fwd_first4")
    if r.get("evidence_lines") is None:
        raise ValueError("missing reviewed evidence")
    conds = []
    def baseline(spec):
        conds.append(dict(condition="baseline", spec=spec, method="baseline",
                          budget=None, variant="", selected_lines=[],
                          selected_cost=0, selected_tokens=[], mask_label=spec,
                          pin=False))
    def extra(name, budget, tokens, lines=(), sink=True):
        ts = sorted(set(tokens))
        conds.append(dict(condition="selected", method=name, budget=budget,
                          variant="fwd_first4" if sink else "fwd",
                          selected_lines=list(lines), selected_cost=len(ts),
                          selected_tokens=ts, mask_label=name, pin=True))
    baseline("full")
    for w in (64, 128, 192):
        baseline(f"window={w}")
        baseline(f"local_global={w}:first:4")
    extra("pinned64", 0, [], sink=False)
    extra("pinned64_first4", 0, [])
    selected = selected_condition_rows(prep, remote, ranker, methods,
                                       budgets, variants)
    for c in selected:
        c["pin"] = True
    conds.extend(selected)
    pool = list(range(4, max(0, ctx_len - width)))
    allowed = set(pool)
    gold = sorted({int(j)-1 for j in r["evidence_lines"]}, reverse=True)
    if any(i < 0 or i >= len(remote) for i in gold):
        raise ValueError("bad annotation line number")
    for b in budgets:
        ref = next(c for c in selected if c["method"] == "distance"
                   and c["budget"] == b and c["variant"] == "fwd_first4")
        k = ref["selected_cost"]
        if not 0 <= k <= min(b, len(pool)):
            raise ValueError("invalid matched cost")
        extra("recent_match", b, pool[-k:] if k else [])
        for seed in seeds:
            rng = random.Random(f"w5v2-{r['index']}-{b}-{seed}")
            extra(f"random_match_s{seed}", b, rng.sample(pool, k))
        chosen, tokens = W5C.select_by_token_positions(
            [i for i in gold if remote[i]], remote, b)
        extra("oracle_lines", b, tokens, [i+1 for i in chosen])
    for c in conds:
        ts = c["selected_tokens"]
        if not set(ts) <= allowed or len(set(ts)) != c["selected_cost"]:
            raise ValueError("invalid remote positions")
    return conds
```

在推理循环中调用 `conditions = conditions_v2(prep, remote, len(ctx_ids), r, ranker, methods, a.budgets, a.variants, a.window)`。该默认实现始终输出基线，在 v2 路径显式拒绝 `--no-baselines`；原 `--no-baselines` 行为留给旧入口。第 0 节复制的 `w5_lcc_eval_v2.py` 是下面命令使用的入口。

**需要一起修改的记录逻辑**

- 保留原 `condition_label` 拼接规则。上面两个固定局部对照的标签分别为 `pinned64|b0|fwd`、`pinned64_first4|b0|fwd_first4`。连续近邻的标签为 `recent_match|b128|fwd_first4`。随机种子已经写在 method 中，防止汇总混在一起。
- 不再给 128/192 的基线一律记录 `window=64`。从 `cond["spec"]` 解析对应宽度，Full 宽度留空。额外记录 `pin`、`selected_tokens` 或其哈希、`selected_cost`、`has_remote_evidence`、`connections` 和 `readout_connections`。
- 随机对照按每个样本先平均三个种子的 NLL，再与 Distance 做配对。不要将 30 条当成 90 条。直接复用原 `random_remote_mask(n,...)` 会按包含目标的总长取样；上面从 context 构建候选池，选完后同一次生成始终复用。
- `oracle_lines` 按“只选标注行，近到远，超预算跳过”实现。可绕开词法候选池，不得用真实目标内容优化顺序。无远端标注时保留空选择并标记。它是带人工信息的诊断参照，受标注质量、预算和模型能力限制，不能保证分数最高。
- 在 `metrics.json` 写入协议版本、数据与 ranker 哈希、模型路径、适配器、tokenizer、dtype、attention 后端、命令、随机种子、跳过原因。原有 `aggregate_rows()` 以四元组分组，每种条件须有唯一的 `(mask, method, budget, variant)`。若启用更多策略，加上 `pin` 或按 `condition_label` 分组。

### 4.3 事先确定主比较

| 研究问题 | 配对方式 | 可以支持的结论 |
|---|---|---|
| 远端行选择值得吗 | Distance + first4 对比同 K 的 Recent + first4 | 在该固定前缀策略下，位置选择有无收益 |
| 仅增大窗口能否做到 | Distance + first4 对比 128/192 的 Local Global | 与常规滑窗在相近名义预算下的效果差异 |
| first4 是否有用 | 同一方法、同一 B、同一组 selected_tokens，有无 first4 | 保留开头四个位置的净变化 |
| 学习排序是否胜过简单规则 | Learned 对比 Distance、Lexical v2，在相同 B 和 first4 下 | 该预算上限下的排序效果，另报实际成本 |
| 问题来自选证还是模型使用证据 | Oracle 对比真实选择器、Full | 判断优先排查候选召回还是模型利用能力 |

建议主表固定 24 条非复制代码和全部 30 条两种口径，避免修改窗口后重新筛选出有利样本。旧 `remote=27` 是旧规则下的结果；新远端子集按新规则重算，报告样本数和变化的 ID。


<a id="run"></a>

## 5. 测试和实验执行顺序

### 5.1 先在 CPU 上通过这些检查

[现有测试入口](https://github.com/ruaruascandy/efficient_attention_for_long_context_code/blob/088a986/week5/test_week5.py#L154-L201) 中，旧生成器断言 4 条。若保留旧文件，不改这条断言，另加 v2 测试。旧 `test_lcc_tokenization_and_selection_mask` 检查整行排除，只适用于旧入口。新测试检查位置集合。

将下列方法放入现有能访问 `self.tok` 的测试类。若直接改原文件，去掉导入名中的 `_v2`。

```python
    def test_v2_two_axes(self):
        import w5_hard_v2 as H
        for layout in ("n", "d"):
            bases, rows = H.generate_rows([450], 4, 0.5, self.tok,
                                          filler_prefix=layout)
            H.validate(rows, self.tok)
            self.assertEqual(len(rows), 32)
            self.assertEqual(len({x["pair_id"] for x in rows}), 16)
            self.assertEqual(len({x["pair_p_id"] for x in rows}), 16)
            self.assertEqual(sum(x["split"] == "test" for x in rows), 16)

    def test_v2_pin_and_budget(self):
        import torch
        import w5_masks as M
        import w5_candidates as C
        # C=100, W=64。最后一个上下文位置是 99。
        m = M.evidence_mask(128, 64, [8, 20], first4=True, device="cpu")
        M.pin_context(m, 100, 64)
        self.assertFalse(bool(torch.triu(m, diagonal=1).any()))
        for t in (99, 100, 126):
            self.assertTrue(bool(m[t, 36:100].all()))
            self.assertFalse(bool(m[t, 35]))
            self.assertTrue(bool(m[t, [0, 1, 2, 3, 8, 20]].all()))
        self.assertFalse(bool(m[98, 99]))
        selected, pos = C.select_by_token_positions([0, 1, 2],
                                                   [[33,34,35], [], [5]], 3)
        self.assertEqual(selected, [0])
        self.assertEqual(pos, [33,34,35])
```

再检查以下边界。特别是 `K=0` 时，Python 的 `pool[-0:]` 会取整个列表，需要像第 4 节那样显式返回空列表。

- [ ] 用一个跨越 `cut` 的长行验证 `remote_map`。原始行 token 集合减去局部区和预留区后，必须恰好等于可收费部分。选中位置不得超过预算。短上下文没有远端位置时，所有选择恰为零。
- [ ] 固定同一段 context，替换 gt 的内容和长度。所有实际选择器的 `selected_tokens` 和随机结果应一致。切换 first4 不得改变选证结果。
- [ ] 同一条件下，前缀长度分别为 `C`、`C+1` 和 `C+L` 时，短掩码应等于长掩码左上角对应区域。生成时不重选证据。`Full` 与无显式 mask 的输出按原实验浮点容差一致。
- [ ] 对同一 `paired_layout_id`，验证 n/d、无干扰与有干扰版本的 `d,p,q,r,variant,answer` 对齐。去掉填充会改变变量编号与距离，属于简化诊断。无干扰组只需生成一次。
- [ ] 检查实际 `distance_tokens` 与 `far_evidence_tokens`。无干扰组单列。非零距离按原 `fit_gap` 的容差检查；若超出，先报告具体 ID，不能按模型答对与否筛题。
- [ ] 同一条样本有 31 个唯一 `condition_label`。每一预算下最近连续和 3 个随机对照的 `selected_cost` 都等于 Distance 的实际 K。所有条件的目标长度一致。记录真实掩码的连接数。
- [ ] 给复算脚本输入一条重复记录、一条缺失记录和一次有平局的对比。前两者应报错，平局不进入符号检验的有效样本数。

### 5.2 生成 v2 数据

下列命令假定已按文档新建 `w5_hard_v2.py`、`w5_lcc_eval_v2.py`，并完成集成。`--no-fillers` 为本指南新增选项。先在同一终端确认 `RUN` 非空。

```bash
: "${RUN:?请先设置 RUN}" "${M3:?请先设置 M3}" "${M7:?请先设置 M7}"
python -m unittest -v test_week5
python -m py_compile w5_hard_v2.py w5_cross_eval.py w5_lcc_eval_v2.py \
  w5_candidates.py w5_masks.py w5_reaggregate.py

for name in n d; do
  python w5_hard_v2.py --distances 450 1646 4051 --per-distance 60 \
    --train-frac 0.5 --filler-prefix "$name" --out "$RUN/hard_$name" || break
done
python w5_hard_v2.py --distances 450 1646 4051 --per-distance 60 \
  --train-frac 0.5 --filler-prefix n --no-fillers --out "$RUN/hard_clean"

wc -l "$RUN"/hard_*/hard_test.jsonl
```

每个测试文件应为 720 条。`hard_train.jsonl` 暂作开发和运行检查，不进行参数训练。`--limit 8` 只能确认程序跑通，不能估计总体准确率。

### 5.3 先跑无干扰 Full，再决定是否投入长距离实验

```bash
for size in 3b 7b; do
  model="$M3"
  if [ "$size" = 7b ]; then model="$M7"; fi
  python w5_cross_eval.py --model "$model" --tokenizer ../week3/_ref/tokenizer \
    --style completion --dtype bfloat16 --attn sdpa --masks full \
    --data "$RUN/hard_clean/hard_train.jsonl" \
    --out "$RUN/check_clean_$size" || break
done
```

**决定下一步。** 先看 Full 的 A/B 分支、d 轴和 p 轴双题正确率。增加“总猜开发集最常见数字”“复制 d”“输出 b”的诊断基线。后两项可使用生成器真值，只用于检查捷径。高于均匀猜测的 10% 本身不足以确认组合能力。

- 如果无干扰 Full 仍普遍答错，先核对 `print(result)` 读出位置、单数字 token、变量名和分支位置。可在开发集额外比较 `--style chat`，并检查能否单独算对 `b`。选择方案后冻结提示词，测试集不用于挑选提示词。
- 如果干净样本在两轴都能稳定答对，再执行下一段长上下文对照。若只有一个模型通过，也能保留另一个模型作能力边界分析，但不要把它的低分当成注意力机制失效的证据。
- 若正式报告无干扰与长距离的同题差异，把上一段改为 `hard_clean/hard_test.jsonl`，输出到新的 `clean_test_3b` / `clean_test_7b` 目录。不要把开发集的 clean 分数与测试集的长上下文分数配对。

```bash
masks='full,window=64,local_global=64:first:4,analyzer_fwd=64,analyzer_fwd_first4=64,cone_fwd=64,cone_fwd_first4=64,gold_fwd_first4=64'
for size in 3b 7b; do
  model="$M3"
  if [ "$size" = 7b ]; then model="$M7"; fi
  for name in n d; do
    python w5_cross_eval.py --model "$model" --tokenizer ../week3/_ref/tokenizer \
      --style completion --dtype bfloat16 --attn sdpa --masks "$masks" \
      --data "$RUN/hard_$name/hard_test.jsonl" \
      --out "$RUN/cross_${name}_$size" || break 2
  done
done
```

每种模型和命名应有 720 × 8 = 5,760 条逐题记录。比较 `cone_fwd_first4` 与 `gold_fwd_first4` 的位置和预测；若位置相同，应标记成一致性检查，不能把二者当成两次独立成功。

### 5.4 复跑 LCC

先在实验室检查 `sample.jsonl`。本次提交可查到 [索引和 SHA-256 清单](https://github.com/ruaruascandy/efficient_attention_for_long_context_code/blob/088a986/week4/manifests/lcc/LCC_Sample_Manifest.json)，仓库该路径下未包含原始样本文件。若实验室副本丢失，用 Week 4 的 `lcc_sample.py` 和原 manifest 恢复原 30 条，核对索引及内容哈希；不要换成重新随机抽取的 30 条。旧 CSV 复算无需原始样本。

```bash
sample=../week4/results/lcc_sample_30/sample.jsonl
ann=../week4/annotations/lcc/LCC_Sample_Verification_ZH.csv
ranker=results/lcc_ranker_w5.json
ls -lh "$sample" "$ann" "$ranker" "$M3/config.json" "$M7/config.json"
wc -l "$sample"
```

文件齐全后，先用 `186` 和 `2417` 做小样本检查。该命令只跑 3B、2 条、62 个条件记录，确认极端样本也不会触发数值异常。

```bash
lcc_args=(--sample "$sample" --annotations "$ann" --ranker "$ranker"
  --methods lexical_v2,distance,learned --budgets 64 128
  --variants fwd_first4 fwd --score nll --tokenizer bundled
  --window 64 --local-tokens 64 --dtype bfloat16 --attn sdpa)
python w5_lcc_eval_v2.py --model "$M3" "${lcc_args[@]}" \
  --indices 186 2417 --out "$RUN/lcc_smoke"
wc -l "$RUN/lcc_smoke/per_item.csv"
```

含表头应为 63 行。确认 31 个条件都存在且标签唯一后，再跑两种模型。

```bash
for size in 3b 7b; do
  model="$M3"
  if [ "$size" = 7b ]; then model="$M7"; fi
  out="$RUN/lcc_$size"
  python w5_lcc_eval_v2.py --model "$model" "${lcc_args[@]}" \
    --out "$out" || break
  python w5_reaggregate.py "$out/per_item.csv" "$out/reports" \
    --annotations "$ann" || break
  wc -l "$out/per_item.csv"
done
```

按默认配置，每个模型应有 30 × 31 = 930 条记录，含表头 931 行。`w5_reaggregate.py` 会按随机种子分别输出；若报告随机平均对照，先按 `(index, budget)` 平均三个种子的单题 NLL，再做配对。不能平均三个 p 值。

<a id="archive"></a>

## 6. 提交前核对

### 6.1 怎样排查最常见的异常

| 遇到的现象 | 优先检查 |
|---|---|
| 新两跳结果的 pairs 是零 | `pair_id` 是否同时包含分支、p_slot；若每个 ID 装了 4 条，旧聚合会跳过整组 |
| 3B 旧表 macro_ppl 仍是 42.97 | 是否还在平均 `teacher_ppl`；必须先平均 `teacher_nll` 再取指数 |
| 对照总数少于 31 | 检查随机种子是否在 method 中、是否仍在跑旧脚本、是否遗漏 learned |
| 同一条件下 teacher forcing 与逐步读出的前缀不一致 | 检查首次读取是否从 `C-1` 开始，随机池和局部区是否随目标增长而移动 |
| 30 条变成 29 条或更少 | 检查 `skipped`、实际 tokenizer、目标拼接边界、标注 ID 与长度限制；先报告原因再确定比较集 |
| 实际 K 小于预算 B | 整行装不下时可跳过。确认 `recent_match` 和 `random_match` 采用 K，不能用 B 填满 |

### 6.2 应保存的产物

| 归档内容 | 最低要求 |
|---|---|
| 旧结果复算 | 两个模型的 `summary_by_subset.csv`、`paired_nll.csv`；数值能通过第 1.3 节 |
| 新两跳结果 | 新数据 manifest、生成器版本、每条预测、两种变量及查询的配对统计、各距离和分支、程序级区间 |
| 新 LCC 结果 | 两种 PPL、NLL、token 准确率、子集 ID、实际 K、全序列与读出连接数、完整配对表 |
| 可复现性 | `git rev-parse HEAD`、是否有未提交改动、运行命令、模型版本、tokenizer、ranker、样本 SHA-256、依赖版本、随机种子、跳过样本及原因 |

**建议分三次提交。** 第一批只放复算代码和旧数据校验，第二批放生成器、掩码、对照和单测，第三批放新实验清单与结果。提交前用 `git status --short --ignored` 检查结果是否被忽略。只加入选定的脚本、清单和统计文件，不提交模型权重、凭据或原始第三方语料。

**结论边界。** 若修正后仅有 first4 的配对收益稳定，就报告这项收益。若 Distance 或 Learned 超过同 K 的近邻和随机对照，再讨论选证价值。若新两跳任务只在变化方向上改善，就报告对输入的敏感性，不能把它等同于最终计算正确。所有旧结果均可保留为提出这些修正的依据。


### 6.3 这份文档的验证范围

代码块已做 Python 语法或 Bash 语法检查。独立复算脚本用构造的 CSV 检查了 PPL 权重、平局、缺行和重复行。两跳的 8 条变体和 31 种条件用模拟输入检查，前缀掩码用布尔数组检查了因果性。文档中的旧实验验收值由原提交的逐题数据复算得到。尚未在完整仓库、真实 tokenizer 和实验室 GPU 上执行 v2 代码。运行第 5 节的检查后，再将新产生的数字用于汇报。
