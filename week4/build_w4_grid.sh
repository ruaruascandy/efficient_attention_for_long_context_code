#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

# Build the two-batch numbering grid for the Week-4 mask experiment.
# Run from week4/. This does not load model weights.
PYTHON="${PYTHON:-python}"
OUT_ROOT="${OUT_ROOT:-results/grid}"
B1_SEED="${B1_SEED:-20261208}"
B2_SEED="${B2_SEED:-20262208}"
BASE_COUNT="${BASE_COUNT:-90}"

for spec in "b1:${B1_SEED}" "b2:${B2_SEED}"; do
  batch="${spec%%:*}"
  seed="${spec##*:}"
  for naming in n d; do
    base="${OUT_ROOT}/${batch}/${naming}/original"
    "$PYTHON" w4_layout.py --bases "$BASE_COUNT" --seed-base "$seed" \
      --filler-prefix "$naming" --out "$base" --split-name test
    "$PYTHON" w4_layout_audit.py --data-dir "$base" --split layout_test \
      --out "$base/audit.json"
    "$PYTHON" w4_numbering.py --source "$base" --numbering defslot \
      --out "${OUT_ROOT}/${batch}/${naming}/defslot"
    "$PYTHON" w4_layout_audit.py --data-dir "${OUT_ROOT}/${batch}/${naming}/defslot" \
      --split layout_test --out "${OUT_ROOT}/${batch}/${naming}/defslot/audit.json"
    "$PYTHON" w4_numbering.py --source "$base" --numbering permuted \
      --out "${OUT_ROOT}/${batch}/${naming}/permuted"
    "$PYTHON" w4_layout_audit.py --data-dir "${OUT_ROOT}/${batch}/${naming}/permuted" \
      --split layout_test --out "${OUT_ROOT}/${batch}/${naming}/permuted/audit.json"
  done
done

# Mask audit uses a small source split; it checks the near-window identity before
# spending GPU time on 120,960 forwards.
"$PYTHON" w4_mask_audit.py --data-dir "${OUT_ROOT}/b1/n/original" --bases 3 \
  --out "${OUT_ROOT}/mask_audit_3bases.json"
"$PYTHON" w4_grid_data_audit.py --data-root "$OUT_ROOT" \
  --out "${OUT_ROOT}/data_audit.json"

echo "built ${OUT_ROOT}: 2 batches x 2 namings x 3 numberings"
