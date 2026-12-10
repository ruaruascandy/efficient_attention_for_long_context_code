# Week 4 实验室运行手册（Linux）

本手册覆盖第 4 周全部可复现实验：环境 → 权重 → 自检 → 冻结基线 → 配对分析；
第 19 节是 O2 LoRA；随后是 analyzer_union、LCC 与四位置。前半部分（§1–§18）
只跑冻结模型，不训练。LoRA 需要额外的时间、显存和 adapter 输出目录。

预计总耗时 30–45 分钟（RTX 4000 Ada / 19.5 GB 级 GPU；更慢的卡按倍数估）。
显存峰值约 8–10 GB；磁盘约 10 GB（权重 6.2 GB + 数据/结果 1 GB + 环境）。

> 一句话版：
> ```bash
> git clone -b week4 https://github.com/ruaruascandy/efficient_attention_for_long_context_code.git
> cd efficient_attention_for_long_context_code/week4
> python3 -m venv ~/venvs/w4 && source ~/venvs/w4/bin/activate
> pip install -U pip && pip install torch==2.6.0 --index-url https://download.pytorch.org/whl/cu124
> pip install "transformers==4.57.1" "tokenizers==0.22.1" numpy huggingface_hub
> export MODEL=$HOME/models/Qwen2.5-Coder-3B-Instruct
> python -c "from huggingface_hub import snapshot_download; snapshot_download('Qwen/Qwen2.5-Coder-3B-Instruct', local_dir='$MODEL')"
> python ../week3/lab_check.py --model "$MODEL"
> bash run_w4.sh
> ```

---

## 0. 这次要产出什么

一张表：三个距离 × 五个模式，每格是

- `accuracy`（单实例准确率 + Wilson 区间）
- `pair accuracy`（两个 twin 都对，核心证据指标）
- `pred flip rate`（只改远端数字时预测翻转的比例）

五个模式：

| 模式 | 含义 | 说明 |
|---|---|---|
| `full` | 因果全注意力 | 理论上限 |
| `window=64` | 滑动窗口 64 | 每行最多 64 个 key |
| `local_global=64:first:4` | 窗口 + 前 4 token 全局 | Longformer 风格 |
| `block=4` | 固定 4 行分块、块对角 | 固定 SabreCoder 风格分块代理，真切断 |
| `gold_union=64` | 窗口 + 全部 gold token 全局 | **oracle，用标注，不可部署** |

判读要点：在 4051（超出 2,269-token 感受野）上，`window` / `local_global` /
`block` 的 twin 对预期为 0；450 和 1646 仍在感受野内，window/local_global 可能通过
多层传递信息，因此不预设为 0，按实验测量报告。O2 中 gold adapter 换成 window 在
4051 实测 0/60 对。旧文里“必须为 0”是实验前假设，不是数据审计结论。
真正有信息的是 `full` 与 `gold_union=64` 的差距：第 3 周在 4k 上 full 98%、
gold_union 18%，即"看得见但用不上"；新数据要重新量这个数。

---

## 1. 机器要求

- Linux（Ubuntu 20.04+ / Debian / RHEL 均可），bash
- GPU：≥ 9 GB 可用显存（3B bf16 权重约 6.2 GB + 激活）；24 GB 更稳
- Python 3.10–3.12（本仓库在 3.10/3.11/3.12/3.14 上都验证过 4D mask 透传）
- 磁盘：≥ 10 GB 可用
- 网络：能 `pip install`，能下载 HF 权重（或提前 scp 权重过去）

检查 GPU：

```bash
nvidia-smi            # NVIDIA
rocm-smi              # AMD
```

---

## 2. 拿到代码（三选一）

### A. 从 GitHub 克隆分支（推荐）

先在**你写代码的那台机器**上把分支推上去：

```bash
cd efficient_attention_for_long_context_code
git push -u origin week4
```

然后在实验室机器：

```bash
git clone -b week4 --depth 1 \
  https://github.com/ruaruascandy/efficient_attention_for_long_context_code.git
cd efficient_attention_for_long_context_code/week4
```

### B. 已有克隆，只切分支

```bash
cd efficient_attention_for_long_context_code
git fetch origin
git switch week4        # 或 git switch -c week4 origin/week4
git log --oneline -3
```

### C. 离线传包（不能连 GitHub 时）

在有仓库的机器上：

```bash
cd efficient_attention_for_long_context_code
python week4/make_bundle.py        # 生成 dist/week4_lab.tgz
scp dist/week4_lab.tgz user@lab:~/ 
```

实验室机器：

```bash
mkdir -p ~/code && tar xzf ~/week4_lab.tgz -C ~/code
cd ~/code/efficient_attention_for_long_context_code/week4
python w4_run.py --help
python -m unittest -v test_week4
```

离线包必须包含 `week2/selection/week2_mvp.py`（`w4_analyzer.py` 导入它）。打包脚本
已把它加入清单；解包后先跑上面的导入检查和单测。

---

## 3. Python 环境

```bash
python3 -m venv ~/venvs/w4
source ~/venvs/w4/bin/activate
python -m pip install -U pip wheel
```

安装 PyTorch（按机器的 CUDA / ROCm 版本二选一；第 3 周验证的是 cu124）：

```bash
# NVIDIA（CUDA 12.4 运行时）
pip install torch==2.6.0 --index-url https://download.pytorch.org/whl/cu124

# AMD ROCm
# pip install torch==2.6.0 --index-url https://download.pytorch.org/whl/rocm6.2

# 若集群已自带匹配的 torch，可直接复用，不必重装
```

再装其余依赖（必须锁 transformers 版本；4D mask 透传行为是版本相关的）：

```bash
pip install "transformers==4.57.1" "tokenizers==0.22.1" numpy huggingface_hub
```

验证：

```bash
python -c "import torch, transformers, tokenizers; print(torch.__version__, torch.cuda.is_available(), transformers.__version__, tokenizers.__version__)"
```

期望类似：

```
2.6.0+cu124 True 4.57.1 0.22.1
```

---

## 4. 模型权重

### 在线下载

```bash
export MODEL=$HOME/models/Qwen2.5-Coder-3B-Instruct
mkdir -p "$(dirname "$MODEL")"
# 国内网络可加： export HF_ENDPOINT=https://hf-mirror.com
python -c "from huggingface_hub import snapshot_download; snapshot_download('Qwen/Qwen2.5-Coder-3B-Instruct', local_dir='$MODEL')"
```

### 离线拷贝

从已有权重的机器：

```bash
rsync -av ~/models/Qwen2.5-Coder-3B-Instruct/ user@lab:~/models/Qwen2.5-Coder-3B-Instruct/
```

### 验证

```bash
ls -lh "$MODEL"/*.safetensors | head
du -sh "$MODEL"        # 约 6.2 GB
```

离线运行（集群无外网）时：

```bash
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
```

---

## 5. 目录检查

```bash
cd ~/code/efficient_attention_for_long_context_code/week4
ls data/                       # paired_train.jsonl paired_test.jsonl paired_all.jsonl manifest.json audit.json
ls ../week3/_ref/tokenizer/    # tokenizer.json 等（随 git 走，不需要联网）
ls ../week3/w3_core.py ../week3/w3_run.py
```

---

## 6. 第 0 步：环境与 mask 自检（约 2 分钟）

这是**决定性**的一步：它用一个 2 层随机 Qwen2 验证"4D bool 掩码真的被这个
transformers 版本透传给 SDPA"。

```bash
python ../week3/lab_check.py --model "$MODEL"
```

期望（关键两行）：

```
[PASS] 4D mask passthrough    full==no-mask, window changes logits
[PASS] weights                /home/you/models/Qwen2.5-Coder-3B-Instruct (6.2 GB)
```

如果 `4D mask passthrough` 是 FAIL：**不要跑实验**，先按第 14 节处理
（版本不对 / 这个版本重写了 mask）。显存不足的警告（WARN）可以继续。

---

## 7. 第 1 步：单元测试（约 1 分钟）

```bash
python -m unittest -v test_week4
```

期望 `Ran 19 tests ... OK`。覆盖：twin 只差一个数字、查询变体只差最后一行、
标签可执行核对、按基础程序切分、标识符符合证据 n…/填充 d… 方案、gold span 指向定义行、距离达标、
固定位置捷径不存在、掩码因果性/窗口预算/gold_union 超集/块切断、配对统计。

---

## 8. 第 2 步：数据审计（约 1 分钟）

仓库已经带了一份确定性生成的数据（180 个基础程序 / 720 实例 / 360 个 twin 对）。
直接审计即可：

```bash
python w4_audit.py --data data/paired_all.jsonl --out results/audit.json
```

期望输出：

```
instances=720 bases=180 pairs=360
splits: {'train': 360, 'test': 360} (bases {'train': 90, 'test': 90})
  distance   450: n= 240 gap 450-450 (median 450) code tokens 455-884
  distance  1646: n= 240 gap 1649-1649 (median 1649) code tokens 1654-2083
  distance  4051: n= 240 gap 4047-4047 (median 4047) code tokens 4052-4481
shortcuts: fixed-rule gold hits 0/720, first-4 gold hits 0/720, names n<6>/d<6> True, prefix n ok True, name salts 166, definition names 179
twins: token-length mismatches 0, variant token-length mismatches 0
PASS: all checks passed
```

- `fixed-rule gold hits 0/720`：第 3 周的"第一行 + 最后两行"捷径已失效；
- `first-4 gold hits 0/720`：`local_global=64:first:4` 的全局锚点不会意外暴露答案；
- `names n<6>/d<6> True`、`prefix n ok True`：主基线所有标识符都是 `n<3 位盐><3 位序号>`，填充行与证据行共用同一个递增计数器；盐来自 names 流、数值来自 values 流，名字不编码 seed/step/数值；
- `twin / variant token-length mismatches 0`：twin 对与两个查询变体的 token
  长度都严格相等，"可用块与预算不变"成立。

如果要重新生成数据（正常情况下**不需要**）：

```bash
python w4_pair.py --distances 450 1646 4051 --per-distance 60 --train-frac 0.5 --out data
```

同一条命令会逐字节复现同一份数据（tokenizer 随仓库分发）；要更大样本改
`--per-distance 100`（=300 个基础程序 / 1200 实例）。

---

## 9. 第 3 步：读出门禁 + 能力初检（约 2–4 分钟）

先在**新配对数据**上做两件事：确认模型能抄出可见的答案数字（leak），并看 full/pair 的初步成绩。

```bash
python w4_gate.py --model "$MODEL" --limit 16 --distances 450 --out results/gate4.json
```

期望（3B 量级）：

```
leak  n= 16 acc=1.000 ...        <- 关键：读口与 prompt 正常
full  n= 16 acc=...              <- 450 token 上的初始能力
pair  n=  8 both=...             <- 两个 twin 都对的比例（full 注意力）
gate_pass=True
```

- `leak` 必须 ≥ 0.8；不过就先修 prompt/readout，别往下跑。
- `full` 是能力参考：第 3 周的 3B 在同类 1 跳任务上接近 100%，本数据多一条诱饵链，
  预计低一些；若 `full` < 0.3，冻结基线会缺少天花板，先排查数据/模型再跑主实验。
- 小模型（0.5B/1.5B）做这个任务偏弱是正常的：本地用 1.5B 测试时 full 在 450 token
  约 0.44–0.63、pair 约 0.38；3B 才是目标。
- 若只想快速看 full，也可以直接：

```bash
python w4_run.py --model "$MODEL" --data-dir data --split paired_test \
    --distances 450 --modes full --limit 16 --no-reach --out results/quick_full
```

（第 3 周的 `w3_gate.py` 在 week1 数据上测 trivial/leak/real，仍然可用，但不是必需。）

### 可选：候选绑定诊断（约 2 分钟）

如果 `full` 的准确率偏低，先别改数据。用这个判断失败来自"候选绑定"还是"找定义"：

```bash
python w4_bind.py --model "$MODEL" --distances 450 1646 4051 --out results/bind_xy.json
```

它只把两个候选变量的名字改成 x/y（一半程序交换），定义、填充行、远端数字、
token 位置全都不动。读法：

- 改名后单题、双题全对明显上升，且"答成另一候选"下降 → **候选绑定**问题；
- 三项基本不变 → 是"在几百个同款填充名里找回定义"的问题（该改填充行命名）。

默认用 `paired_train`、450 token、每个距离 16 个基础程序（seed 42），不影响冻结基线；结果 JSON 里带 `by_distance` 分档汇总。

---

## 10. 第 4 步：冻结基线（主实验，15–25 分钟）

```bash
python w4_run.py --model "$MODEL" --data-dir data --split paired_test \
    --modes full,window=64,local_global=64:first:4,block=4,gold_union=64 \
    --out results/frozen_3b
```

规模：360 个测试实例 × 5 模式 = **1800 次前向**；最大序列约 4,400 token；
3B bf16 在 4000 Ada 级 GPU 上约 0.3–0.5 s/次 + 可达性分析，总计 15–25 分钟。

参数说明：

| 参数 | 作用 |
|---|---|
| `--split paired_test` | 只用测试切分（train 留给 O2 的 LoRA） |
| `--modes ...` | 五种模式；可加 `window=256` / `local_global=64:linestart:4` 做敏感性 |
| `--distances 450` | 只跑某个距离（集群时限不够时分块跑） |
| `--no-reach` | 跳过可达性分析，省约 10–20% 时间（但少 gold_visible/direct 指标） |
| `--limit N` | 只跑前 N 条，仅用于调试；**不要**用它跑配对分析 |
| `--dtype float16` | 显卡不支持 bf16 时用 |
| `--attn eager` | 需要看注意力权重时用（更慢） |

输出（`results/frozen_3b/`）：

| 文件 | 内容 |
|---|---|
| `per_item.csv` | 360×5 行，逐 (实例, 模式) 的预测、gold、连接数、gold 可见性、耗时 |
| `summary.csv` | 按 (距离, 模式) 和 (all, 模式) 汇总的 accuracy + Wilson |
| `meta.json` | 模型、模式、层数、设备、条数、总耗时、每条耗时 |

如果集群单次时限 < 30 分钟，按距离分三次跑：

```bash
for D in 450 1646 4051; do
  python w4_run.py --model "$MODEL" --data-dir data --split paired_test \
      --distances $D \
      --modes full,window=64,local_global=64:first:4,block=4,gold_union=64 \
      --out results/frozen_3b_d$D
  python w4_paired.py --per-item results/frozen_3b_d$D/per_item.csv
done
```

（分块跑的结果不能直接跨距离合并做 McNemar，但每个距离内部的配对检验是完整的。）

---

### n/d 对照（可选但推荐，约 10 分钟）

主基线跑完后，用同一套命令在 `data_fillers_d/` 上再跑一遍。它只有填充行前缀不同
（编号完全一致，d 换回 n 就逐字等于主基线数据）：

```bash
python w4_run.py --model "$MODEL" --data-dir data_fillers_d --split paired_test \
  --modes full,window=64,local_global=64:first:4,block=4,gold_union=64 \
  --out results/frozen_3b_fillersd
python w4_compare.py --base results/frozen_3b/per_item.csv \
  --contrast results/frozen_3b_fillersd/per_item.csv --out results/compare_nd
```

`compare_summary.csv` 给出每个模式/距离的 base acc、contrast acc、双题全对和配对
McNemar。这个对照回答"把填充行标出来，远端定义是否更容易定位"；x/y 对照
（`w4_bind.py`）回答"把两个候选区分开有没有帮助"。两者都与主基线比较，彼此不比较。

## 11. 第 5 步：配对分析（10 秒）

```bash
python w4_paired.py --per-item results/frozen_3b/per_item.csv --out results/frozen_3b
```

输出：

| 文件 | 内容 |
|---|---|
| `pair_summary.csv` | 每个 (模式, 距离) 的 accuracy / pair accuracy / flip rate / same rate |
| `mcnemar.csv` | 模式两两之间的配对精确 McNemar（同一批实例） |
| `pairs.csv` | 每个 twin 对的预测，用于挑典型案例 |
| `pair_meta.json` | 指标定义 |

读法：

1. **pair accuracy**（两个 twin 都对）是核心：看不到远端数字的模式必然为 0；
2. **full** 高、**gold_union=64** 低 → "可见但未用"，这正是第 3 周的结论在新数据上的复现；
3. **window / local_global / block** 的 pair accuracy 若 > 0，说明数据或 mask 有泄漏，先查；
4. `mcnemar.csv` 里 `full vs window`、`full vs gold_union` 是最该看的两行；
5. `pred flip rate` 应与 full 的 pair accuracy 同向（full 下应接近 1）。

---

## 12. 一键脚本

```bash
export MODEL=$HOME/models/Qwen2.5-Coder-3B-Instruct
TAG=paired_3b bash run_w4.sh
```

脚本依次跑：lab_check → 单元测试 → 数据（已存在则跳过）→ 审计 → 门禁 →
快速 full → 冻结基线 → 配对分析 → 屏幕汇总。日志在 `results/$TAG/*.log`。

可调环境变量：`PY`、`TAG`、`PER_DISTANCE`、`TRAIN_FRAC`、`DISTANCES`、`MODES`、
`SKIP_GATE=1`、`NO_REACH=1`。

---

## 13. 预期结果长什么样（用于判断"跑对了没有"）

| 距离 | full acc（预期） | window acc（预期） | gold_union acc（预期） | pair accuracy |
|---|---|---|---|---|
| 450 | 高（≥0.85） | 接近 0.1（随机） | 可能恢复正常 | window/local_global/block = 0 |
| 1646 | 高（≥0.8） | 接近随机 | 下降 | 同上 |
| 4051 | 仍较高（第 3 周 full 98%） | 0–0.1 | 明显下降（第 3 周 18%） | 同上 |

注意：这些是**第 3 周同类任务**的经验值，新数据是 1 跳、带一个诱饵链，数字可能
略有不同。真正要回答的是：

- `full` 与 `gold_union=64` 的差距有多大 → "post-hoc mask 是否够用"；
- 这个差距随距离怎么变 → 训练时适配（LoRA）需要把哪一段救回来；
- twin 翻转率在 full 下是否接近 1 → 模型是否真的读了远端数字。

如果 `full` 本身 < 0.5：先别解释 mask，检查 gate/prompt/距离，必要时用
`--limit 20 --distances 450` 单独排查。

---

## 14. 排错表

| 症状 | 可能原因 | 处理 |
|---|---|---|
| `lab_check` 的 4D mask 检查 FAIL | transformers 版本不对（改了 mask 语义） | 锁定 `transformers==4.57.1`、`tokenizers==0.22.1` |
| `CUDA out of memory` | 3B bf16 约需 8–10 GB | 关掉其他进程；`--dtype float16`；确认单卡 |
| 下载权重失败 | 无外网 / 超时 | `HF_ENDPOINT=https://hf-mirror.com`；或 scp 权重 + `HF_HUB_OFFLINE=1` |
| `tokenizer.json` 找不到 | 没在仓库根目录 / 包不完整 | 确认 `week3/_ref/tokenizer/tokenizer.json` 存在 |
| 跑得比预期慢很多 | 每步耗时看 `per_item.csv` 的 `sec` 列 | 4k 程序 ~0.3–0.5 s 正常；`--no-reach` 可省约 15% |
| 配对分析提示跳过不完整对 | 用了 `--limit` | 去掉 `--limit` 重跑 |
| `block=4` 的准确率=0.1 且 pair=0 | 正常：它是真切断 | 不是 bug |
| `window=64` 的 pair accuracy > 0 | mask 没生效或 twin 泄漏 | 先看 `lab_check`，再跑 `w4_audit.py` |
| 结果和 README 的表对不上 | 权重/精度/距离档不同 | 对比 `meta.json` 的 model/dtype/distances |
| 权限错误 | 在只读目录跑 | 在仓库目录内运行；结果写到 `results/` |

---

## 15. 结果传回

```bash
cd ~/code/efficient_attention_for_long_context_code/week4
tar czf /tmp/week4_frozen_$(date +%Y%m%d).tgz \
  results/frozen_3b results/gate.json results/audit.json
scp /tmp/week4_frozen_*.tgz you@yourmachine:~/
```

`results/` 被 git 忽略（这是有意的：结果不随仓库走）；`data/` 已提交，不需要再传。

---

## 16. Slurm 模板（集群）

```bash
#!/bin/bash
#SBATCH --job-name=w4frozen
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=01:00:00
#SBATCH --output=w4frozen_%j.log
set -euo pipefail

module load python/3.11 cuda/12.4    # 按集群实际改
source ~/venvs/w4/bin/activate
cd ~/code/efficient_attention_for_long_context_code/week4
export MODEL=$HOME/models/Qwen2.5-Coder-3B-Instruct
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1

python ../week3/lab_check.py --model "$MODEL"
python -m unittest -v test_week4
python w4_run.py --model "$MODEL" --data-dir data --split paired_test \
    --modes full,window=64,local_global=64:first:4,block=4,gold_union=64 \
    --out results/frozen_3b
python w4_paired.py --per-item results/frozen_3b/per_item.csv
```

注意：`lab_check` 的 4D mask 功能测试需要在**有 GPU 的计算节点**上跑；
登录节点没有 GPU 时会退回 CPU（慢但结论仍有效，mask 透传与设备无关）。

---

## 17. 复现细节

- 数据种子：`seed = distance * 1_000_000 + i`，`i = 0..59`；每距离前 30 个为 train，
  后 30 个为 test（`--train-frac 0.5`）。
- 程序：1 跳；远端定义 `v = d`，两条链 `a = v + p`、`b = v - q`；查询变体
  `result = a` 或 `result = b`；twin 把 `d` 换成 `d-1`。
- 答案由 `week1/dataset.py` 的受限解释器重新计算，生成时做强断言。
- 名字：主基线统一为 `n` + 3 位随机盐 + 3 位序号，填充行与证据行**共用同一个递增计数器**；盐来自 names 流、数值来自 values 流（两个独立的 `random.Random`），名字不含数值信息。n/d 对照只把填充行首字符改成 `d`、编号不动，`--filler-prefix d` 生成到 `data_fillers_d/`；把 `d` 换回 `n` 后与主基线逐字相同（单测断言，覆盖全部实例）。随机字母名试过更差（1.5B 450 token 上 0/8），不采用。
- 距离：以 Qwen token 计的读出口到定义行首 token 的距离；生成时迭代校准到目标 ±2%。
- 环境参考（第 3 周验证）：torch 2.6.0+cu124、transformers 4.57.1、
  tokenizers 0.22.1、Qwen2.5-Coder-3B-Instruct、bfloat16、sdpa。

---

## 18. 这一版做了什么

做了：配对反事实数据（修掉两条捷径、按基础程序切分）、独立审计、五种可见性的
冻结基线、配对统计（pair accuracy / flip / McNemar）；O2 LoRA、analyzer_union、
LCC 真实代码证据选择和四位置等长测试见 §19 及后续小节。不要为了追求显著性顺手调
mask 参数；第 3 周已经证明那没有信息量。

---

## 19. 下一阶段：O2 的 LoRA 训练（在 GPU 上）

先做一次单样本更新自检（约 1 分钟），确认反向传播和 LoRA 权重真的变化：

```bash
python w4_lora.py --model "$MODEL" --smoke
```

预期最后两行 `PASS ...` 与 `max_weight_change > 0`。然后先跑 450 档（每档前 24 个
基础程序训练、后 6 个验证；paired_test 只做最终评估）：

```bash
python w4_lora.py --model "$MODEL" --mask gold_union --distances 450 \
  --epochs 5 --out results/lora_gu_450
```

确认 loss 下降、验证不崩，再扩展到三档（288 训练 / 72 验证）：

```bash
python w4_lora.py --model "$MODEL" --mask gold_union --distances 450 1646 4051 \
  --epochs 5 --grad-checkpoint --out results/lora_gu
python w4_lora.py --model "$MODEL" --mask window --distances 450 1646 4051 \
  --epochs 5 --grad-checkpoint --out results/lora_win
```

- 默认 LoRA r=8、q_proj/v_proj、lr=1e-4、梯度累计 4、最多 5 轮；每轮在验证集上
  记录单题与双题全对，按验证双题全对选轮次；
- 显存不够加 `--grad-checkpoint`；学习率可用 `--lr` 调整；
- 训练与评估使用同一个 mask（gold_union 或 window）；
- 输出：`per_item_test.csv`（mode 标签与冻结实验一致）、`val_history.csv`、
  `metrics.json`、`adapter/`。

评估与对照：

```bash
python w4_paired.py --per-item results/lora_gu/per_item_test.csv --out results/lora_gu
python w4_compare.py --base results/main_uniform_frozen_3b/per_item.csv \
  --contrast results/lora_gu/per_item_test.csv --modes gold_union=64 \
  --out results/compare_lora_gu
```

主表要回答：gold_union 下 LoRA 的双题全对 vs 冻结基线 7/180；以及 window 下 LoRA
vs 冻结 window 0/180、vs gold_union+LoRA。

### 训练后的必做对照（防止"结果太好"）

`w4_lora_eval.py` 可以在同一套评估路径下换 mask / 换 adapter，先跑这三个：

```bash
# 1) 冻结模型 + gold_union：应复现冻结基线（main, 450: 9/120 单题，1/60 双题）
python w4_lora_eval.py --model "$MODEL" --mask gold_union --distances 450 \
  --out results/eval_frozen_gu_450

# 2) 训练后的 adapter + window
#    450 档用 450 单训 adapter（已提交：eval_lora_win_450）
python w4_lora_eval.py --model "$MODEL" --adapter results/lora_gu_450/adapter \
  --mask window --distances 450 --out results/eval_lora_win_450
#    4051 严格切断用三档合训 adapter（已提交：eval_lora_win_4051，
#    其 metrics.json 记录的正是 results/lora_gu/adapter）
python w4_lora_eval.py --model "$MODEL" --adapter results/lora_gu/adapter \
  --mask window --distances 4051 --out results/eval_lora_win_4051
#    若想用 450 单训 adapter 跑 4051，写到不同目录，避免覆盖已有结果
python w4_lora_eval.py --model "$MODEL" --adapter results/lora_gu_450/adapter \
  --mask window --distances 4051 --out results/eval_lora_win_4051_450adapter

# 3) 标签打乱重训（同样的 450 档、同样的预算：5 轮）
python w4_lora.py --model "$MODEL" --mask gold_union --distances 450 \
  --epochs 5 --label-shuffle --out results/lora_gu_450_shuffled
python w4_lora_eval.py --model "$MODEL" --adapter results/lora_gu_450_shuffled/adapter \
  --mask gold_union --distances 450 --out results/eval_shuffled_450
```

**关于第 2 项的预期**：window=64 只是"每行最多 64 个 key"，但 36 层堆叠后的有效感受野是
1 + 36 × 63 = **2,269 token**。所以 450 和 1646 档的定义**仍可能经多层间接到达**，
**不能要求 450 档双题全对为 0**。正确判据是：

- 450 / 1646：window + LoRA 应**明显低于** gold_union + LoRA（比值/配对差），不要求为零；
- **4051：超出 2,269 感受野，远端定义不可达，双题全对应接近 0**——这才是严格的切断对照
  （冻结 window 在三个距离上本来就是 pair=0，可作参照）。

三个对照的预期：① 接近冻结基线（9/120、1/60）；② 450/1646 明显低于 gold_union，
4051 接近 0；③ 单题约 10%、双题约 0（5 轮后仍高则说明有泄漏）。
任一明显偏离，就说明 mask 或评估路径有问题，先别解释训练效果。

**adapter 权重**：只把主结果的三档合训权重 `results/lora_gu/adapter`
纳入仓库；其余 adapter（450 单训、4051 单训、450+1646、打乱标签、window）都留在实验室。
`.gitignore` 忽略 `adapter/` 与 `*.safetensors`，所以主 adapter 需要显式 `-f` 添加。
拉取"取消跟踪 adapter"的提交前，先备份原先跟踪的三份权重：

```bash
mkdir -p ~/lora_adapters_backup
cp -r results/lora_gu_450/adapter ~/lora_adapters_backup/lora_gu_450
cp -r results/lora_gu_test4051/adapter ~/lora_adapters_backup/lora_gu_test4051
cp -r results/lora_gu_test450_1646/adapter ~/lora_adapters_backup/lora_gu_test450_1646
```

主 adapter 的提交（在实验室、pull 到包含 `adapter_sha256` 的版本后）：

```bash
# 1) 把已有的主 adapter 哈希补进 metrics（旧 run 没有这个字段）
python - <<'PY'
import hashlib, json
from pathlib import Path
d = Path("results/lora_gu")
f = next((d / "adapter").glob("adapter_model.*"))
m = json.load(open(d / "metrics.json", encoding="utf-8"))
m["adapter"] = "results/lora_gu/adapter"
m["adapter_sha256"] = hashlib.sha256(f.read_bytes()).hexdigest()
open(d / "metrics.json", "w", encoding="utf-8", newline="\n").write(
    json.dumps(m, indent=2) + "\n")
print(m["adapter_sha256"])
PY

# 2) 记录命令，强制加入主 adapter 和更新后的 metrics
printf '%s\n' 'PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True python w4_lora.py --model "$MODEL" --mask gold_union --distances 450 1646 4051 --epochs 5 --grad-checkpoint --out results/lora_gu' > results/lora_gu/command.txt
git add -f results/lora_gu/adapter results/lora_gu/metrics.json results/lora_gu/command.txt
git commit -m "results: track main LoRA adapter (gold_union, all distances)"
git push
```

以后提交结果仍用**具体文件路径**，只对主 adapter 例外（`git add -f results/lora_gu/adapter`），
不要 `git add -f results/<run>` 整个目录。

**打乱标签 run 的训练记录**也要提交，而不只是评估输出：`results/lora_gu_450_shuffled/`
下的 `val_history.csv`、`metrics.json`（旧脚本没有记录 `label_shuffle`，需补一个
`"label_shuffle": true`）、`per_item_test.csv`，以及 `command.txt`。

另外：450 档的验证集在 epoch 1 就饱和（24/24），所以"按验证选轮次"实际没有区分度；
主表建议固定 epoch（例如 1 和 5 各报一次），不要只报最好那轮。

### O2 配对比较（在实验室运行，结果入库）

`w4_compare.py` 的 `--modes` 用来对齐模式标签，`--intersect` 用于对比只覆盖部分距离的
run（例如 4051-only 的评估）。全部是 CPU 统计，不需要 GPU：

```bash
cd ~/proj/efficient_attention_for_long_context_code/week4

python w4_compare.py --base results/main_uniform_frozen_3b/per_item.csv \
  --contrast results/lora_gu/per_item_test.csv --modes gold_union=64 \
  --out results/compare_lora_gu

python w4_compare.py --base results/main_uniform_frozen_3b/per_item.csv \
  --contrast results/lora_win/per_item_test.csv --modes window=64 \
  --out results/compare_lora_win

python w4_compare.py --base results/main_uniform_frozen_3b/per_item.csv \
  --contrast results/eval_lora_win_4051/per_item_test.csv --modes window=64 --intersect \
  --out results/compare_lora_win_4051

python w4_compare.py --base results/main_uniform_frozen_3b/per_item.csv \
  --contrast results/lora_gu_450_shuffled/per_item_test.csv --modes gold_union=64 --intersect \
  --out results/compare_shuffled_450
```

预期（用于核对，不是预先写死的结果）：
- gold_union：0 : 335，p ≈ 2.86e-101，程序级 90/0/0；
- window：27 : 84，p ≈ 5.46e-08，程序级 47/26/17；
- window 4051 切断：6 : 5，p = 1.00，程序级 4/21/5；
- 打乱标签 450：6 : 16，p ≈ 0.0525，程序级 13/8/4。

提交（`compare_*` 目录里只有 csv/json，可以整目录加）：

```bash
git add -f results/compare_lora_gu results/compare_lora_win \
  results/compare_lora_win_4051 results/compare_shuffled_450
git commit -m "results: O2 paired comparisons (gold_union, window, cutoff, shuffled)"
git push
```

### O2 复制种子（确认 360/360 不是单 seed 的幸运）

主结果用 `seed=42`；再补 `seed=1` 和 `seed=2`，各 1 轮（验证集在 epoch 1 已饱和），
每轮约 6–7 分钟（带 checkpoint）。先确认 `MODEL` 非空：

```bash
export MODEL="${MODEL:-$HOME/models/qwen25coder3b}"
echo "MODEL=[$MODEL]"; ls "$MODEL" | head -3

for S in 1 2; do
  PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True python w4_lora.py \
    --model "$MODEL" --mask gold_union --distances 450 1646 4051 \
    --epochs 1 --grad-checkpoint --seed $S --out results/lora_gu_seed$S
done
```

评估并与冻结基线比较：

```bash
for S in 1 2; do
  python w4_compare.py --base results/main_uniform_frozen_3b/per_item.csv \
    --contrast results/lora_gu_seed$S/per_item_test.csv --modes gold_union=64 \
    --out results/compare_lora_gu_seed$S
done
```

预期：两个 seed 都接近 360/360 单题、180/180 双题。若个别题错，报告精确数，
不要为了"整齐"换 seed。adapter 留在实验室，不提交。

提交（只提交文本/CSV，不含 adapter）：

```bash
for S in 1 2; do
  git add -f results/lora_gu_seed$S/per_item_test.csv \
    results/lora_gu_seed$S/metrics.json \
    results/lora_gu_seed$S/val_history.csv \
    results/lora_gu_seed$S/command.txt
  git add -f results/compare_lora_gu_seed$S
done
git commit -m "results: two replication seeds for O2 gold_union"
git push
```

### O2 补充：window+LoRA 只在 450+1646（感受野内）

window=64 的直接连接只有 64 个 key，但 36 层的有效感受野是 2,269 token；450 和 1646
仍在范围内。这个 run 检验"多层间接路径能否被训练利用"，与 4051 的严格切断互补。
训练 5 轮（约 8 分钟；1646 不需要 `--grad-checkpoint`）：

```bash
export MODEL="${MODEL:-$HOME/models/qwen25coder3b}"
PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True python w4_lora.py \
  --model "$MODEL" --mask window --distances 450 1646 \
  --epochs 5 --out results/lora_win_450_1646
```

评估 4051（该 adapter 没见过的距离；window 下应接近随机、双题约 0）：

```bash
python w4_lora_eval.py --model "$MODEL" \
  --adapter results/lora_win_450_1646/adapter \
  --mask window --distances 4051 \
  --out results/eval_lora_win_450_1646_on4051
```

与冻结基线比较（`--intersect` 会丢掉冻结多出来的距离）：

```bash
python w4_compare.py --base results/main_uniform_frozen_3b/per_item.csv \
  --contrast results/lora_win_450_1646/per_item_test.csv \
  --modes window=64 --intersect \
  --out results/compare_lora_win_450_1646

python w4_compare.py --base results/main_uniform_frozen_3b/per_item.csv \
  --contrast results/eval_lora_win_450_1646_on4051/per_item_test.csv \
  --modes window=64 --intersect \
  --out results/compare_lora_win_450_1646_on4051
```

提交（adapter 留在实验室）：

```bash
git add -f results/lora_win_450_1646/per_item_test.csv \
  results/lora_win_450_1646/metrics.json \
  results/lora_win_450_1646/val_history.csv \
  results/lora_win_450_1646/command.txt
git add -f results/eval_lora_win_450_1646_on4051 \
  results/compare_lora_win_450_1646 \
  results/compare_lora_win_450_1646_on4051
git commit -m "results: window+LoRA trained on 450+1646 (within receptive field)"
git push
```

### O2 补充：analyzer_union 评估（可部署选择器）

`w4_analyzer.py` 用第 2 周的 `week2_mvp.analyze()` 从源码构建依赖图，取依赖锥最深
节点（定义）的字符 span，替代 `gold_static_spans`；掩码规则与 `gold_union` 相同
（window ∪ 定义 token 全局）。这一步量化"分析器不完美"的代价。

先在实验室复算一致性检查（CPU，几秒）：

```bash
python w4_analyzer.py --out results/analyzer_union_check.json
```

预期：`paired_train 360/360`、`paired_test 360/360`，span 与 token 全部等于 gold，
`passed: true`。然后冻结评估与 adapter 评估：

```bash
python w4_run.py --model "$MODEL" --data-dir data --split paired_test \
  --modes analyzer_union=64 --out results/analyzer_union_frozen_3b --no-reach

python w4_lora_eval.py --model "$MODEL" --adapter results/lora_gu/adapter \
  --mask analyzer_union --distances 450 1646 4051 \
  --out results/eval_lora_analyzer
```

预期：冻结 25/360 单题、7/180 双题（与 gold_union 相同）；主 adapter 360/360、
180/180。逐题核对：

```bash
python - <<'PY'
import csv
gold = {r["id"]: r["pred"] for r in csv.DictReader(
    open("results/main_uniform_frozen_3b/per_item.csv", encoding="utf-8"))
        if r["mode"] == "gold_union=64"}
ana = {r["id"]: r["pred"] for r in csv.DictReader(
    open("results/analyzer_union_frozen_3b/per_item.csv", encoding="utf-8"))
       if r["mode"] == "analyzer_union=64"}
print("ids", len(gold), len(ana), "differ", sum(1 for k in gold if gold[k] != ana[k]))
PY
```

提交：

```bash
git add -f results/analyzer_union_check.json results/analyzer_union_frozen_3b \
  results/eval_lora_analyzer
git commit -m "results: analyzer_union check, frozen run, gold-adapter evaluation"
git push
```

注意：本数据上 analyzer span 与 gold 逐 token 相同，因此 `analyzer_union` 的掩码与
`gold_union` 完全相同；已有的 gold adapter 结果直接适用，不需要重新训练。只有换成
真实代码或更弱的选择器时，才需要重新训练并报告 analyzer 与 gold 的差距。

### LCC-Python 验证集抽样（人工核验）

`lcc_sample.py` 从公开的 `microsoft/LCC_python` 验证集按固定 seed 抽 30 条，抓取
context 与下一行 target，并生成人工核验表：

```bash
python lcc_sample.py --n 30 --seed 20261207 --out results/lcc_sample_30
```

产出：`sample.jsonl`（完整 context，本地不提交）、`manifest.json`（indices + 哈希）、
`review.md`（汇总、逐项 flags、短摘录）。`sample.jsonl` 是机器格式，人工核验前先运行
`python lcc_export_readable.py`，打开 `results/lcc_readable/README.md` 按条查看
（每条含 `context.py`、带行号版本、`target.txt`、`review.md`）。人工核验结论已写入
`docs/lcc/history/LCC_Sample_Review_ZH.md`（标注前快照）：30/30 可抓取、0 空 target、3/30 可从 context 复制、
自动预检 2/30 是 docstring 续行（3713、5088），人工核验另确认 9707 也是 docstring 内 testcode
示例（最终 3 条）；week2 analyzer 在 30/30 上无法解析（17 个语法/缩进错误，
13 个超出受限子集），因此 analyzer_union 不能直接套到 LCC，需要先定义 target
证据并做人工标注。

覆盖率分析（严格 analyzer / relaxed structural / lexical），在 `week4/` 运行。
先对 3 条 copyable 样本做验收，再跑全量：

```bash
cd week4
python lcc_acceptance.py
python lcc_coverage.py --query prefix --local-tokens 64 --self-check
```

验收脚本和全量脚本分别写 `docs/lcc/LCC_Acceptance_Report.md` / `results/lcc_acceptance.json`
和 `docs/lcc/LCC_Coverage_Report.md` / `results/lcc_coverage.json`；实验室运行结果已提交。

排序实验（LCC 官方 test 的内部划分 + dev 30 回归集）：

快速试跑（约 50 条保留，不能复现正式报告）：

```bash
cd week4
python lcc_rank_data.py --n 400 --split test --no-exclude --out results/lcc_rank_data_quick
python lcc_ranker.py --data results/lcc_rank_data_quick --report results/lcc_ranker_quick.md --out results/lcc_ranker_quick.json
```

当前报告来自 10,000 条 test 扫描：

```bash
python lcc_rank_data.py --n 10000 --split test --start 0 --batch 100 --sleep 2 --val-pct 15 --test-pct 15 --out results/lcc_rank_data_v2
python lcc_ranker.py --data results/lcc_rank_data_v2
```

`lcc_rank_data.py` 从 LCC **官方 test** split 抽可整行复制的样本（官方 train split 的 gt 为空，
不能提供标签），再划分内部 train/val/test，结果写到指定目录（本地，不提交）。当前报告数据在
`results/lcc_rank_data_v2/`；脚本默认 `--out results/lcc_rank_data_v2`，默认从旧
`results/lcc_rank_data/` 读排除组。
`--n` 是扫描行数，不是保留行数；遇到 429 时用 `--batch 100 --sleep 2`，或减小 `--n` 后重跑。
dev 30 条来自官方 validation，和官方 test 不重叠。

干净检出先恢复排除输入（manifest 生成见下）：

```bash
python lcc_sample.py --n 30 --seed 20261207 --out results/lcc_sample_30
python lcc_rank_restore.py --manifest manifests/lcc/LCC_Ranker_2000_Manifest.json --out results/lcc_rank_data
```

下一轮要保留当前 v2 数据，写到 v3 并显式排除 v2 已用组：

```bash
python lcc_rank_data.py --n 10000 --split test --start 0 --batch 100 --sleep 2 --val-pct 15 --test-pct 15 --out results/lcc_rank_data_v3 --exclude-data results/lcc_rank_data_v2
python lcc_ranker.py --data results/lcc_rank_data_v3
```

2,000 条旧 split 只用于审计，不能复现当前报告；见 [LCC_Ranker_2000_Audit.md](../lcc/history/LCC_Ranker_2000_Audit.md)。

旧 295 条排除样本不随仓库提供。先在有空数据的实验室生成并提交索引/哈希清单：

```bash
python lcc_rank_manifest.py --data results/lcc_rank_data \
  --out manifests/lcc/LCC_Ranker_2000_Manifest.json
```

清单文件是 `manifests/lcc/LCC_Ranker_2000_Manifest.json`。干净检出用清单重建排除数据：

```bash
python lcc_rank_restore.py --manifest manifests/lcc/LCC_Ranker_2000_Manifest.json --out results/lcc_rank_data
```

正式运行缺少 `results/lcc_rank_data` 或 dev 30 的 `sample.jsonl` 时会直接退出，提示重建；
只有显式 `--no-exclude` 的快速探测可以跳过。

`lcc_ranker.py`
只训练内部 train split，dev 30 不参与训练；主结果固定 64-token 远端预算，输出
`docs/lcc/LCC_Ranker_Report.md` / `results/lcc_ranker.json`。
