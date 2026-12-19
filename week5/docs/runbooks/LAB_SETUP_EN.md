# Week 5 Lab Runbook (Linux / GPU)

This runbook lists only the commands to be executed **going forward**. The current branch
retains the original protocol results and includes the corrected v2 programs; the commands
in this runbook reproduce the original results, and the new v2 experiments have not yet
been executed in this checkout.

> **2026-12-16 Revision:** The body of this runbook describes the original `088a986` protocol (the legacy `w5_hard.py`/`w5_lcc_eval.py`) and should be used only to reproduce historical results. For new experiments, use `w5_hard_v2.py`, `w5_lcc_eval_v2.py`, `w5_reaggregate.py`, and the updated shared modules, following the commands in the [Week 5 Experimental Correction Guide](../WEEK5_EXPERIMENT_CORRECTION_GUIDE_EN.md).

## 0. Environment and Code

Uses the same environment as Week 4 (see the [Week 4 runbook (Chinese)](../../../week4/docs/runbooks/LAB_SETUP_ZH.md)):

```bash
git clone -b week5 https://github.com/ruaruascandy/efficient_attention_for_long_context_code.git
cd efficient_attention_for_long_context_code
python3 -m venv ~/venvs/w5 && source ~/venvs/w5/bin/activate
pip install -U pip
pip install torch==2.6.0 --index-url https://download.pytorch.org/whl/cu124
pip install "transformers==4.57.1" "tokenizers==0.22.1" numpy huggingface_hub peft
cd week5
```

Obtain Qwen weights in the same way as in Week 4, for example:

```bash
export MODEL=$HOME/models/Qwen2.5-Coder-3B-Instruct
python -c "from huggingface_hub import snapshot_download; snapshot_download('Qwen/Qwen2.5-Coder-3B-Instruct', local_dir='$MODEL')"
python ../week3/lab_check.py --model "$MODEL"
```

## 1. Checks Requiring No Model Weights

```bash
python -m unittest -v test_week5
```

The test suite neither loads model weights nor trains parameters. Proceed only after it passes.

The contexts for the 30 manually verified LCC samples are not committed to the repository.
If they are not yet present on this machine:
```bash
python ../week4/lcc_sample.py --n 30 --seed 20261207 \
  --out ../week4/results/lcc_sample_30
```
(Uses Hugging Face datasets-server with fixed seed `20261207`; alternatively, copy
`week4/results/lcc_sample_30/sample.jsonl` directly from the Week 4 machine.)

## 2. Non-Copy Dependency Benchmark

First convert the 30 manually verified samples into the Week 5 dependency benchmark
(24 non-copy dependency rows):

```bash
python w5_dep_bench.py build \
  --sample ../week4/results/lcc_sample_30/sample.jsonl \
  --csv ../week4/annotations/lcc/LCC_Sample_Verification_ZH.csv \
  --out manifests/lcc/W5_Dependency_Benchmark_Dev.json \
  --out-jsonl results/w5_dep_bench_dev.jsonl \
  --source lcc_validation
python w5_dep_bench.py audit \
  --manifest manifests/lcc/W5_Dependency_Benchmark_Dev.json \
  --sample ../week4/results/lcc_sample_30/sample.jsonl \
  --csv ../week4/annotations/lcc/LCC_Sample_Verification_ZH.csv \
  --out results/w5_dep_audit_dev.json
```

### Optional: Extending the Non-Copy Dependency Benchmark

```bash
python w5_dep_bench.py sample --n 100 --scan 1500 --split test \
  --seed 20261216 --skip-docstring \
  --exclude-sample ../week4/results/lcc_sample_30/sample.jsonl \
  --out-dir results/w5_dep_sample_100
```

Manually fill in `results/w5_dep_sample_100/worksheet.csv`:
`verdict_target_ok` (yes/no), `verdict_copyable` (must be `no`),
`evidence_lines` (line numbers; separate multiple lines with `;` and ranges with `a-b`),
as well as `evidence_note`, `reviewer`, and `date`. Then pass the completed worksheet
as `--csv` to the next command:

```bash
python w5_dep_bench.py build \
  --sample results/w5_dep_sample_100/sample.jsonl \
  --csv results/w5_dep_sample_100/worksheet.csv \
  --out manifests/lcc/W5_Dependency_Benchmark_Test100.json \
  --out-jsonl results/w5_dep_bench_test100.jsonl \
  --source lcc_test
```

The benchmark manifest stores only context/target hashes and line-level labels;
`sample.jsonl` and `out-jsonl` contain raw contexts and are kept locally at runtime only.

## 3. Automatic Ranking Data and Linear Ranker

```bash
# Reuse Week 4's train/val/test split (873/201/199), rebuilding only the exact-identifier candidate pool
python w5_rank_data.py \
  --week4-data ../week4/results/lcc_rank_data_v2 \
  --out results/lcc_rank_data_w5
```

Week 5 does not rescan LCC: Week 4 already observed all 10,000 test rows, and Week 5's
exact-identifier pool is stricter, so resampling from `test` while excluding Week 4 data
would yield 0 rows. Instead, Week 5 directly reuses Week 4's `lcc_rank_data_v2` split:
`train`/`validation` retain only rows whose Week 5 candidate pool contains at least one
positive and one negative candidate; `test` retains all 199 source test rows, so rows
whose ground-truth evidence misses the new candidate pool remain in the final evaluation
denominator. Because this split was already observed in Week 4, Week 5 test numbers are
a re-test/diagnostic comparison. If `../week4/results/lcc_rank_data_v2` is not on this
machine, copy it from the Week 4 machine or rebuild it following the Week 4 runbook.

```bash
# Trains only a small linear ranker (CPU), not LLM/LoRA training
python w5_ranker.py \
  --data results/lcc_rank_data_w5 \
  --dep-manifest manifests/lcc/W5_Dependency_Benchmark_Dev.json \
  --dep-sample ../week4/results/lcc_sample_30/sample.jsonl \
  --out results/lcc_ranker_w5.json \
  --report docs/lcc/LCC_Ranker_v2.md
```

The output JSON also saves the fitted model (`features`/`mean`/`std`/`w`/`b`), which
`w5_lcc_eval.py --methods ...,learned --ranker results/lcc_ranker_w5.json` loads directly.

## 4. Harder Non-Saturated Task Data

```bash
python w5_hard.py --distances 450 1646 4051 --per-distance 60 --out data_hard
# Optional: filler-marked d naming control (matching Week 4's n/d contrast)
python w5_hard.py --distances 450 1646 4051 --per-distance 60 \
  --filler-prefix d --out data_hard_d
```

Each base program generates 4 instances (2 twins × 2 queries), and the train/test split
is performed by base program. Note: in this two-hop task, queries A and B only switch
between two local chains and both require the same two remote definitions; it tests
multi-hop remote evidence and attention sinks, not query-driven selection of different
remote evidence groups. The latter is the core work of Week 6.

## 5. End-to-End LCC Inference (Workstream A)

The command below loads the 3B model and runs forward inference. All conditions share the
same set of contexts and targets.

```bash
python w5_lcc_eval.py --model "$MODEL" \
  --methods lexical_v2,distance,learned \
  --ranker results/lcc_ranker_w5.json \
  --budgets 64 128 \
  --variants fwd_first4 fwd \
  --score nll --out results/lcc_eval_3b
```

- `--methods lexical_v2,distance` can be run before training the linear ranker; including `learned` requires passing `--ranker`.
- `--variants fwd_first4 fwd` provides both with- and without-`first:4`-sink variants; `back_first4` and `back` can be added as needed.
- By default, the `full`, `window=64`, and `local_global=64:first:4` baselines are run; pass `--no-baselines` to disable them.
- Remote evidence budgets are charged by the union of token positions in the full-context tokenization, so the actual number of selected tokens never exceeds `budget`.
- To also run greedy next-line generation (exact match / edit similarity), add `--score both --gen-max-tokens 64`; generation is much slower than teacher-forced scoring.
- Rows longer than `--max-tokens` (default `12288`) are skipped; `skipped` in `metrics.json` lists the reasons.
- If the tokenizer in the model weights directory differs from the bundled Qwen tokenizer, specify it via `--tokenizer <path>`; by default the bundled Qwen tokenizer is used (consistent with Weeks 3/4).

Outputs: `results/lcc_eval_3b/{per_item.csv,summary.csv,metrics.json}`.

## 6. Cross-Task / Cross-Model Validation (Workstream C)

Run the Week 5 two-hop task and the Week 3 needle task on Qwen 3B (using the bundled
Qwen tokenizer to keep the dataset's token-distance definition consistent):

```bash
python w5_cross_eval.py --model "$MODEL" \
  --tokenizer ../week3/_ref/tokenizer \
  --data data_hard/hard_test.jsonl \
  --masks "full,window=64,local_global=64:first:4,analyzer_fwd=64,analyzer_fwd_first4=64,cone_fwd=64,cone_fwd_first4=64,gold_fwd_first4=64" \
  --out results/cross_hard_3b

python w5_cross_eval.py --model "$MODEL" \
  --tokenizer ../week3/_ref/tokenizer \
  --data ../week3/data/needle_test.jsonl \
  --masks "full,window=64,local_global=64:first:4,analyzer_fwd=64,analyzer_fwd_first4=64,cone_fwd=64,cone_fwd_first4=64,gold_fwd_first4=64" \
  --out results/cross_needle_3b
```

Week 4 paired data can also be run with the same script (for example,
`--data ../week4/data_fillers_d/paired_test.jsonl`). For the two-hop task, the key
condition is `cone_fwd_first4=64` (all dependency-cone nodes + `first:4` sinks) against
`cone_fwd=64` (no sinks) and `analyzer_fwd_first4=64` (deepest leaf only, expected to
miss the intermediate remote definition).

`w5_cross_eval.py` includes the input file path as `source_file` in summary grouping, so
`data_hard/hard_test.jsonl` and `data_hard_d/hard_test.jsonl` are never merged even though
they share the same filename. The batch script `run_w5_cross.sh` includes the parent
directory name in its output subdirectory names so a second run never overwrites the first.

### Switching Model Families

```bash
export MODEL=$HOME/models/Qwen2.5-Coder-7B-Instruct
python w5_cross_eval.py --model "$MODEL" \
  --tokenizer ../week3/_ref/tokenizer \
  --data data_hard/hard_test.jsonl \
  --masks "full,window=64,local_global=64:first:4,cone_fwd_first4=64,cone_fwd=64" \
  --out results/cross_hard_7b

export MODEL=/path/to/Llama-3.2-3B-Instruct
python w5_cross_eval.py --model "$MODEL" \
  --data data_hard/hard_test.jsonl \
  --masks "full,window=64,local_global=64:first:4,cone_fwd_first4=64,cone_fwd=64" \
  --out results/cross_hard_llama3b
```

When `--tokenizer` is omitted, the tokenizer stored in the model directory is loaded.
The script first verifies that digits `0`–`9` are each single tokens; if a model's
tokenizer fails this check, it raises an error immediately, and you must switch to a
model that supports 10-way single-token digit readout. Token distances for the same code
may vary across tokenizers; the results record the actual `n_tokens` and `gold_gap`.

Optional PEFT adapter: add `--adapter /path/to/adapter` to any command.

## 7. Output Directories

| Command | Primary outputs |
|---|---|
| `w5_dep_bench.py build` | `manifests/lcc/W5_Dependency_Benchmark_*.json`; optional local `results/w5_dep_bench_*.jsonl` |
| `w5_rank_data.py` | `results/lcc_rank_data_w5/{train,val,test}.jsonl`, `manifest.json` |
| `w5_ranker.py` | `results/lcc_ranker_w5.json`, `docs/lcc/LCC_Ranker_v2.md` |
| `w5_lcc_eval.py` | `results/<tag>/{per_item.csv,summary.csv,metrics.json}` |
| `w5_cross_eval.py` | `results/<tag>/{per_item.csv,summary.csv,metrics.json,paired_vs_full.csv,paired_sink.csv}` |

The repository `.gitignore` ignores `results/`; when archiving, follow Week 4's practice
by using `git add -f` explicitly or committing only manifests and reports.

## 8. Pre-Run Checklist

- [ ] `python -m unittest -v test_week5` passes.
- [ ] `week4/results/lcc_sample_30/sample.jsonl` exists (or has been regenerated with the fixed seed).
- [ ] The benchmark manifest has been generated and passed `w5_dep_bench.py audit`.
- [ ] `../week4/results/lcc_rank_data_v2/{train,val,test}.jsonl` exists (Week 5 reuses this split).
- [ ] The `w5_rank_data.py` output directory contains `train/val/test.jsonl` and `manifest.json`.
- [ ] Run at least `--methods lexical_v2,distance` first; add `learned` once the ranker is ready.
- [ ] If GPU memory is insufficient on long contexts, reduce `--limit` or lower `--max-tokens` first, and record any skipped rows.
- [ ] Record the model path, tokenizer path, environment versions, and exact commands; the scripts write these into `metrics.json` / per-item outputs.
