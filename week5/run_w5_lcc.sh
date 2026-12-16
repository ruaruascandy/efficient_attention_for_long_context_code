#!/usr/bin/env bash
# Week 5 workstream A: end-to-end LCC inference evaluation.
#
#   export MODEL=/data/models/Qwen2.5-Coder-3B-Instruct
#   bash run_w5_lcc.sh
# Optional:
#   METHODS=lexical_v2,distance,learned BUDGETS="64 128"
#   VARIANTS="fwd_first4 fwd" SCORE=nll TAG=lcc_eval ADAPTER=...
set -euo pipefail
: "${MODEL:?set MODEL to a local checkpoint path or a Hugging Face id}"

PY=${PY:-python}
TAG=${TAG:-lcc_eval}
OUT=${OUT:-results/$TAG}
mkdir -p "$OUT"

cd "$(dirname "$0")"

METHODS=${METHODS:-lexical_v2,distance}
BUDGETS=${BUDGETS:-64}
VARIANTS=${VARIANTS:-fwd_first4 fwd}
SCORE=${SCORE:-nll}
TOKENIZER=${TOKENIZER:-bundled}
RANKER=${RANKER:-results/lcc_ranker_w5.json}

ARGS=(--model "$MODEL" --methods "$METHODS" --budgets $BUDGETS
      --variants $VARIANTS --score "$SCORE" --tokenizer "$TOKENIZER" --out "$OUT")
if [[ "$METHODS" == *learned* ]]; then
  ARGS+=(--ranker "$RANKER")
fi
if [[ -n "${LIMIT:-}" ]]; then ARGS+=(--limit "$LIMIT"); fi
if [[ -n "${ADAPTER:-}" ]]; then ARGS+=(--adapter "$ADAPTER"); fi
if [[ -n "${MAX_TOKENS:-}" ]]; then ARGS+=(--max-tokens "$MAX_TOKENS"); fi
if [[ -n "${GEN_MAX_TOKENS:-}" ]]; then ARGS+=(--gen-max-tokens "$GEN_MAX_TOKENS"); fi
if [[ -n "${WINDOW:-}" ]]; then ARGS+=(--window "$WINDOW"); fi
if [[ -n "${LOCAL_TOKENS:-}" ]]; then ARGS+=(--local-tokens "$LOCAL_TOKENS"); fi

echo "+ $PY w5_lcc_eval.py ${ARGS[*]}"
"$PY" w5_lcc_eval.py "${ARGS[@]}" 2>&1 | tee "$OUT/run.log"
echo "Week 5 LCC run complete: $OUT"
