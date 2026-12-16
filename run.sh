#!/usr/bin/env bash
# One entry point for everything. Run it INSIDE node0 of the cluster, from the repo root:
#
#   docker compose up -d --build
#   docker compose exec -u student -w /home/student/work node0 bash
#   ./run.sh all
#
# Sub-commands:
#   serial     run the serial oracle once
#   fixed      run MPI Fixed once  (NP processes)
#   dynamic    run MPI Dynamic once (NP processes, CHUNK_SIZE rows per chunk)
#   compare    compare the last fixed/dynamic outputs against the oracle
#   test       run the unit + correctness tests
#   bench      serial + Fixed + Dynamic for every n in NP_LIST, REPEATS times -> results.csv
#   sweep      extension: Dynamic chunk-size sweep at NP processes            -> chunk_sweep.csv
#   summary    build benchmarks/results/summary.md from the CSV files
#   all        test + bench + sweep + summary
set -euo pipefail
cd "$(dirname "$0")"

[[ -f .env ]] && set -a && source .env && set +a

WIDTH="${WIDTH:-400}"
HEIGHT="${HEIGHT:-300}"
MAX_ITER="${MAX_ITER:-500}"
NP="${NP:-6}"
NP_LIST="${NP_LIST:-1 2 3 4 5 6}"
CHUNK_SIZE="${CHUNK_SIZE:-5}"
CHUNK_LIST="${CHUNK_LIST:-1 2 5 10 25 50}"
REPEATS="${REPEATS:-3}"
HOSTFILE="${HOSTFILE:-benchmarks/hosts}"

PY=python3
OUT=benchmarks/results
LOGS="$OUT/logs"
mkdir -p "$OUT" "$LOGS"

IMG_ARGS=(--width "$WIDTH" --height "$HEIGHT" --max-iter "$MAX_ITER")
MPI=(mpirun)
if [[ -f "$HOSTFILE" ]]; then
  MPI+=(--hostfile "$HOSTFILE" --map-by node)
fi

serial() {
  $PY -m src.serial.serial_mandelbrot "${IMG_ARGS[@]}" "$@" \
    --output "$OUT/serial_mandelbrot.npy" --png "$OUT/serial_mandelbrot.png"
}

fixed() {
  local n="$1"; shift
  "${MPI[@]}" -n "$n" $PY -m src.distributed.mpi_mandelbrot "${IMG_ARGS[@]}" "$@" \
    --output "$OUT/mpi_mandelbrot.npy" --png "$OUT/mpi_mandelbrot.png"
}

dynamic() {
  local n="$1" chunk="$2"; shift 2
  "${MPI[@]}" -n "$n" $PY -m src.distributed.mpi_dynamic_mandelbrot "${IMG_ARGS[@]}" "$@" \
    --chunk-size "$chunk" \
    --output "$OUT/mpi_dynamic_mandelbrot.npy" --png "$OUT/mpi_dynamic_mandelbrot.png"
}

compare_fixed()   { $PY -m src.compare "$OUT/serial_mandelbrot.npy" "$OUT/mpi_mandelbrot.npy"; }
compare_dynamic() { $PY -m src.compare "$OUT/serial_mandelbrot.npy" "$OUT/mpi_dynamic_mandelbrot.npy"; }

env_info() {
  {
    echo "date:      $(date -Iseconds)"
    echo "master:    $(hostname)"
    echo "mpirun:    $(mpirun --version | head -n 1)"
    echo "python:    $($PY --version 2>&1)"
    $PY -c 'import numpy, mpi4py, PIL; print("numpy:", numpy.__version__, "| mpi4py:", mpi4py.__version__, "| pillow:", PIL.__version__)'
    echo "cpu:       $(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2- | xargs) ($(nproc) cores visible per node)"
    echo "image:     ${WIDTH}x${HEIGHT}, max_iter=${MAX_ITER}"
    echo "hostfile:  $HOSTFILE"
    [[ -f "$HOSTFILE" ]] && sed 's/^/           /' "$HOSTFILE"
    echo "rank placement check (6 ranks, --map-by node):"
    "${MPI[@]}" -n 6 hostname | sort | uniq -c | sed 's/^/          /'
  } | tee "$OUT/cluster_info.log"
}

bench() {
  env_info
  rm -f "$OUT/results.csv"
  : > "$OUT/compare.log"
  for rep in $(seq 1 "$REPEATS"); do
    serial --csv "$OUT/results.csv" | tee "$LOGS/serial_r${rep}.log"
    for n in $NP_LIST; do
      fixed "$n" --csv "$OUT/results.csv" | tee "$LOGS/fixed_n${n}_r${rep}.log"
      echo "[fixed n=$n rep=$rep] $(compare_fixed)" | tee -a "$OUT/compare.log"
      dynamic "$n" "$CHUNK_SIZE" --csv "$OUT/results.csv" | tee "$LOGS/dynamic_n${n}_c${CHUNK_SIZE}_r${rep}.log"
      echo "[dynamic n=$n chunk=$CHUNK_SIZE rep=$rep] $(compare_dynamic)" | tee -a "$OUT/compare.log"
    done
  done
}

sweep() {
  rm -f "$OUT/chunk_sweep.csv"
  [[ -f "$OUT/serial_mandelbrot.npy" ]] || serial
  for rep in $(seq 1 "$REPEATS"); do
    fixed "$NP" --csv "$OUT/chunk_sweep.csv" | tee "$LOGS/sweep_fixed_n${NP}_r${rep}.log"
    echo "[sweep fixed n=$NP rep=$rep] $(compare_fixed)" | tee -a "$OUT/compare.log"
    for c in $CHUNK_LIST; do
      dynamic "$NP" "$c" --csv "$OUT/chunk_sweep.csv" | tee "$LOGS/sweep_dynamic_n${NP}_c${c}_r${rep}.log"
      echo "[sweep dynamic n=$NP chunk=$c rep=$rep] $(compare_dynamic)" | tee -a "$OUT/compare.log"
    done
  done
}

run_tests() {
  if $PY -c 'import pytest' 2>/dev/null; then
    $PY -m pytest -q tests/
  else
    $PY -m tests.test_partition
    $PY -m tests.test_correctness
  fi
}

case "${1:-all}" in
  serial)  serial ;;
  fixed)   fixed "$NP"; compare_fixed ;;
  dynamic) dynamic "$NP" "$CHUNK_SIZE"; compare_dynamic ;;
  compare) compare_fixed; compare_dynamic ;;
  test)    run_tests ;;
  bench)   bench ;;
  sweep)   sweep ;;
  summary) $PY -m benchmarks.summarize ;;
  all)     run_tests; bench; sweep; $PY -m benchmarks.summarize ;;
  *) echo "usage: $0 {serial|fixed|dynamic|compare|test|bench|sweep|summary|all}"; exit 1 ;;
esac
