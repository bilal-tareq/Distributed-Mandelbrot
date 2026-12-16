# Design: how the work is split

## The computation

For each pixel `(row, col)` we map to a complex number
`c = (x_min + col*dx) + i*(y_min + row*dy)`, start at `z = 0`, iterate `z = z*z + c`
up to `max_iter` times and store the iteration at which `|z| > 2` (or `max_iter`
if it never escapes). The result is an `int32` array of shape `(height, width)`.

* `int32`, not `uint8`: `max_iter = 500 > 255`, so `uint8` would overflow.
* Points **inside** the set never escape, so they always cost the full `max_iter`
  iterations. Points far outside escape after 1-3 iterations. That is why the cost
  per row is very uneven: rows through the middle of the image are expensive.

All three variants call the same function `compute_mandelbrot_rows(start_row, end_row, ...)`
in `src/serial/serial_mandelbrot.py`, always with **global** row indices. This is what makes
pixel-by-pixel equality with the oracle possible.

## Variant 1: Serial (oracle) - `src/serial/serial_mandelbrot.py`

One process computes rows `[0, height)`. Its output is the ground truth
(`data/reference/serial_400x300_iter500.npy`).

## Variant 2: MPI Fixed (static block split) - `src/distributed/mpi_mandelbrot.py`

`src/partition.py::get_row_range(rank, size, height)`:

```
base, rem = divmod(height, size)
start = rank*base + min(rank, rem)
count = base + (1 if rank < rem else 0)
```

* 300 rows / 6 ranks -> 50 rows each.
* If not divisible (e.g. 301 / 6) the first `rem` ranks get one extra row: no row lost, none duplicated (tested in `tests/test_partition.py`).
* Rank 0 computes its own rows too (otherwise one of 6 processes would sit idle).
* Results are collected with `comm.Gatherv` (variable counts and displacements, so uneven splits work).

**Problem:** rows have different costs, so equal *numbers* of rows are not equal *work*.
Ranks owning the middle rows finish last and everybody else waits (load imbalance).

## Variant 3: MPI Dynamic (Master-Worker) - `src/distributed/mpi_dynamic_mandelbrot.py`

```mermaid
sequenceDiagram
    participant M as Rank 0 (master)
    participant W1 as Worker 1
    participant W2 as Worker 2
    M->>W1: TAG_WORK rows [0,5)
    M->>W2: TAG_WORK rows [5,10)
    W2-->>M: rows [5,10) + block + compute time
    M->>W2: TAG_WORK rows [10,15)
    W1-->>M: rows [0,5) + block + compute time
    M->>W1: TAG_WORK rows [15,20)
    Note over M: ... until no chunks are left ...
    M->>W1: TAG_STOP
    M->>W2: TAG_STOP
```

* Rows are cut into chunks of `--chunk-size` rows (`make_chunks`). The master sends one chunk to each worker, then gives a new chunk to whichever worker answers first.
* Each reply carries `(start_row, end_row)`, so the master writes the block into the right place regardless of arrival order.
* A worker that got cheap rows simply comes back sooner and receives more chunks -> work evens out automatically.
* Cost: rank 0 only coordinates and computes nothing, so with `n` processes there are `n-1` workers. With `n=2` there is a single worker, which is why Dynamic is slower than Fixed at `n=2`.
* `n=1` is handled as a special case: the single process computes everything.

## How we define "imbalance"

`imbalance = max(compute_time) / min(compute_time)` over the ranks that compute
(all ranks for Fixed, workers only for Dynamic). It measures how evenly the
**computation** is spread. It does not include waiting or messaging time; that
is captured by the **total wall time** (`MPI.Wtime()` from a barrier before the
work until rank 0 has all the data), which is what speedup is computed from.

## Possible causes of a single wrong pixel (and how we rule them out)

| Cause | Guard |
| --- | --- |
| Off-by-one at a block boundary (`end` inclusive vs exclusive) | half-open ranges `[start, end)` everywhere + `tests/test_partition.py` |
| Using the local row index instead of the global one to compute `imag` | `compute_mandelbrot_rows` loops over global `row`; `test_rows_are_independent` |
| Ranks using different parameters | config is `bcast` from rank 0 |
| Blocks assembled in the wrong place | `Gatherv` displacements / `(start_row, end_row)` sent with every chunk |
| dtype mismatch / overflow | `int32` everywhere, checked by `compare.py` output |
