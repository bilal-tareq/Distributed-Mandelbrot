#!/usr/bin/env bash
# Generate the sample (100x100) and reference oracle (400x300) datasets.
# Mandelbrot has no external dataset; everything is generated deterministically.
set -euo pipefail
cd "$(dirname "$0")/.."

PY="${PYTHON:-python3}"

mkdir -p data/sample data/reference

echo "Generating sample dataset (100x100, max_iter=200)..."
"$PY" -m src.serial.serial_mandelbrot \
  --width 100 --height 100 --max-iter 200 \
  --output data/sample/sample_100x100.npy \
  --png    data/sample/sample_100x100.png

echo "Generating reference oracle (400x300, max_iter=500)..."
"$PY" -m src.serial.serial_mandelbrot \
  --width 400 --height 300 --max-iter 500 \
  --output data/reference/serial_400x300_iter500.npy \
  --png    data/reference/serial_400x300_iter500.png

echo "Done: data/sample/ and data/reference/ are ready."
