#!/usr/bin/env bash
set -euo pipefail

mkdir -p results

HOSTFILE_PATH="${HOSTFILE:-hosts}"
MPI_HOST_ARGS=""
if [[ -f "${HOSTFILE_PATH}" ]]; then
  MPI_HOST_ARGS="--hostfile ${HOSTFILE_PATH} --map-by node"
fi

{
  echo "=== Cluster Environment ==="
  echo "Master hostname: $(hostname)"
  mpirun --version | head -n 3
  python3 --version
  if [[ -f "${HOSTFILE_PATH}" ]]; then
    echo "Hostfile (${HOSTFILE_PATH}):"
    cat "${HOSTFILE_PATH}"
  fi
} | tee results/cluster_info.log

echo "Open MPI Cluster (3 nodes: node0, node1, node2 in Docker)" > results/environment_note.txt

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

echo "All cluster logs, .npy arrays, and .png images saved in results/"
