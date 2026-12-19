# Week 5 Experimental Correction Guide

**Target revision** [week5 · 088a986](https://github.com/ruaruascandy/efficient_attention_for_long_context_code/commit/088a986c595dcfa4daf921e5029899f4bddc014c) | **Reference revision** [edc3d3d](https://github.com/ruaruascandy/efficient_attention_for_long_context_code/commit/edc3d3d4bab0fa331a2748123a1519147baa20d8) | **Models** Frozen Qwen2.5-Coder 3B / 7B

Preserve the original results first, then fix the measurement protocol. The revised two-hop test must answer "does the model simultaneously use both remote definitions?", and the LCC evaluation must answer "under an equal context budget, does selecting remote lines outperform simply reading more adjacent code?". This round requires neither LoRA nor downloading other models.

This is an implementation document. Section 1 provides a standalone runnable recomputation script; subsequent function snippets must be integrated into the project as indicated. Arguments and outputs marked **new** do not exist in `088a986`. All line numbers refer to that commit; locate code by function name after editing.

**When opening this guide for the first time**, complete Section 0 and Section 1 first. Once you see a macro PPL of `5.69` for 3B Distance, proceed to revise the two-hop task and LCC separately. The two parts can be completed independently; if blocked on one, work on the other can still continue.

| Quick navigation | Section |
|---|---|
| Legacy CSV recomputation | [Section 1](#recompute) |
| Two-hop generation and evaluation | [Section 2](#two-hop) |
| Local window and candidates | [Section 3](#visibility) |
| Controls and budgets | [Section 4](#baselines) |
| Unit tests and GPU commands | [Section 5](#run) |
| Pre-commit checks | [Section 6](#archive) |

## Change Checklist

| Order | Location (relative to `week5/`) | What to change | GPU |
|---|---|---|---|
| 1 | `w5_lcc_eval.py`, new `w5_reaggregate.py` | Recompute PPL, paired tests, and subsets to establish a regression baseline first | None |
| 2 | `w5_hard.py`, `w5_cross_eval.py` | Eliminate answer cancellation and fixed-inference shortcuts; vary `d` and `p` independently | Not needed for generation/validation |
| 3 | `w5_candidates.py`, `w5_masks.py`, `w5_lcc_eval.py` | Unify candidate scope and local visibility by exact token position | Not needed for unit tests |
| 4 | `w5_lcc_eval.py` | Add contiguous-recency, random, and annotated-evidence controls | Required for new masks |
| 5 | `test_week5.py`, experiment commands | Run filler-free verification first, then evaluate 3B and 7B | Required |

## 0. Setup and Result Isolation

Enter the project directory in the lab terminal. All sections below assume `week5/` as the working directory. This guide uses two new entrypoints throughout: `w5_hard_v2.py` and `w5_lcc_eval_v2.py`. Check the active branch and any uncommitted files first. If you already have local edits, keep them and merge this plan by function name.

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
printf 'Output directory: %s\n' "$RUN"
```

- Do not overwrite `data_hard/`, `data_hard_d/`, `results/cross_*`, or `results/lcc_eval_*`. When opening a new terminal, restore the same `RUN` path so repeated runs do not overwrite existing outputs.
- Retain the legacy results as "original-task diagnostics." Section 1 reads only the legacy tables. Both the revised task and LCC runs with updated visibility rules must use a new directory.
- `/scratch` may exist only on the original machine. When switching lab machines, verify `ls "$M7"/config.json` first. Keep outputs and data manifests inside the project directory.

**Create the two new entrypoints.** The commands below copy only if the destination file does not yet exist. Line numbers referenced for `w5_lcc_eval.py` in Sections 1, 3, and 4 point to the original file; apply the actual edits to its v2 copy. Edit the remaining shared modules per the checklist while preserving backward-compatible entrypoints.

```bash
cp -n w5_hard.py w5_hard_v2.py
cp -n w5_lcc_eval.py w5_lcc_eval_v2.py
```

<a id="recompute"></a>

## 1. Complete the CPU-Only Recomputation First

### 1.1 Fixing 2a and 2d

[`w5_lcc_eval.py` lines 109–162](https://github.com/ruaruascandy/efficient_attention_for_long_context_code/blob/088a986/week5/w5_lcc_eval.py#L109-L162) averages per-item PPL directly, which is heavily distorted by outlier rows. Report the first three metrics below in the main table (lower is better). `n_i` is `n_target_tokens`, excluding context and padding.

| Output field | Definition | Interpretation |
|---|---|---|
| `mean_nll` | `mean(nll_i)` | Equal weight per completion; primary ranking metric |
| `macro_ppl` | `exp(mean_nll)` | Geometric mean of per-item PPLs; ordering must match `mean_nll` |
| `corpus_ppl` | `exp(sum(n_i * nll_i) / sum(n_i))` | Equal weight per target token |
| `mean_item_ppl_legacy` | `mean(teacher_ppl)` | Only for reproducing legacy tables; never use to select the best method |

Keep `mean_token_acc` and explicitly note that it is averaged per sample. `teacher_exact` measures whether every position is predicted correctly given the ground-truth prefix and must not be called free-generation full-line success rate. When `--score generate` or `both` is not run, leave generation metrics empty (`None`).

### 1.2 Ready-to-Save Recomputation Script

Create `w5_reaggregate.py` under `week5/` and copy the entire code block below. It uses only the Python standard library. Its inputs are `per_item.csv` from a single LCC run and the human annotations. The script rejects duplicate rows, missing annotations, invalid numeric values, missing items across methods, and target-length mismatches. If rows are missing, inspect `skipped` in `metrics.json` first; do not backfill with zeros.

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

Run the recomputation (no model weights required). This script uses the existing manual annotations to determine target types and reads `has_remote_evidence` from each run's CSV to determine the remote subset. Because `remote` overlaps with the other three categories, do not sum the counts of the four groups.

```bash
python w5_reaggregate.py results/lcc_eval_3b/per_item.csv "$RUN/legacy_3b"
python w5_reaggregate.py results/lcc_eval_7b/per_item.csv "$RUN/legacy_7b"
```

**When integrating back into the main program**, add `from w5_reaggregate import score_summary` to `w5_lcc_eval.py`. Inside `out.append({...})` in `aggregate_rows()`, remove the legacy `mean_ppl`, replace `mean_nll`, `mean_token_acc`, and `tf_exact_rate` with `**score_summary(rs)`, and preserve the existing generation metrics and selection cost fields. Call `score_summary` only when every row in the group has an NLL value. In pure `generate` mode, keep `n` and set all NLL-related fields to `None`. Remove duplicate keys so later legacy keys do not overwrite the new values. The legacy `paired_nll()` may be kept as a quick output after renaming `p_mcnemar` to `p_sign_raw`. After new runs, continue using the script above to produce full pairwise comparisons.

### 1.3 Recomputation Acceptance Values

Compare against the [3B per-item records](https://github.com/ruaruascandy/efficient_attention_for_long_context_code/blob/088a986/week5/results/lcc_eval_3b/per_item.csv) and [7B per-item records](https://github.com/ruaruascandy/efficient_attention_for_long_context_code/blob/088a986/week5/results/lcc_eval_7b/per_item.csv). All four rows below are `b128`, `fwd_first4`, with 30 items and 404 total target tokens per row. Keep `index=2417`.

| Model | Method | `mean_nll` | Legacy PPL | `macro_ppl` | `corpus_ppl` |
|---|---|---:|---:|---:|---:|
| 3B | distance | 1.7379 | 42.97 | 5.69 | 5.56 |
| 3B | learned | 1.8811 | 33.79 | 6.56 | 6.41 |
| 7B | distance | 1.6433 | 25.66 | 5.17 | 4.95 |
| 7B | learned | 1.8173 | 29.11 | 6.16 | 5.80 |

The legacy tables should produce `all=30`, `remote=27`, `noncopy_code=24`, `copy=3`, and `docstring=3`. The script orders A/B alphabetically by condition label, where `delta < 0` means A is better. If a pair appears in the reverse direction, swap wins/losses and negate the delta; the p-value remains unchanged.

- Across all 30 rows on 3B, `distance|b128|fwd_first4` vs. `baseline:local_global=64:first:4` should yield 24 wins and 6 losses, mean NLL difference ≈ −0.4106, two-sided sign-test `p ≈ 0.00143`.
- Holding `distance|b128` fixed on the 24 non-copy code rows and comparing with vs. without `first4`, adding `first4` gives 22 wins / 2 losses on 3B and 24 wins / 0 losses on 7B. This result reflects the legacy visibility rules and must be re-verified after the fix.
- These numbers are solely for validating the recomputation implementation. Prespecify primary comparisons and treat all other comparisons as exploratory. When making simultaneous significance claims across multiple tests, apply Holm correction within each prespecified comparison family. Report 3-row subsets descriptively only.


<a id="two-hop"></a>

## 2. Fixing the Two-Hop Generator and Evaluation

### 2.1 Why Regeneration Is Mandatory

The original task has two remote definitions, `a = d` and `b = a + p`. Local query A returns `b + q`, and query B returns `b - r`. Exactly when **variant is B and `p == r`**, the answer collapses to the initial value `d`. In that case, simply copying `d` also solves both original twins simultaneously. Do not discard query A of the same program just because `p == r`.

Legacy results can be joined by aligning `per_item.csv` with the corresponding `hard_test.jsonl` on `(source_file, id)`. Because `id` repeats across the `n` and `d` datasets, `source_file` must be preserved. When checking legacy data, flag cancellation with `variant == "B" and values[1] == values[3]` and assert that it agrees with `answer == d_value`. Under each naming scheme, you should find 102 cancelled items and 258 remaining items.

| After removing cancelled items (denominator 258 per cell) | 3B `n` | 3B `d` | 7B `n` | 7B `d` |
|---|---:|---:|---:|---:|
| Full correct | 9 | 15 | 22 | 5 |
| Cone + first4 correct | 8 | 19 | 20 | 9 |

This explains why the original aggregate advantage cannot be cited as evidence of two-hop compositional reasoning. Simply filtering the old dataset also has limitations: in the legacy data, both `p` and `r` took only values in `{1, 2}`, so once `p != r` is enforced, observing local `r` uniquely determines `p = 3 - r`. Filtered numbers are therefore diagnostic only.

### 2.2 Modifying `w5_hard.py`

Preserve the legacy generator entrypoint by copying it to `w5_hard_v2.py` first, and apply the edits below to the new file. Original function locations: [make_values](https://github.com/ruaruascandy/efficient_attention_for_long_context_code/blob/088a986/week5/w5_hard.py#L46-L51) and [build_base](https://github.com/ruaruascandy/efficient_attention_for_long_context_code/blob/088a986/week5/w5_hard.py#L150-L186).

**Design.** Each base program fixes variable names, fillers, target distance, `q`, and `r`, and emits 2 values of `d` × 2 values of `p` × 2 queries = 8 instances. Because `r` has three possible values, excluding `p == r` still leaves two valid values of `p`, and both appear in the data. With `d` in 2–4, `p, r` in 1–3, and `q` in 1–2, branch A reaches at most 9 and branch B reaches at least 0. The new task still has digit-distribution skew, so report per-branch answer histograms and simple guessing baselines.

**First edit:** replace `make_values()` and `build_base()`. Keep `assemble()`, `gold_gap()`, `fit_gap()`, and the other functions between them intact. In the dictionary returned by `assemble()`, add `"digit_p": [b_start + len(nd_b_line.encode()) - 2, b_start + len(nd_b_line.encode()) - 1],`. This byte offset assumes line B ends with a single digit followed by a newline, which the next step validates.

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

**Second edit:** wire in the new option and guarantee that original files cannot be overwritten.

1. Append `no_fillers: bool = False` to the signature of `generate_rows()`. Pass `no_fillers=no_fillers` wherever `build_base(...)` is called. Preserve the existing base-program-level train/test split logic.
2. Before `parse_args()` in `main()`, add `ap.add_argument("--no-fillers", action="store_true")`. Change `--out` to `type=Path, required=True`, and pass `no_fillers=a.no_fillers` into `generate_rows(...)`.
3. Set `exist_ok=False` on `a.out.mkdir(...)` so the output directory must be new. Update `manifest.json` to record `generator=w5_hard_v2.py`, `design=2d_x_2p_x_2queries`, `no_fillers`, the random seed rule, and per-split counts. In the filler-free version, `distance_target` is used only to align with the original program; label it uniformly as `clean` in analysis and do not interpret it as an actual 4,051-token separation.
4. Keep the interpreter label check, length check, and split-disjointness check in `validate()`. Call the newly added `validate_axes(rows)` below at the end of `validate()`, and place its definition before `main()`.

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

Run validation with standard `python`; `python -O` skips `assert` statements. These changes address numerical cancellation and "read only one variable" shortcuts. Queries A and B still share the same remote definitions, so this task cannot be used to claim that the model selects different remote evidence groups conditioned on the query.

### 2.3 Modifying `w5_cross_eval.py`

At [the `per_item` construction site](https://github.com/ruaruascandy/efficient_attention_for_long_context_code/blob/088a986/week5/w5_cross_eval.py#L214-L229), add the dictionary unpacking below (defaulting to empty strings for backward compatibility with legacy tasks). In `row_group()`, return `"clean"` when `layout == "clean"` before the existing checks.

```python
# Place inside the dictionary passed to per_item.append({ ... })
**{k: row.get(k, "") for k in (
    "base_program_id", "paired_layout_id", "pair_p_id", "query_pair_id",
    "layout", "d_value", "p_value", "q_value", "r_value", "p_slot",
    "distance_tokens", "far_evidence_tokens")},
```

The original `aggregate()` computes only `pair_id`. Keep it as the `d`-axis and add `p`-axis and query-axis statistics. Call the function below on the complete v2 records inside each `(source_file, mode, group)` and merge its return dictionary into that group's summary. If breaking down by A/B branch, compute the `d` and `p` axes separately per branch; compute the query axis only on complete groups containing both A and B.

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

- Call `axis_stats(rs, "pair_id", "d")`, `axis_stats(rs, "pair_p_id", "p")`, and `axis_stats(rs, "query_pair_id", "query")` separately. When writing CSVs, take the union of all record fields, or pad missing columns with empty strings for legacy tasks.
- `both_acc` requires both items in a pair to be answered correctly. `shift_acc` only checks whether the prediction difference tracks the input difference—if a model always predicts 1 less than the true answer, `shift_acc` still reaches 100%. Prioritize `both_acc`, and additionally report the proportion of base programs with all 8 instances solved correctly.
- Primary comparisons must use `base_program_id` as the pairing unit. For each base program, first compute the difference in mean accuracy across its 8 instances between two masks, then run a paired permutation test or compute a 95% bootstrap confidence interval resampled by base program. When comparing `n` vs. `d`, align on `paired_layout_id` and stratify resampling across the three distances. Legacy per-item McNemar tests are diagnostic only; never treat 8 instances derived from the same base program as 8 independent trials.
- With `--per-distance 60 --train-frac 0.5` across 3 distances, the test split for a single naming layout contains 90 base programs, 720 instances, and 360 pairs per axis (240 instances per distance). Report the actual completed count and any skip reasons. If rows drop out mid-run, fix the cause before aggregating rather than silently discarding incomplete pairs.


<a id="visibility"></a>

## 3. Fixing 2c: Unifying Candidate Scope and Local Visibility

### 3.1 Adopting a Fixed Completion Prefix

Existing [candidate exclusion](https://github.com/ruaruascandy/efficient_attention_for_long_context_code/blob/088a986/week5/w5_candidates.py#L66-L85) accumulates whole lines, whereas the original [sliding window](https://github.com/ruaruascandy/efficient_attention_for_long_context_code/blob/088a986/week3/w3_core.py#L136-L150) rolls by actual token position. `w5_model.token_nll()` reads logits starting at `ctx_len - 1`. When predicting the `k`-th target token, a 64-wide rolling window can directly attend to only `max(0, 65 - k)` original context tokens (excluding `first4` and selected remote evidence), which shrank to 37–58 tokens at the final step in the legacy data. This refers to single-layer direct visibility and does not exclude multi-layer indirect propagation.

**Recommended implementation.** Let `C = len(ctx_ids)`, `W = 64`, and `cut = max(0, C - W)`. Retain the standard causal sliding window before completion. Starting from position `C - 1` (which predicts the first target token), guarantee visibility of `[cut, C)` plus all previously emitted target tokens at every step. Primary controls and all selectors share this policy. Keep the original rolling window as a separate baseline.

| Region (half-open `[a, b)`) | Handling rule |
|---|---|
| `[0, 4)` | Reserved across all paired methods; only `first4` conditions add extra global edges. Positions already visible to the base sliding window are not masked out. |
| `[4, cut)` | Eligible remote positions for selection; charged by the union of actual token positions. |
| `[cut, C)` | Fixed visible local code; excluded from remote selection budget charges. |
| `[C, n)` | Target region; causally visible; excluded from evidence selection, random sampling, and window sizing. |

For example, with `C = 100` and `W = 64`, the local region is `36..99`. If a line occupies positions `33..38`, only positions `33`, `34`, and `35` are selectable, at a cost of 3. Positions `36`, `37`, and `38` already have local visibility. Neither exclude the entire line nor double-charge the entire line. Never use the ground-truth `len(tgt_ids)` to size the inference window.

### 3.2 Updating `prepare_context()` in `w5_candidates.py`

Add an optional keyword argument `remote_positions=None`. After `lines = context.splitlines()`, replace the original `local = ...` assignment while keeping the subsequent `tnames`, features, and candidate ranking intact, so legacy training and other entrypoints remain reproducible. On the new path, `local` denotes "lines with no chargeable remote positions"—which includes blank lines and lines residing solely in `[0, 4)`—so do not treat it as the true local token count.

```python
if remote_positions is None:
    local = set(C.local_window(tok, lines, local_tokens))
else:
    if len(remote_positions) != len(lines):
        raise ValueError("line/token mapping mismatch")
    local = {i for i, positions in enumerate(remote_positions) if not positions}
```

Add the function below to `w5_lcc_eval.py`. `line_token_positions()` is already imported from `w5_common`. Always use a single tokenization of the full context; never re-tokenize line by line to charge budget cost.

```python
def remote_map(tok, context, ctx_len, width):
    cut = max(0, ctx_len - width)
    positions = line_token_positions(tok, context)
    return [[t for t in line if 4 <= t < cut] for line in positions]
```

Update [the two call sites in `w5_lcc_eval.py`](https://github.com/ruaruascandy/efficient_attention_for_long_context_code/blob/088a986/week5/w5_lcc_eval.py#L205-L274) simultaneously:

1. After `split_target()` and the existing empty, boundary, and length checks pass, compute `remote = remote_map(tok, r["context"], len(ctx_ids), a.window)`. Delete the earlier statement that used `C.local_window` to determine `remote_evidence`. Convert 1-based human evidence line numbers to 0-based indices and determine the revised remote-evidence flag by checking whether `remote[i]` is non-empty. On missing annotations or out-of-range line numbers, raise an explicit error or mark as missing rather than treating them as having no evidence. The legacy grouping may be saved separately as `has_remote_evidence_v1`. Preserve the three fields `r["evidence_lines"]`, `r["copyable"]`, and `r["has_remote_evidence"]`.
2. Pass `remote` into the inference loop via `rows.append((r, ctx_ids, tgt_ids, remote))`, and update the unpacking site accordingly. Call `W5C.prepare_context(tok, r["context"], a.window, remote_positions=remote)`. Pass `remote` to `selected_condition_rows()`, replacing the previously untrimmed `line_positions`. Set both `--window` and `--local-tokens` to `64`, and raise an error in the v2 entrypoint if they are not equal.
3. In the existing `select_by_token_positions()`, insert `if not new_tokens: continue` immediately after `new_tokens = ...` so empty lines are never counted as selected evidence. Add `n_local_tokens=min(C, W)` and `n_eligible_lines=sum(bool(x) for x in remote)`; do not treat `len(prep["local_lines"])` as actual local coverage.
4. For the first round, you may keep the legacy `lcc_ranker_w5.json` fixed while recording `ranker_version` and noting that candidate rules changed. If refitting, pass the exact same position mapping and budget rules into `w5_rank_data.py`, and train/select parameters strictly on the original train/validation splits. Never fit on the 30 manually verified rows.

### 3.3 Updating `w5_masks.py` and the Inference Entrypoint

Place the following function in `w5_masks.py`. It adds edges in place on an existing boolean mask, where `True` indicates attendable positions. Callers must pass a freshly constructed mask so separate conditions cannot contaminate one another.

```python
def pin_context(mask, ctx_len, width=64):
    n = mask.shape[0]
    if not (1 <= ctx_len <= n and width > 0 and mask.shape == (n, n)):
        raise ValueError("invalid causal mask / context boundary")
    start = max(0, ctx_len - width)
    mask[ctx_len - 1:, start:ctx_len] = True
    return mask
```

Move the legacy logic of `mask_for_condition` in the v2 copy into `_base_mask_for_condition`, preserving its original parameters, and replace the outer function with the implementation below. Each condition explicitly signals prefix pinning via `pin`.

```python
def mask_for_condition(cond, n, device, window, ctx_len):
    m = _base_mask_for_condition(cond, n, device, window)
    if cond.get("pin", False):
        W5M.pin_context(m, ctx_len, window)
    return m
```

- Update the teacher-forcing call to `mask_for_condition(cond, n, device, a.window, len(ctx_ids))`.
- Inside `generate_line()`, update the callback to `lambda n: mask_for_condition(cond, n, device, window, len(ctx_ids))`. The pinned boundary is the pre-decoding context length, while `n` grows with generation.
- Current targets are at most 28 tokens long, so a 64-token window already fits the entire generated prefix. If longer targets require attending to all generated history, define and report that rule separately without exposing future tokens.
- After constructing the mask, log `connections=int(mask.sum().item())` and `readout_connections=int(mask[C-1:n-1].sum().item())`, where `C = len(ctx_ids)`. The latter covers exactly the `n - C` prediction positions, excluding the unused final logit. Boolean connection counts cannot be treated directly as GPU speedup factors.

<a id="baselines"></a>

## 4. Fixing 2b: Adding Matched Control Experiments

### 4.1 Separating Rolling Sliding Windows from Fixed-Prefix Conditions

Replace the hardcoded condition list at lines 254–272 of `w5_lcc_eval.py` with the table below, which defines the default configuration recommended by this guide. `B` is the remote budget cap; `K` is the actual number of unique tokens selected by `distance` on that sample under budget `B`. In the legacy `b128` run, `K` ranged from 109 to 128 with a mean of ~126.17.

| Condition | Count | `pin` | Role |
|---|---:|---|---|
| `full` | 1 | No | Full-attention reference |
| `window=W`, `local_global=W:first:4`, for `W` ∈ `{64, 128, 192}` | 6 | No | Standard contiguous rolling sliding windows; 128 and 192 match nominal budgets |
| `pinned64`, `pinned64_first4` | 2 | Yes | Fixed completion prefix with zero remote budget |
| `distance`, `lexical_v2`, `learned` × 2 budgets `B` × with/without `first4` | 12 | Yes | Selectors paired with and without `first4` |
| `recent_match` × 2 budgets `B` | 2 | Yes | Adds identical forward edges and `first4` on the `K` nearest contiguous remote positions |
| `random_match` × 2 budgets `B` × 3 seeds | 6 | Yes | Samples `K` random remote positions with `first4` fixed |
| `oracle_lines` × 2 budgets `B` | 2 | Yes | Uses only human-annotated remote lines + `first4` as a diagnostic reference |

Total: 31 conditions. Standard 128/192 sliding windows widen the local window across all rows and do not guarantee the same total connection count as sparse masks. **The primary recency control is `recent_match`**, which shares the exact local-prefix policy, `K`, `first4`, and forward-edge rule with `distance`; the two may still differ in full-sequence connection count because evidence positions differ. If a paper claims an equal-budget gain for `learned`, construct matched controls using `learned`'s own `K`.

### 4.2 Ready-to-Integrate Condition Builder

Add this to `w5_lcc_eval.py`. The function below applies to the default configuration in the table above; `r["evidence_lines"]` must remain a list of 1-based integers. It reuses `selected_condition_rows`, `W5C.select_by_token_positions`, and the existing baseline / non-baseline branches of `_base_mask_for_condition`.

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

In the inference loop, call `conditions = conditions_v2(prep, remote, len(ctx_ids), r, ranker, methods, a.budgets, a.variants, a.window)`. This default implementation always includes baselines and explicitly rejects `--no-baselines` on the v2 path; preserve the legacy `--no-baselines` behavior on the legacy entrypoint. The `w5_lcc_eval_v2.py` copy created in Section 0 is the entrypoint used in the commands below.

**Logging logic to update at the same time**

- Keep the existing `condition_label` formatting rule. The two pinned local controls above are labeled `pinned64|b0|fwd` and `pinned64_first4|b0|fwd_first4`, and the contiguous recency control is labeled `recent_match|b128|fwd_first4`. Random seeds are embedded in `method` so aggregation does not merge them together.
- Stop logging `window=64` uniformly for the 128/192 baselines. Parse the actual width from `cond["spec"]`, leaving width blank for `full`. Additionally log `pin`, `selected_tokens` (or its hash), `selected_cost`, `has_remote_evidence`, `connections`, and `readout_connections`.
- For the random control, average the three seeds' NLL per sample first, then run the paired test against `distance`. Do not treat 30 items as 90 independent items. Directly reusing the legacy `random_remote_mask(n, ...)` would sample across the full length including the target; the code above builds the pool strictly from the context and reuses the same draw throughout generation.
- `oracle_lines` follows "annotated lines only, nearest-to-farthest, skip lines exceeding the remaining budget." It bypasses the lexical candidate pool, but must never optimize ordering using the ground-truth target text. When a row has no remote annotated lines, retain an empty selection and flag it. It is a human-informed diagnostic reference constrained by annotation quality, budget, and model capacity, and is not guaranteed to score best.
- Write to `metrics.json`: protocol version, dataset and ranker hashes, model path, adapter, tokenizer, dtype, attention backend, full CLI command, random seeds, and skip reasons. The existing `aggregate_rows()` groups by the 4-tuple `(mask, method, budget, variant)`, so each condition must have a unique 4-tuple; if additional policies are enabled, include `pin` or group by `condition_label`.

### 4.3 Prespecified Primary Comparisons

| Research question | Pairing | Claim supported |
|---|---|---|
| Is remote-line selection worthwhile? | `distance + first4` vs. `recent_match + first4` at matched `K` | Whether remote position selection yields gains under this fixed-prefix policy |
| Does simply widening the window suffice? | `distance + first4` vs. `local_global` at width 128 / 192 | Performance difference relative to standard sliding windows at comparable nominal budgets |
| Is `first4` helpful? | Same method, same `B`, identical `selected_tokens`, with vs. without `first4` | Net change from retaining the first four prompt positions |
| Does learned ranking beat simple rules? | `learned` vs. `distance` and `lexical_v2` at the same `B` and `first4` | Ranking effectiveness under that budget cap (report actual cost alongside) |
| Is the bottleneck selection or model utilization? | `oracle_lines` vs. real selectors and `full` | Whether to prioritize improving candidate recall or model evidence utilization |

Fix two reporting denominators in the main table—the 24 non-copy code rows and all 30 rows—to avoid post-hoc cherry-picking of favorable subsets after changing the window rule. The legacy `remote=27` reflects the old rule; recompute the remote subset under the revised rule and report both the sample count and any changed IDs.


<a id="run"></a>

## 5. Testing and Experimental Execution Order

### 5.1 Pass These CPU Checks First

In [the existing test suite](https://github.com/ruaruascandy/efficient_attention_for_long_context_code/blob/088a986/week5/test_week5.py#L154-L201), the legacy generator test asserts 4 instances per base program. If preserving the legacy file, leave that assertion untouched and add separate v2 tests. The legacy `test_lcc_tokenization_and_selection_mask` checks whole-line exclusion and applies only to the legacy entrypoint; new tests should verify token-position sets.

Place the methods below inside an existing test class with access to `self.tok`. If editing the original file directly, remove `_v2` from the import name.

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
        # C=100, W=64. The last context position is 99.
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

Also verify the edge cases below. In particular, when `K = 0`, Python's `pool[-0:]` returns the entire list, so an empty list must be returned explicitly as in Section 4.

- [ ] Verify `remote_map` on a long line straddling `cut`. Removing the local region and the reserved `[0, 4)` region from the original line's token set must exactly equal the chargeable positions. Selected positions must never exceed the budget. When a short context has no remote positions, all selections must be exactly zero.
- [ ] Hold a `context` fixed and vary the content and length of `gt`. All real selectors' `selected_tokens` and random-control draws must stay identical. Toggling `first4` must not change selected evidence.
- [ ] Under the same condition, for prefix lengths `C`, `C + 1`, and `C + L`, each shorter mask must equal the top-left submatrix of the longer mask. Evidence is never re-selected during generation. `full` and an unmasked forward pass must agree within the original experiment's floating-point tolerance.
- [ ] For the same `paired_layout_id`, verify that `d, p, q, r, variant, answer` align across `n`, `d`, filler-free, and filler-bearing versions. Removing fillers changes variable numbering and distances, making it a simplified diagnostic; the filler-free group only needs to be generated once.
- [ ] Check actual `distance_tokens` and `far_evidence_tokens`. List the filler-free group separately. Check non-zero distances against the original `fit_gap` tolerance; if any item exceeds tolerance, report the specific ID rather than filtering items by model accuracy.
- [ ] Every sample must have 31 unique `condition_label` values. Under each budget, `recent_match` and all 3 `random_match` seeds must have `selected_cost` equal to `distance`'s actual `K`. Target lengths must match across all conditions. Record actual mask connection counts.
- [ ] Feed the recomputation script a duplicate record, a missing record, and a comparison with ties. The first two must raise errors, and ties must be excluded from the effective sample size of the sign test.

### 5.2 Generating v2 Data

The commands below assume `w5_hard_v2.py` and `w5_lcc_eval_v2.py` have been created and integrated as documented. `--no-fillers` is a **new** option added by this guide. Confirm `RUN` is non-empty in the same terminal first.

```bash
: "${RUN:?Please set RUN first}" "${M3:?Please set M3 first}" "${M7:?Please set M7 first}"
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

Each test file should contain 720 lines. Use `hard_train.jsonl` only for development and sanity checks, not for parameter training. `--limit 8` only verifies end-to-end execution and cannot estimate overall accuracy.

### 5.3 Run Filler-Free Full First Before Investing in Long-Distance Runs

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

**Deciding the next step.** First inspect `full` performance on A/B branches and paired both-correct accuracy along the `d` and `p` axes. Add diagnostic baselines for "always guess the most common dev-set digit," "copy `d`," and "output `b`." The latter two may use generator ground truth strictly for shortcut detection. Exceeding the 10% uniform guessing rate alone does not establish compositional reasoning.

- If filler-free `full` still fails broadly, verify the `print(result)` readout position, single-digit tokenization, variable names, and branch positions first. You may also compare `--style chat` on the dev split and test whether the model can compute `b` alone. Freeze the prompt once chosen; never use the test split to tune prompts.
- If the model solves both axes reliably on clean samples, proceed to the long-context comparison below. If only one model passes, the other may still be retained for capability-boundary analysis, but do not present its low score as evidence of attention-mechanism failure.
- To formally report paired differences between filler-free and long-distance runs on identical items, switch the block above to `hard_clean/hard_test.jsonl` and write to new `clean_test_3b` / `clean_test_7b` directories. Never pair dev-split clean scores with test-split long-context scores.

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

Each `(model, naming)` run should contain 720 × 8 = 5,760 per-item records. Compare selected positions and predictions between `cone_fwd_first4` and `gold_fwd_first4`; if their positions are identical, mark them as a consistency check rather than two independent successes.

### 5.4 Re-running LCC

First check `sample.jsonl` on the lab machine. This revision commits the [index and SHA-256 manifest](https://github.com/ruaruascandy/efficient_attention_for_long_context_code/blob/088a986/week4/manifests/lcc/LCC_Sample_Manifest.json), while the raw sample file is not stored at that path in the repository. If the lab copy is missing, restore the exact original 30 rows using Week 4's `lcc_sample.py` and the original manifest, verifying indices and content hashes; do not substitute a freshly drawn random 30-row sample. Legacy CSV recomputation does not require the raw sample file.

```bash
sample=../week4/results/lcc_sample_30/sample.jsonl
ann=../week4/annotations/lcc/LCC_Sample_Verification_ZH.csv
ranker=results/lcc_ranker_w5.json
ls -lh "$sample" "$ann" "$ranker" "$M3/config.json" "$M7/config.json"
wc -l "$sample"
```

Once all files are in place, run a small-sample smoke test on indices `186` and `2417`. This runs only 3B on 2 items (62 condition records) to confirm that extreme samples trigger no numerical anomalies.

```bash
lcc_args=(--sample "$sample" --annotations "$ann" --ranker "$ranker"
  --methods lexical_v2,distance,learned --budgets 64 128
  --variants fwd_first4 fwd --score nll --tokenizer bundled
  --window 64 --local-tokens 64 --dtype bfloat16 --attn sdpa)
python w5_lcc_eval_v2.py --model "$M3" "${lcc_args[@]}" \
  --indices 186 2417 --out "$RUN/lcc_smoke"
wc -l "$RUN/lcc_smoke/per_item.csv"
```

There should be 63 lines including the header. After confirming that all 31 conditions exist with unique labels, run both models.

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

Under the default configuration, each model should yield 30 × 31 = 930 records (931 lines including the header). `w5_reaggregate.py` outputs each random seed separately; when reporting the averaged random control, first average per-item NLL across the three seeds by `(index, budget)`, then run the paired test. Never average three p-values.

<a id="archive"></a>

## 6. Pre-Commit Checks

### 6.1 Troubleshooting Common Anomalies

| Symptom | Check first |
|---|---|
| Zero pairs in revised two-hop results | Verify whether `pair_id` includes both branch (`variant`) and `p_slot`; if each ID holds 4 rows, the legacy aggregator skips the entire group. |
| Legacy 3B `macro_ppl` is still `42.97` | Check whether `teacher_ppl` is still being averaged directly; average `teacher_nll` first, then exponentiate. |
| Total conditions < 31 | Check whether random seeds are encoded in `method`, whether the legacy script is still being run, or whether `learned` was omitted. |
| Prefix mismatch between teacher forcing and step-by-step readout under the same condition | Check whether the first readout starts at `C - 1`, and whether the random pool or local region shifts as the target grows. |
| 30 rows become 29 or fewer | Check `skipped`, actual tokenizer, target concatenation boundary, annotation IDs, and length limits; report skip reasons before finalizing the comparison set. |
| Actual `K` is smaller than budget `B` | Skipping a whole line that does not fit within the remaining budget is expected. Verify `recent_match` and `random_match` use `K`, not `B`. |

### 6.2 Artifacts to Archive

| Archived item | Minimum requirement |
|---|---|
| Legacy recomputation | `summary_by_subset.csv` and `paired_nll.csv` for both models; values pass Section 1.3 acceptance checks. |
| Revised two-hop results | New data manifest, generator version, per-item predictions, paired stats for both variables and queries, per-distance and per-branch breakdowns, and program-level confidence intervals. |
| Revised LCC results | Both PPL metrics, NLL, token accuracy, subset IDs, actual `K`, full-sequence and readout connection counts, and full pairwise comparison tables. |
| Reproducibility | `git rev-parse HEAD`, whether uncommitted changes exist, exact CLI commands, model versions, tokenizer, ranker, sample SHA-256, dependency versions, random seeds, and skipped samples with reasons. |

**Recommended three-commit sequence.** Put only the recomputation code and legacy-data verification in the first commit; the generator, masks, controls, and unit tests in the second; and the new experiment manifests and results in the third. Before committing, run `git status --short --ignored` to verify whether results are ignored. Stage only selected scripts, manifests, and summary files—never commit model weights, credentials, or raw third-party corpora.

**Scope of claims.** If only the paired gain from `first4` remains stable after correction, report that gain alone. Discuss the value of evidence selection only if `distance` or `learned` beats the `K`-matched recency and random controls. If the revised two-hop task improves only on shift direction (`shift_acc`), report input sensitivity and do not equate it to final computation accuracy. All legacy results may be retained as the basis motivating these corrections.


### 6.3 Validation Scope of This Document

All code blocks have been checked for Python or Bash syntax. The standalone recomputation script was tested with constructed CSVs covering PPL weighting, ties, missing rows, and duplicate rows. The 8 two-hop variants and 31 LCC conditions were verified on mock inputs, and the prefix masks were checked for causality using boolean arrays. Legacy acceptance values in this document were recomputed from the per-item records in the original commit. The v2 code has not yet been executed on the full repository, the real tokenizer, and lab GPUs. Run the checks in Section 5 before using any newly generated numbers for reporting.
