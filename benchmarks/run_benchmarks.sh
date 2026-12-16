#!/usr/bin/env bash
# Wrapper matching the rubric's benchmarks/run_benchmarks.sh path.
# Runs the full benchmark + chunk-size sweep + summary, and copies results.csv
# to benchmarks/results.csv so both paths stay in sync.
set -euo pipefail
cd "$(dirname "$0")/.."

./run.sh bench
./run.sh sweep
./run.sh summary

cp -f benchmarks/results/results.csv benchmarks/results.csv
cp -f benchmarks/results/chunk_sweep.csv benchmarks/chunk_sweep.csv

echo "Saved benchmarks/results.csv and benchmarks/results/summary.md"
