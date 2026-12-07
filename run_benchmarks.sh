#!/usr/bin/env bash
set -euo pipefail

mkdir -p results

echo "=== Cluster Environment ===" | tee results/cluster_info.log
hostname | tee -a results/cluster_info.log
mpirun --version | head -n 2 | tee -a results/cluster_info.log
python3 --version | tee -a results/cluster_info.log

# Optional hostfile support: pass HOSTFILE=/path/to/hosts if needed
MPI_HOST_ARGS=""
if [[ -n "${HOSTFILE:-}" ]]; then
  MPI_HOST_ARGS="--hostfile ${HOSTFILE}"
fi

echo "=== Serial Oracle ==="
python3 serial_mandelbrot.py \
  --output results/serial_mandelbrot.npy \
  --png results/serial_mandelbrot.png | tee results/serial.log

: > results/compare.log

for n in 1 2 3 4 5 6; do
  echo "=== MPI Fixed (n=$n) ==="
  mpirun ${MPI_HOST_ARGS} -n "$n" python3 mpi_mandelbrot.py \
    --output results/mpi_mandelbrot.npy \
    --png results/mpi_mandelbrot.png | tee "results/fixed_n${n}.log"
  echo "[Fixed n=$n]" >> results/compare.log
  python3 compare.py results/serial_mandelbrot.npy results/mpi_mandelbrot.npy | tee -a results/compare.log

  echo "=== MPI Dynamic (n=$n) ==="
  mpirun ${MPI_HOST_ARGS} -n "$n" python3 mpi_dynamic_mandelbrot.py \
    --output results/mpi_dynamic_mandelbrot.npy \
    --png results/mpi_dynamic_mandelbrot.png | tee "results/dynamic_n${n}.log"
  echo "[Dynamic n=$n]" >> results/compare.log
  python3 compare.py results/serial_mandelbrot.npy results/mpi_dynamic_mandelbrot.npy | tee -a results/compare.log
done

echo "All logs, .npy arrays, and .png images saved in results/"
