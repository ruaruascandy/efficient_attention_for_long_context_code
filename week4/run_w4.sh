#!/usr/bin/env bash
# Week-4 step 1: frozen baseline on the paired counterfactual data.
#
#   export MODEL=/data/models/Qwen2.5-Coder-3B-Instruct
#   bash run_w4.sh
#
# Optional knobs:
#   PY=python3.11  TAG=mytag  PER_DISTANCE=60  TRAIN_FRAC=0.5
#   DISTANCES="450 1646 4051"  MODES="full,window=64,local_global=64:first:4,block=4,gold_union=64"
#   LIMIT=40   SKIP_GATE=1   NO_REACH=1
# Everything is logged under results/$TAG/.
set -euo pipefail

: "${MODEL:?set MODEL to a local checkpoint path or a Hugging Face id}"
PY=${PY:-python}
TAG=${TAG:-$(date +%Y%m%d_%H%M)}
PER_DISTANCE=${PER_DISTANCE:-60}
TRAIN_FRAC=${TRAIN_FRAC:-0.5}
DISTANCES=${DISTANCES:-450 1646 4051}
MODES=${MODES:-full,window=64,local_global=64:first:4,block=4,gold_union=64}
OUT="results/$TAG"
mkdir -p "$OUT"

run() {  # run <logname> <command...>
  local name=$1; shift
  echo
  echo "=== $name ==="
  echo "+ $*"
  "$@" 2>&1 | tee "$OUT/$name.log"
}

cd "$(dirname "$0")"

# 0. environment, 4D-mask pass-through, unit tests
run 00_lab_check   "$PY" ../week3/lab_check.py --model "$MODEL"
run 01_unit        "$PY" -m unittest -v test_week4

# 1. data: 4 instances per base program (2 twins x 2 query variants)
if [[ ! -f data/paired_test.jsonl ]]; then
  run 02_generate "$PY" w4_pair.py --distances $DISTANCES --per-distance "$PER_DISTANCE" \
      --train-frac "$TRAIN_FRAC" --out data
else
  echo
  echo "=== 02_generate ==="
  echo "using the committed data/paired_{train,test}.jsonl"
fi
run 03_audit     "$PY" w4_audit.py --data data/paired_all.jsonl --out "$OUT/audit.json"

# 2. readout gate on the Week-1 probe (prompt + 10-way digit surface)
if [[ "${SKIP_GATE:-0}" != "1" ]]; then
  run 04_gate "$PY" ../week3/w3_gate.py --model "$MODEL" --style completion --limit 40 \
      --out "$OUT/gate.json"
fi

# 3. quick full-attention sanity check on the new data (8 instances, ~1 min)
run 05_quick_full "$PY" w4_run.py --model "$MODEL" --data-dir data --split paired_test \
    --modes full --limit 8 --no-reach --out "$OUT/quick_full"

# 4. the frozen baseline: 4 controls + the gold_union=64 oracle reference
EXTRA=()
if [[ "${NO_REACH:-0}" == "1" ]]; then EXTRA+=(--no-reach); fi
run 06_frozen "$PY" w4_run.py --model "$MODEL" --data-dir data --split paired_test \
    --modes "$MODES" "${EXTRA[@]}" --out "$OUT/frozen"

# 5. paired analysis: twin-pair accuracy, flip rate, McNemar between modes
run 07_paired "$PY" w4_paired.py --per-item "$OUT/frozen/per_item.csv" --out "$OUT/frozen"

# 6. one-screen summary
echo
echo "=== summary ($OUT) ==="
for f in "$OUT/frozen/summary.csv" "$OUT/frozen/pair_summary.csv" "$OUT/frozen/mcnemar.csv"; do
  [[ -f $f ]] || continue
  echo
  echo "--- $(basename "$f") ---"
  cat "$f"
done

echo
echo "Bundle for the write-up:  tar czf week4_$TAG.tgz $OUT data/"
