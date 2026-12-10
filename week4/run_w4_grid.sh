#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

# Run 120,960 frozen forwards: 2 batches x 2 naming x 3 numbering x 7 modes x 1,440 rows.
# Example: MODEL=$HOME/models/qwen25coder3b bash run_w4_grid.sh
# Split by BATCHES / NAMINGS / NUMBERINGS when using several cards.
PYTHON="${PYTHON:-python}"
MODEL="${MODEL:?set MODEL to the local Qwen2.5-Coder-3B-Instruct directory}"
OUT_ROOT="${OUT_ROOT:-results/grid_runs}"
DATA_ROOT="${DATA_ROOT:-results/grid}"
NO_REACH="${NO_REACH:-1}"
BATCHES="${BATCHES:-b1 b2}"
NAMINGS="${NAMINGS:-n d}"
NUMBERINGS="${NUMBERINGS:-original defslot permuted}"
MODES="full,window=64,local_global=64:first:4,analyzer_fwd=64,analyzer_back=64,analyzer_fwd_first4=64,analyzer_back_first4=64"
EXTRA=()
if [[ "$NO_REACH" == "1" ]]; then EXTRA+=(--no-reach); fi

for batch in $BATCHES; do
  for naming in $NAMINGS; do
    for numbering in $NUMBERINGS; do
      data="${DATA_ROOT}/${batch}/${naming}/${numbering}"
      out="${OUT_ROOT}/${batch}/${naming}/${numbering}"
      echo "=== ${batch}/${naming}/${numbering} ==="
      "$PYTHON" w4_run.py --model "$MODEL" --data-dir "$data" --split layout_test \
        --modes "$MODES" --out "$out" "${EXTRA[@]}"
    done
  done
done
