#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
PYTHON_BIN="${PYTHON_BIN:-python3}"
SUITE="${SUITE:-b3_benchmark/results/github_20260911_paired200}"
POLICIES=(frozen active_b_cost github_exact github_center github_center_exact github_common8 github_common9 github_free8 github_free9 github_p1_fixed github_p2_fixed github_p1_dynamic github_p2_dynamic github_tri_pool github_tri_stage github_tri_adaptive github_square_pool github_square_stage github_square_adaptive github_square_rr github_hybrid github_region github_route github_step github_region_route github_region_step github_route_step github_all github_bound_original github_bound_all github_guarded_all)
if [ ! -f "$SUITE/rows.json" ]; then
  "$PYTHON_BIN" -B -m b3_benchmark.benchmark --suite "$SUITE" --seed-start 812000 --seed-count 10 --workers 6 --policies "${POLICIES[@]}"
else
  echo "Completed suite exists: auditing saved results. Set SUITE to a new directory for a fresh run."
fi
if [ -d "$SUITE/runs" ]; then
  "$PYTHON_BIN" -B -m b3_benchmark.audit "$SUITE" --workers 6
else
  echo "Compact published results: raw action traces remain on the original machine; no new replay audit performed."
fi
"$PYTHON_BIN" -B -m b3_benchmark.report "$SUITE"
