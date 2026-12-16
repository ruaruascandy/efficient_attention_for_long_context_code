#!/usr/bin/env bash
# Week 5 workstream C: cross-task / cross-model mask evaluation.
#
#   export MODEL=/data/models/Qwen2.5-Coder-3B-Instruct
#   TOKENIZER=../week3/_ref/tokenizer bash run_w5_cross.sh
# Optional:
#   TAG=cross_hard DATA="data_hard/hard_test.jsonl"
#   MASKS="full,window=64,local_global=64:first:4,cone_fwd=64,cone_fwd_first4=64"
#   TOKENIZER="" (unset-style empty value) to load the model's own tokenizer.
set -euo pipefail
: "${MODEL:?set MODEL to a local checkpoint path or a Hugging Face id}"

PY=${PY:-python}
TAG=${TAG:-cross}
OUT=${OUT:-results/$TAG}

cd "$(dirname "$0")"
mkdir -p "$OUT"

# Default to the bundled Qwen tokenizer because Week-3/4/5 task distances
# were calibrated with it. Set TOKENIZER="" to load the model's tokenizer.
TOKENIZER=${TOKENIZER-../week3/_ref/tokenizer}
MASKS=${MASKS:-full,window=64,local_global=64:first:4,analyzer_fwd=64,analyzer_fwd_first4=64,cone_fwd=64,cone_fwd_first4=64,gold_fwd_first4=64}

run_data() {  # run_data <name> <data-file> <out-dir>
  local name=$1 data=$2 out=$3
  mkdir -p "$out"
  local args=(--model "$MODEL" --data "$data" --masks "$MASKS" --out "$out")
  if [[ -n "$TOKENIZER" ]]; then args+=(--tokenizer "$TOKENIZER"); fi
  if [[ -n "${ADAPTER:-}" ]]; then args+=(--adapter "$ADAPTER"); fi
  if [[ -n "${DTYPE:-}" ]]; then args+=(--dtype "$DTYPE"); fi
  if [[ -n "${ATTN:-}" ]]; then args+=(--attn "$ATTN"); fi
  if [[ -n "${LIMIT:-}" ]]; then args+=(--limit "$LIMIT"); fi
  if [[ -n "${MAX_TOKENS:-}" ]]; then args+=(--max-tokens "$MAX_TOKENS"); fi
  echo "+ $PY w5_cross_eval.py ${args[*]}"
  "$PY" w5_cross_eval.py "${args[@]}" 2>&1 | tee "$out/run.log"
}

if [[ -n "${DATA:-}" ]]; then
  read -r -a data_files <<< "$DATA"
  for data in "${data_files[@]}"; do
    # Include the parent directory so data_hard/hard_test.jsonl and
    # data_hard_d/hard_test.jsonl never share an output directory.
    name="$(basename "$(dirname "$data")")_$(basename "$data" .jsonl)"
    run_data "$name" "$data" "$OUT/$name"
  done
else
  if [[ -f data_hard/hard_test.jsonl ]]; then
    run_data hard data_hard/hard_test.jsonl "$OUT/hard"
  else
    echo "missing data_hard/hard_test.jsonl; run w5_hard.py first" >&2
    exit 1
  fi
  if [[ -f ../week3/data/needle_test.jsonl ]]; then
    run_data needle ../week3/data/needle_test.jsonl "$OUT/needle"
  fi
fi

echo "Week 5 cross-task run complete: $OUT"
