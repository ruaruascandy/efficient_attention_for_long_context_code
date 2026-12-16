#!/usr/bin/env bash
# Week 5 data preparation and CPU-only linear ranker (no LLM inference/training).
#
#   bash run_w5_data.sh
# Optional: PY=python3.11 TAG=mytag N_SCAN=10000 START=0 ALLOW_MISSING_EXCLUDE=1
set -euo pipefail

PY=${PY:-python}
TAG=${TAG:-$(date +%Y%m%d_%H%M)}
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

run 00_unit "$PY" -m unittest -v test_week5

if [[ ! -f ../week4/results/lcc_sample_30/sample.jsonl ]]; then
  run 01_lcc_sample "$PY" ../week4/lcc_sample.py --n 30 --seed 20261207 \
    --out ../week4/results/lcc_sample_30
fi

run 02_dep_build "$PY" w5_dep_bench.py build \
  --sample ../week4/results/lcc_sample_30/sample.jsonl \
  --csv ../week4/annotations/lcc/LCC_Sample_Verification_ZH.csv \
  --out manifests/lcc/W5_Dependency_Benchmark_Dev.json \
  --out-jsonl "$OUT/w5_dep_bench_dev.jsonl" \
  --source lcc_validation
run 03_dep_audit "$PY" w5_dep_bench.py audit \
  --manifest manifests/lcc/W5_Dependency_Benchmark_Dev.json \
  --sample ../week4/results/lcc_sample_30/sample.jsonl \
  --csv ../week4/annotations/lcc/LCC_Sample_Verification_ZH.csv \
  --out "$OUT/w5_dep_audit_dev.json"

EXTRA=()
if [[ "${ALLOW_MISSING_EXCLUDE:-0}" == "1" ]]; then
  EXTRA+=(--allow-missing-exclude)
fi
run 04_rank_data "$PY" w5_rank_data.py --n "${N_SCAN:-10000}" --split test \
  --start "${START:-0}" --batch 100 --sleep 2 \
  --out results/lcc_rank_data_w5 "${EXTRA[@]}"
run 05_ranker "$PY" w5_ranker.py --data results/lcc_rank_data_w5 \
  --dep-manifest manifests/lcc/W5_Dependency_Benchmark_Dev.json \
  --dep-sample ../week4/results/lcc_sample_30/sample.jsonl \
  --out results/lcc_ranker_w5.json \
  --report docs/lcc/LCC_Ranker_v2.md

run 06_hard_data "$PY" w5_hard.py --distances 450 1646 4051 \
  --per-distance 60 --out data_hard
run 07_hard_data_d "$PY" w5_hard.py --distances 450 1646 4051 \
  --per-distance 60 --filler-prefix d --out data_hard_d

echo
echo "Week 5 data/ranker run complete: $OUT"
