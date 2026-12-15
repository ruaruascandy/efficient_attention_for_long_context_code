# Week 4 Experimental Work Summary

**Model & Hardware:** `Qwen2.5-Coder-3B-Instruct` (bf16, SDPA, 36 layers; theoretical multi-layer sliding-window receptive field `1 + 36 × 63 = 2,269` tokens for `window=64`), RTX 4000 Ada (20 GB).  
**Reproducibility:** All scripts, manifests, pre-run audits, and summary tables are archived on branch `week4` (through commit `e1c3465`), covering **>135,000** 3B forward passes, controlled LoRA runs, and real-code (LCC) diagnostics.

---

## 1. Executive Summary & Proven Conclusions

Week 4 investigates **why sparse attention fails on remote definitions in long-context code reasoning, and what makes remote sparse evidence genuinely usable by frozen or adapted models**, across three progressive lines of work:

| Workstream | Core Research Question | Experimental Scale & Design | Proven Conclusions |
|---|---|---|---|
| **1. O2 Paired Counterfactuals & LoRA** | Is remote definition failure caused by cutoff (invisibility), naming locatability, or frozen-model non-utilization? | 90 train / 90 test base programs (360 test items / 180 twin pairs at 450 / 1,646 / 4,051 tokens); `n` vs `d` naming contrast; LoRA controls + 3-seed replication | (1) Naming locatability governs the frozen `full`-attention ceiling; (2) indirect multi-layer window reachability cannot replace direct edges; (3) LoRA unlocks visible sparse evidence to **100% with evidence specificity** (a saturated qualitative upper bound); (4) the deployable static analyzer matches oracle visibility losslessly on this template |
| **2. Four-Position Equal-Length Test → Numbering × Mask Grid** | Why did `n/full` score worse near than far? Why did frozen sparse masks barely help at far distances? What are the distinct roles of attention sinks vs definition backtracking? | Phase 1: 11,520 forwards → Phase 2: **2 independent batches (180 bases, zero seed overlap) × 2 namings × 3 numberings × 7 masks = 120,960 forwards** (fixed 4,300 tokens) | (1) The `n/full` near anomaly is completely explained by an **out-of-sequence numbering jump**; removing it restores normal behavior; (2) **Attention sinks (`first:4`)** are the key enabler for frozen sparse remote readout (far twin +30pp to +53pp), even **outperforming `full`** at mid-to-far distances under `d` naming; (3) definition backtracking (`back`) injects distractor noise when preceded by many fillers and only helps at the file start (4,051) |
| **3. LCC Real-Code Evidence Selection & Reranking** | What are the bottlenecks when moving synthetic static analysis and sparse selection to real Python files? | 30 manually verified LCC-Python samples (27 with remote evidence) prefix-only coverage + 3 copyable acceptance tests; deduplicated official test split (873 / 201 / 199) reranker benchmark | (1) Strict template analyzer scores `0/30` on real Python (syntax/subset coverage bottleneck); (2) `structural` proxy is bottlenecked by **candidate generation**, whereas `lexical` is bottlenecked by **budgeted ranking**; (3) the lightweight `learned` reranker fails held-out validation; **nearest-first `distance`** is the strongest real-code baseline |

> **Engineering & Statistical Hardening (brief):** Alongside the experiments, key reliability issues were resolved—fixing 4,051-token 4-D mask training OOM via `--grad-checkpoint`, correcting an 8-token overcount in `n_code_tokens`, preventing `--no-reach` from logging unmeasured visibility as `0.000`, formatting exact p-values in scientific notation, and fixing cross-batch seed overlap and merged-table denominators prior to running the 120,960-forward grid. All formal grid datasets and masks passed pre-run automated audits (`data_audit.json` and `mask_audit_3bases.json`).

---

## 2. Workstream 1: O2 Paired Counterfactuals & LoRA Adaptation

### 2.1 Experimental Design
- **Strict counterfactual twin evaluation:** 90 train / 90 test base programs; each base produces 2 query variants × 2 twins differing by **exactly one digit** in the remote definition (forcing different answers). Test split has 360 items / 180 twin pairs across 450, 1,646, and 4,051 tokens. Requiring **both twins correct** rules out answer-prior guessing.
- **Single-variable naming contrasts:** Main uniform naming `data/` uses `n<salt><idx>` everywhere; `data_fillers_d/` changes only the leading character of filler identifiers to `d` while keeping code length, numbering, and mask geometry token-identical. An independent `x/y` contrast renames only the two final candidate variables.
- **LoRA & specificity controls:** Frozen 3B base with LoRA (`r=8, alpha=16, lr=1e-4` on `q_proj`/`v_proj`), trained under `gold_union=64` (3 seeds: 42, 1, 2), `window=64` (all distances and 450+1,646 inside receptive field only), and label-shuffled `gold_union@450`, plus mask-swap cutoff (`gold` adapter evaluated under `window@4051`) and deployable `analyzer_union=64` evaluation.

### 2.2 Key Results

**Table 1: Frozen uniform (`n`) vs filler-marked (`d`) naming contrast (test: 360 single / 180 twin pairs)**

| Attention mode | Uniform `n` (single / twin) | Filler-marked `d` (single / twin) | Paired change (programs improved / unchanged / worse) |
|---|---:|---:|---|
| `full` | 21.1% / 14.4% (76 / 26) | **92.5% / 89.4% (333 / 161)** | `84 / 6 / 0` (McNemar p = 8.64e-78) |
| `gold_union=64` | 6.9% / 3.9% (25 / 7) | **31.4% / 20.6% (113 / 37)** | `49 / 39 / 2` (p = 4.52e-22) |
| `window=64` | 8.9% / 0.0% (32 / 0) | 8.3% / 0.0% (30 / 0) | `5 / 77 / 8` (twin always 0) |
| `local_global=64:first:4` | 8.1% / 0.0% (29 / 0) | 7.2% / 0.0% (26 / 0) | `1 / 85 / 4` (twin always 0) |
| `block=4` | 7.2% / 0.0% (26 / 0) | 7.2% / 0.0% (26 / 0) | `0 / 90 / 0` (twin always 0) |

**Table 2: LoRA adaptation and evidence-specificity controls under uniform `n` naming**

| Condition | Single correct / total | Twin pairs both correct | Paired check vs frozen baseline |
|---|---:|---:|---|
| Frozen `gold_union=64` | 25/360 (6.9%) | 7/180 (3.9%) | Baseline (`pred_flip_rate = 97.2%`) |
| Frozen `analyzer_union=64` | 25/360 (6.9%) | 7/180 (3.9%) | Prediction-identical to `gold_union` |
| **LoRA `gold_union=64` (seeds 42 / 1 / 2)** | **360/360 (100%)** | **180/180 (100%)** | `0:335`, p = 2.86e-101, programs `90/0/0` |
| **gold adapter + `analyzer_union=64`** | **360/360 (100%)** | **180/180 (100%)** | Prediction-identical to `gold_union` |
| Control: LoRA `window=64` (all distances) | 89/360 (24.7%) | 2/180 (1.1%) | Single rises via prior; twin stays at chance |
| Control: LoRA `window=64` (450+1,646 only) | 53/240 in-domain; 28/120 at 4,051 | 1/120 in-domain; 0/60 at 4,051 | Indirect multi-layer reach does not yield readout |
| Control: gold adapter under `window@4051` (cutoff) | 5/120 (4.2%) | 0/60 (0.0%) | `6:5`, p = 1.000 (drops back to zero) |
| Control: label-shuffle LoRA `gold_union@450` | 19/120 (15.8%) | 1/60 (1.7%) | `6:16`, p = 5.25e-02 (answer-mode prior 19.2%) |

### 2.3 Proven Conclusions & Boundaries
1. **Naming locatability—not distance alone—limits frozen `full` attention:** With identical masks and token geometry, marking fillers with `d` lifts frozen `full` twin accuracy from `14.4%` to `89.4%` (and renaming only the two candidate variables in `x/y` adds `+20` net twin pairs).
2. **Frozen sparse masks exhibit "visible-but-unused" distortion, which LoRA unlocks with strict evidence specificity:** Under frozen `gold_union=64`, `pred_flip_rate` is already `97.2%` (the remote digit signal reaches the readout token, but the out-of-distribution sparse mask corrupts decoding to `3.9%` twin accuracy). LoRA reaches `360/360` and `180/180` in 1 epoch across 3 independent seeds. Removing the definition (`window`), cutting it off at 4,051, or shuffling labels drops twin accuracy back to `0%–1.7%`; even training under `window=64` strictly inside the 2,269-token receptive field (`450+1,646`) fails (`1/120` twins), proving **direct sparse edges cannot be replaced by stacked-layer window propagation**.
3. **Interpreting the `100%` score accurately:** Train/val/test are strictly disjoint by base program and pass 180 unseen counterfactual twin pairs, ruling out data leakage or memorization. However, outside the 64-token local window, `gold_union=64` exposes **only the single ~10-token definition line** on a fixed 1-hop arithmetic template, so 3B + LoRA rapidly adapts to this sparse-mask distribution and saturates at `100%`. This is a **qualitative upper-bound proof of mask adaptability**, not a calibrated real-code deployment score.
4. **Zero analyzer gap on the template:** `w4_analyzer.py` matches gold definition spans and token sets on `720/720` instances, giving prediction-identical results to `gold_union` for both frozen and LoRA models.

---

## 3. Workstream 2: Four-Position Equal-Length Test & 120,960-Forward Numbering × Mask Grid

### 3.1 Motivation & Experimental Design
Phase 1 (90 bases, `11,520` frozen forwards, **exact 4,300 prompt tokens** across all four definition placements at measured gaps `59 / 449 / 1,649 / 4,049`) surfaced two anomalies:
- **Anomaly A:** `n/full` performed *worse* at the near position (`36.1%`) than at far positions (`60.0%`, `near - far = -0.239`).
- **Anomaly B:** Frozen `analyzer_union=64` gained only `+8.1pp` (`n`) and `+5.6pp` (`d`) over `window=64` at 4,051, far below `full`.

Phase 2 resolved both anomalies through a formal **numbering × mask factorial grid**:
- **Independent two-batch replication:** `b1` (original 90 bases, seed `20261208`) + `b2` (90 new bases, seed `20262208`, zero seed overlap) = **180 independent base programs** (`720` single items / `360` twin pairs per merged cell), with base-program cluster bootstrap 95% CIs.
- **3 numbering schemes** (preserving slot, answer, 4,300-token length, and exact gap):
  - `original`: original generator numbering (definition carries a fixed high index, creating a jump relative to surrounding slot indices);
  - `defslot`: definition takes the sequential index of its slot (removes the numbering jump);
  - `permuted`: all numeric suffixes within a base are randomly permuted once (keeps `n`/`d` prefix; removes both the jump and monotonic adjacency).
- **7 orthogonal attention masks:** `full`, `window=64`, `local_global=64:first:4`, plus a 2 × 2 decomposition of `analyzer_union` into **definition backtracking (`fwd` vs `back`) × first-4 global attention sinks (`none` vs `first4`)**.
- **Scale & verification:** 2 batches × 2 namings × 3 numberings × 7 masks × 1,440 rows = **120,960 forwards**. `b1` and `b2` closely replicate every pattern; `b1/{n,d}/original` matches Phase 1 exactly; all 12 datasets satisfy `analyzer_fwd == window` and `analyzer_fwd_first4 == local_global:first:4` at gap 59 (< 64).

### 3.2 Finding 1: The Numbering Jump Fully Explains the `n/full` Near Anomaly

**Table 3: Effect of identifier numbering on frozen `full` attention under `merged/n` (single `/720`, twin `/360` in parentheses)**

| Numbering | Near 32 (59) | Far 450 (449) | Far 1,646 (1,649) | Far 4,051 (4,049) | `near - far` single [95% CI] | `near - far` twin [95% CI] |
|---|---:|---:|---:|---:|---:|---:|
| `original` (jump present) | 255 (66) | **512 (227)** | **444 (181)** | **463 (208)** | **-0.289** [-0.349, -0.229] | **-0.394** [-0.461, -0.328] |
| `defslot` (jump removed) | 163 (36) | **118 (15)** | **122 (12)** | **126 (20)** | **+0.051** [+0.008, +0.096] | **+0.044** [+0.006, +0.083] |
| `permuted` (random suffixes) | **412 (169)** | 235 (76) | 185 (47) | 207 (59) | **+0.285** [+0.232, +0.338] | **+0.306** [+0.247, +0.364] |

- **What the data prove:**
  1. High far accuracy in `n/original` was a **numbering-jump retrieval shortcut** rather than superior long-range reasoning; near the end of the file, the jump shrinks and accuracy drops.
  2. Removing the jump (`defslot`) collapses far twin accuracy by **-58.9pp / -46.9pp / -52.2pp** (single drops to ~17%, matching O2 uniform `n`) and flips `near - far` to positive (`+0.051`).
  3. Permuting numeric suffixes (`permuted`) boosts near accuracy from `163/720` (`defslot`) to `412/720` (twins `36 → 169`), revealing that monotonic consecutive indices (`defslot`) also create **local neighbor confusion**; randomizing suffixes restores a clear positive distance gradient (`near - far = +0.285`).

### 3.3 Finding 2: Attention Sinks (`first:4`) Unlock Frozen Sparse Evidence Utilization—and Denoised Sparse Attention Beats `full`

**Table 4: Frozen mask performance under locatable naming (`merged/d`, single `/720`, twin `/360` in parentheses)**

| Dataset | Attention mode | Near 32 (59) | Far 450 (449) | Far 1,646 (1,649) | Far 4,051 (4,049) |
|---|---|---:|---:|---:|---:|
| **`merged/d/original`** | `full` | 676 (319) | 497 (212) | 483 (205) | 599 (281) |
| | `window=64` | 372 (146) | 64 (0) | 68 (0) | 67 (0) |
| | `local_global=64:first:4` | 609 (275) | 90 (0) | 91 (0) | 91 (0) |
| | `analyzer_fwd=64` | 372 (146) | 79 (16) | 87 (11) | 67 (1) |
| | `analyzer_back=64` | 297 (100) | 88 (13) | 123 (23) | 113 (15) |
| | **`analyzer_fwd_first4=64`** | **609 (275)** | **443 (173)** | **386 (153)** | **437 (169)** |
| | `analyzer_back_first4=64` | 603 (270) | 299 (125) | 290 (120) | **478 (187)** |
| **`merged/d/defslot`** | `full` | 624 (289) | 337 (144) | 319 (143) | 600 (275) |
| | `local_global=64:first:4` | 624 (285) | 73 (0) | 70 (0) | 82 (0) |
| | `analyzer_fwd=64` | 323 (120) | 76 (8) | 101 (17) | 60 (1) |
| | **`analyzer_fwd_first4=64`** | **624 (285)** | **445 (190)** ★ | 282 (110) | 342 (138) |
| | `analyzer_back_first4=64` | 581 (250) | 330 (153) | 266 (105) | **434 (189)** |
| **`merged/d/permuted`** | `full` | 608 (285) | 346 (159) | 357 (158) | 446 (188) |
| | `local_global=64:first:4` | 556 (256) | 66 (0) | 68 (0) | 70 (0) |
| | `analyzer_fwd=64` | 232 (83) | 65 (11) | 55 (8) | 50 (1) |
| | **`analyzer_fwd_first4=64`** | **556 (256)** | **402 (173)** ★ | **390 (159)** ★ | 273 (109) |
| | `analyzer_back_first4=64` | 551 (252) | 338 (145) | 340 (144) | **297 (121)** |

*★ indicates frozen sparse `analyzer_fwd_first4=64` outperforms causal `full` attention.*

**Table 5: Orthogonal mask decomposition (`merged/d`, base-program cluster bootstrap 95% CI)**

| Numbering | Distance | `fwd4 - fwd` (sink effect, single / twin) | `fwd4 - first4` (pure sparse edges, twin) | `back4 - fwd4` (backtracking effect, single) |
|---|---:|---|---|---|
| `d/original` | 450 | **+0.506** [+0.462, +0.549] / **+0.436** | **+0.481** [+0.433, +0.528] | **-0.200** [-0.233, -0.167] |
| | 1,646 | **+0.415** [+0.371, +0.461] / **+0.394** | **+0.425** [+0.383, +0.469] | **-0.133** [-0.162, -0.106] |
| | 4,051 | **+0.514** [+0.471, +0.551] / **+0.467** | **+0.469** [+0.422, +0.514] | **+0.057** [+0.032, +0.082] |
| `d/defslot` | 450 | **+0.513** [+0.475, +0.547] / **+0.506** | **+0.528** [+0.494, +0.564] | **-0.160** [-0.190, -0.131] |
| | 1,646 | **+0.251** [+0.213, +0.289] / **+0.258** | **+0.306** [+0.269, +0.344] | -0.022 [-0.046, +0.001] |
| | 4,051 | **+0.392** [+0.353, +0.428] / **+0.381** | **+0.383** [+0.344, +0.419] | **+0.128** [+0.099, +0.158] |
| `d/permuted` | 450 | **+0.468** [+0.426, +0.512] / **+0.450** | **+0.481** [+0.433, +0.528] | **-0.089** [-0.124, -0.051] |
| | 1,646 | **+0.465** [+0.417, +0.515] / **+0.419** | **+0.442** [+0.394, +0.489] | **-0.069** [-0.108, -0.028] |
| | 4,051 | **+0.310** [+0.261, +0.361] / **+0.300** | **+0.303** [+0.256, +0.350] | **+0.033** [+0.003, +0.065] |

- **What the data prove:**
  1. **Missing attention sinks (`first:4`) caused the original frozen sparse failure:** Without `first:4`, both `analyzer_fwd` and `analyzer_back` stall at `1–24/360` far twins (`0.3%–6.7%`). Adding just the first four global tokens (`analyzer_fwd_first4=64`) jumps far twin accuracy to **`109–190/360` (`30%–53%`)**: `+25pp to +51pp` from the sink itself (`fwd4 - fwd`), and `+30pp to +53pp` pure gain from the sparse analyzer edges on top of `first:4` (`fwd4 - first4`, since `local_global:first:4` alone has `0/360` far twins).
  2. **Denoised sparse attention + sinks can beat `full` without fine-tuning:** `analyzer_fwd_first4=64` beats `full` on `d/defslot@450` (`445/720`, twin `190/360` vs `full` `337/720`, twin `144/360`) and on `d/permuted@450, 1,646` (`402/390` vs `346/357`), demonstrating that masking out irrelevant distractors while preserving initial attention sinks reduces attention dilution on a completely frozen model.
  3. **Definition backtracking (`back`) has a distance-dependent trade-off:** Letting definition tokens attend to all preceding context (`back4 - fwd4`) significantly *hurts* at 450 and 1,646 (`-6.9pp to -20.0pp`), where hundreds of preceding fillers contaminate the definition representation, but *helps* at 4,051 (`+3.3pp to +12.8pp`, lifting `d/defslot@4051` twins to `189/360`), where the definition sits near the file start with minimal preceding fillers and direct access to initial sinks.
  4. **Clear boundary condition:** On `merged/n/defslot`—where even frozen `full` cannot locate the definition (`12–20/360` far twins)—frozen sparse masks also fail (`0–29/360` twins; at 4,051, `analyzer_fwd_first4` single `9/720` vs `local_global` `79/720` both have `0/360` twins, reflecting prior-guessing shift rather than evidence use). Thus, frozen sparse readout requires **locatability + attention sinks + precise forward evidence edges** together; when locatability is weak, adaptation (Workstream 1) is required.

---

## 4. Workstream 3: Real-Code Evidence Selection & Reranking on LCC-Python

### 4.1 Experimental Design
- **Manually verified dev set (30 rows, seed `20261207`):** Sampled from `microsoft/LCC_python` validation; 3 are docstrings (no remote code evidence) and 27 have remote evidence (3 full-line copyable: `2340`, `3277`, `5224`; 24 non-copy dependency).
- **Leak-free prefix-only coverage & acceptance:** Queries use only the last 64 tokens before completion (free line-expanded local window: 64–139 tokens; fake-GT invariance passed `30/30`), evaluating the strict Week-2 analyzer, a relaxed `structural` proxy, and a `lexical` selector across 32 / 64 / 128 / 256 remote token budgets.
- **Reranker benchmark:** Built from the official LCC test split with 20-line shingle group deduplication (train 873 / val 201 / internal held-out 199; dev 30 kept out of training), comparing `lexical`, nearest-first `distance`, and a 4-feature linear `learned` reranker at 64 remote tokens, decomposed into `pool rate`, `rank given pool`, and `final hit`.

### 4.2 Key Results

**Table 6: Prefix-only coverage and failure decomposition on 30 verified rows (27 with remote evidence)**

| Method | Non-empty candidates | Unbounded line recall | @64 sample hit / line recall | @256 sample hit / line recall | Dominant failure mode (@64) |
|---|---:|---:|---:|---:|---|
| Strict Week-2 analyzer | **0/30** | — | — | — | 9 SyntaxError, 8 IndentationError, 13 ValueError |
| Relaxed `structural` proxy | 23/30 | 0.341 | **0.556** / 0.123 | 0.778 / 0.266 | **6/27 never generated** (candidate-generation bottleneck) |
| `lexical` proxy | 30/30 | **0.755** | 0.481 / 0.095 | **0.852** / 0.273 | 0 ungenerated; **14/27 ranking failures** (ranking bottleneck) |

*Acceptance on the 3 copyable rows (`lexical@64`): `2340` and `3277` enter the candidate pool but miss selection (ranking); `5224` never enters the prefix candidate pool (candidate generation—unfixable by any reranker).*

**Table 7: LCC reranker comparison and stage decomposition (64-token remote budget)**

| Split | Method | Pool Rate | Rank Given Pool | Final Hit | Line Recall |
|---|---|---:|---:|---:|---:|
| **Primary: internal held-out (199 rows, copyable)** | `lexical` | 100.0%* | 11.6% | 11.6% | 0.081 |
| | **`distance` (nearest-first)** | 100.0%* | **26.1%** | **26.1%** | **0.155** |
| | `learned` (4-feature linear) | 100.0%* | 16.1% | 16.1% | 0.135 |
| **Regression: Dev (27 rows: 3 copy + 24 dep.)** | `lexical` | 96.3% | 46.2% | 44.4% | 0.083 |
| | `distance` | 96.3% | 46.2% | 44.4% | 0.173 |
| | `learned` | 96.3% | 65.4% | 63.0% | 0.191 |

*\*The 100.0% internal pool rate holds by construction (`lcc_rank_data.py` filters for rows with both positive and negative lexical candidates) and is not comparable to Dev pool recall. Paired held-out tests: `distance vs lexical` 41:12 (p = 0.0001); `learned vs distance` 18:38 (p = 0.0105, significantly worse); `learned vs lexical` 21:12 (p = 0.1628).*

### 4.3 Proven Conclusions
1. **Syntax/subset coverage blocks strict static analysis on real code:** `0/30` confirms that tolerant parsing (e.g., tree-sitter / symbol-level approximation) is needed for real Python snippets.
2. **Candidate generation and budgeted ranking are distinct bottlenecks:** `structural` misses `6/27` samples permanently, whereas `lexical` captures high unbounded recall (`0.755`) but loses `14/27` samples under tight budget ranking.
3. **The lightweight `learned` reranker fails held-out validation; `distance` is the strongest real-code baseline:** `learned` significantly trails `distance` on the 199-row held-out split (`16.1%` vs `26.1%`, p = 0.0105) despite higher dev hit rate on dependency-heavy rows (`63.0%` vs `44.4%`, p = 0.125 n.s.), exposing a **distribution shift between automatically mined copy-completion data and true semantic dependency evidence**.

---

## 5. Summary & Next Steps (Week 5)

Week 4 closes the mechanistic loop from **why frozen sparse attention failed** to **how `first:4` attention sinks + forward sparse edges (or LoRA under weak locatability) unlock remote readout**, and identifies exact real-code selector bottlenecks. Recommended next steps:
1. **End-to-end LCC evaluation of `analyzer_fwd_first4`-style masks:** Test "local window + `first:4` sinks + selected remote lines" directly inside LLM inference on real long-context Python;
2. **Upgrade real-code candidate generation & ranking:** Tighten lexical identifier matching, fix linear ranker feature/intercept design, and build a non-copy dependency evaluation benchmark;
3. **Cross-task / cross-model validation:** Verify the sink + forward sparse edge finding on harder non-saturated tasks and additional model families.

---

## 6. File Index

- **O2 paired counterfactuals & LoRA:** [O2_Results_ZH.md](../paired/O2_Results_ZH.md), [O2_Results_EN.md](../paired/O2_Results_EN.md), [RESULTS.md](../paired/RESULTS.md), [LAB_SETUP_ZH.md](../runbooks/LAB_SETUP_ZH.md), [w4_pair.py](../../w4_pair.py), [w4_analyzer.py](../../w4_analyzer.py), [w4_lora.py](../../w4_lora.py), [w4_lora_eval.py](../../w4_lora_eval.py), [w4_compare.py](../../w4_compare.py)
- **Four-position & numbering × mask grid:** [LAYOUT_EXPERIMENT.md](../layout/LAYOUT_EXPERIMENT.md), [Layout_Test_Results.md](../layout/Layout_Test_Results.md), [GRID_EXPERIMENT.md](../layout/GRID_EXPERIMENT.md), [Grid_Results.md](../layout/Grid_Results.md), [Grid_Results.json](../layout/Grid_Results.json), [data_audit.json](../../results/grid/data_audit.json), [mask_audit_3bases.json](../../results/grid/mask_audit_3bases.json), [w4_layout.py](../../w4_layout.py), [w4_numbering.py](../../w4_numbering.py), [w4_masks.py](../../w4_masks.py), [w4_grid_tables.py](../../w4_grid_tables.py), [w4_grid_data_audit.py](../../w4_grid_data_audit.py), [w4_mask_audit.py](../../w4_mask_audit.py)
- **LCC real-code selection & reranking:** [LCC_Sample_Manifest.json](../../manifests/lcc/LCC_Sample_Manifest.json), [LCC_Sample_Verification_ZH.csv](../../annotations/lcc/LCC_Sample_Verification_ZH.csv), [LCC_Sample_Verification_EN.csv](../../annotations/lcc/LCC_Sample_Verification_EN.csv), [LCC_Verification_Audit_ZH.md](../lcc/LCC_Verification_Audit_ZH.md), [LCC_Verification_Audit_EN.md](../lcc/LCC_Verification_Audit_EN.md), [LCC_Coverage_Report.md](../lcc/LCC_Coverage_Report.md), [LCC_Acceptance_Report.md](../lcc/LCC_Acceptance_Report.md), [LCC_Ranker_Report.md](../lcc/LCC_Ranker_Report.md), [LCC_Stage_Metrics.md](../lcc/LCC_Stage_Metrics.md)
- **Main adapter weights:** Only the full-distance gold main adapter is tracked (`results/lora_gu/adapter/`, SHA-256 `7cb27194db9d9816897afdf4e2e486fde8280f44e7646c67dbbb3a6c89efc15e`); large `per_item.csv` files and control adapters remain on the lab machines.
