# Failure Log (E5)

This log documents real failures encountered and resolved during development and cluster benchmarking.

---

## Failure 1: MPI Correctness Tests Failed on Windows MS-MPI (`CalledProcessError` exit code 2)

### Symptom
Running `python -m tests.test_correctness` on Windows failed immediately inside `test_mpi_variants_match_oracle` with:
```text
subprocess.CalledProcessError: Command '['C:\\Program Files\\Microsoft MPI\\Bin\\mpiexec.EXE',
'-n', '1', ..., '--output', '...\\f1.npy', '--png', '']' returned non-zero exit status 2.
```
Meanwhile, `tests/test_partition.py` and the non-MPI tests (`test_known_points`, `test_rows_are_independent`) passed.

### Hypotheses
1. `mpiexec.exe` on Windows drops or strips empty-string (`""`) CLI arguments when spawning the child Python process, causing `argparse` in `src.distributed.mpi_mandelbrot` to see `--png` with no value (`argument --png: expected one argument`).
2. Alternatively, `src.distributed.mpi_mandelbrot` might fail to import `src.serial` under `mpiexec` because of `cwd` or `PYTHONPATH`.

### Tests
- Tested running `mpi_mandelbrot.py` directly in PowerShell with `--png ""` vs `--png tmp.png`.
  - With `--png ""`: `argparse` exited with code 2 (`error: argument --png: expected one argument`).
  - With `--png tmp.png`: exited with code 0 and produced valid `.npy` and `.png`.
- Checked `Open MPI` (`mpirun` inside Docker `node0`) vs `MS-MPI` (`mpiexec.exe` on Windows): MS-MPI's command-line forwarder strips empty `""` tokens on Windows.

### Root cause
In `tests/test_correctness.py`, `_run_mpi()` passed `"--png", ""` to disable PNG writing during tests. Windows `mpiexec.exe` strips empty string arguments when constructing the child process command line, so Python's `argparse` received `--png` with no following argument and aborted with exit code 2.

### Fix
Updated `_run_mpi()` in `tests/test_correctness.py` to pass a valid temporary PNG path (`"--png", out_path.replace(".npy", ".png")`) inside the `tempfile.TemporaryDirectory()` context instead of an empty string.

### Verification
Re-ran `python -m tests.test_correctness` on Windows MS-MPI and `./run.sh test` inside the 3-node Open MPI Docker cluster (`node0`). All 8 tests (`test_even_split_300_rows_6_ranks`, `test_uneven_split_has_no_gaps_or_overlaps`, `test_more_ranks_than_rows`, `test_dynamic_chunks_cover_every_row_once`, `test_known_points`, `test_rows_are_independent`, `test_reference_oracle_is_reproducible`, `test_mpi_variants_match_oracle`) passed with exit code 0.

### AI use
Used AI assistance to diagnose the Windows `mpiexec` empty-argument stripping behavior and update `tests/test_correctness.py`.

---

## Failure 2: MPI Fixed at `n=3` and `n=5` Was Slower Than `n=2` on the Cluster

### Symptom
In the 3-node Open MPI cluster benchmarks (`benchmarks/results.csv`, 400x300, `max_iter=500`), adding more MPI processes in `MPI Fixed` made total runtime *worse* for `n=3` (median `4.22 s`) and `n=5` (median `4.42 s`) compared to `n=2` (median `2.19 s`).

### Hypotheses
1. Network communication overhead in `Gatherv` or SSH startup across `node0/node1/node2` increases with more processes.
2. Static horizontal row splitting assigns equal *row counts* but unequal *compute work*, concentrating the dense central Mandelbrot cardioid onto a single rank for odd process counts (`n=3`, `n=5`).

### Tests
- Instrumented `src/distributed/mpi_mandelbrot.py` with `MPI.Wtime()` around each rank's `compute_mandelbrot_rows()` call and gathered per-rank compute times and hostnames (`MPI.Get_processor_name()`) to `benchmarks/results/logs/`.
- Inspected `benchmarks/results/logs/fixed_n3_r1.log`:
  - `Rank 0 (node0)` `[0, 100)`: `0.9954 s`
  - `Rank 1 (node1)` `[100, 200)`: `4.2153 s`
  - `Rank 2 (node2)` `[200, 300)`: `0.7509 s`
  - `Rank imbalance`: `5.61x` (and `35.50x` at `n=6`).

### Root cause
Mandelbrot points inside the set never escape and always execute all `max_iter=500` iterations, and these points are concentrated in the middle rows `[100, 200)`. At `n=2`, the split at `row 150` divides the symmetric center evenly (`50%` each). At `n=3` and `n=5`, a single middle rank (`Rank 1` or `Rank 2`) receives almost the entire dense center alone (`>50%` of total work), bottlenecking the entire parallel run while outer ranks sit idle.

### Fix
Implemented dynamic Master-Worker scheduling (`src/distributed/mpi_dynamic_mandelbrot.py`) where `Rank 0` distributes small row chunks (`--chunk-size`, default `5`) on demand (`TAG_WORK` / `TAG_STOP`). Workers finishing cheap outer rows immediately pull additional chunks.

### Verification
Re-ran the full 3-repeat benchmark across `n=1..6` on the 3-node Open MPI cluster (`./run.sh bench` and `./run.sh sweep`). Worker compute imbalance at `n=6` dropped from `35.50x` (Fixed) to `1.05x` (Dynamic), and median runtime improved from `3.10 s` (`1.63x` speedup) to `1.63 s` (`3.11x` speedup), with `57/57` runs verified `identical` in `benchmarks/results/compare.log`.

### AI use
Used AI assistance to design the `MPI.Wtime()` per-rank instrumentation, implement `src/distributed/mpi_dynamic_mandelbrot.py`, and plot `docs/speedup.png`.
