# Distributed Mandelbrot (MPI on a 3-node Docker cluster)

## The problem

Computing a Mandelbrot image means iterating `z = z*z + c` for every pixel, and the cost per
pixel varies wildly: points inside the set run the full `max_iter` iterations, points outside
escape after a few. We distribute the rows over an Open MPI cluster, check that the result is
**identical pixel by pixel** to a serial oracle, and show that a static split suffers from load
imbalance which a dynamic Master-Worker scheme fixes.

## Repository layout

```
.
├── docker-compose.yml        # the 3-node cluster (node0, node1, node2) used for every result here
├── docker/                   # Dockerfile + entrypoint.sh of the cluster image (Open MPI 4.1.4, mpi4py, NumPy, Pillow)
├── src/
│   ├── serial/serial_mandelbrot.py           # oracle + shared compute_mandelbrot_rows()
│   ├── distributed/mpi_mandelbrot.py         # MPI Fixed  (static block split, bcast + Gatherv)
│   ├── distributed/mpi_dynamic_mandelbrot.py # MPI Dynamic (Master-Worker, chunked rows)  <- our extension
│   ├── partition.py                          # get_row_range() / make_chunks()  (pure Python, unit tested)
│   ├── compare.py                            # pixel-by-pixel check (numpy.array_equal)
│   └── results_csv.py                        # every run appends one row to a CSV
├── data/reference/           # committed oracle output (400x300, max_iter=500) used by the tests
├── tests/                    # partition unit tests + MPI-vs-oracle correctness tests
├── benchmarks/
│   ├── hosts                 # Open MPI hostfile: node0/1/2, slots=2 each
│   ├── summarize.py          # CSV -> summary.md (median of repeats)
│   └── results/              # results.csv, chunk_sweep.csv, summary.md, compare.log, cluster_info.log, logs/, .npy/.png
├── docs/                     # cluster.md (how the cluster works), design.md (split strategies, protocol)
├── run.sh                    # single entry point inside node0: test | bench | sweep | summary | all
├── Makefile                  # host-side shortcuts: make up / test / bench / sweep / all / down
├── requirements.txt
└── .env.example              # image size, max_iter, process counts, chunk sizes
```

## How to run

### 1. Start the cluster (on your machine, from the repo root)

```bash
docker compose up -d --build      # first time builds the image; later runs reuse it
docker compose ps                 # node0, node1, node2 must all be "healthy"
```

### 2. Run everything inside node0

```bash
docker compose exec -u student -w /home/student/work node0 bash
# now you are in Linux: student@node0:~/work$
./run.sh test        # unit tests + MPI correctness tests (~1 min)
./run.sh fixed       # one MPI Fixed run, 6 ranks on 3 nodes, + compare
./run.sh dynamic     # one MPI Dynamic run, 6 ranks on 3 nodes, + compare
./run.sh all         # tests + full benchmark (n=1..6, 3 repeats) + chunk sweep + summary
exit
```

Or from the host in one line: `make up` then `make all` (needs `make`; on Windows use the commands above).

### 3. Single commands (inside node0)

```bash
python3 -m src.serial.serial_mandelbrot
mpirun --hostfile benchmarks/hosts --map-by node -n 6 python3 -m src.distributed.mpi_mandelbrot
mpirun --hostfile benchmarks/hosts --map-by node -n 6 python3 -m src.distributed.mpi_dynamic_mandelbrot --chunk-size 5
python3 -m src.compare benchmarks/results/serial_mandelbrot.npy benchmarks/results/mpi_mandelbrot.npy
python3 -m src.compare benchmarks/results/serial_mandelbrot.npy benchmarks/results/mpi_dynamic_mandelbrot.npy
```

### 4. Stop

```bash
docker compose down
```

> [!NOTE]
> `chmod`, `./run.sh`, `mpirun`, `python3` are Linux commands: run them **inside node0**, not in
> Windows PowerShell. Without Docker you can still run the code locally with
> `pip install -r requirements.txt` and `mpiexec -n 6 python -m src.distributed.mpi_mandelbrot`
> (MS-MPI on Windows), but that is a single machine, not the cluster.

## Results (cluster: 3 nodes, Open MPI 4.1.4, 400x300, `max_iter=500`)

Environment: [`benchmarks/results/cluster_info.log`](benchmarks/results/cluster_info.log) — 6 ranks
placed 2 per node with `--map-by node`. Every number below is the **median of 3 repeats**, taken from
[`results.csv`](benchmarks/results/results.csv) / [`chunk_sweep.csv`](benchmarks/results/chunk_sweep.csv)
by [`summarize.py`](benchmarks/summarize.py); per-run outputs are in [`benchmarks/results/logs/`](benchmarks/results/logs).

### Correctness

All 57 MPI runs (Fixed and Dynamic, n = 1..6, every chunk size, 3 repeats) print `identical`
against the serial oracle: [`benchmarks/results/compare.log`](benchmarks/results/compare.log).
`./run.sh test` also checks Fixed and Dynamic (n = 1..4, chunk 1/4/50) on a 60x37 image whose
height is not divisible by the rank count.

### Time and speedup (serial median = 5.06 s)

| n | Fixed time (s) | Fixed speedup | Fixed imbalance | Dynamic time (s) | Dynamic speedup | Dynamic imbalance |
|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| 1 | 5.01 | 1.01x | 1.00x | 3.71 | 1.36x | 1.00x |
| 2 | 2.19 | 2.31x | 1.02x | 7.18 | 0.71x | 1.00x |
| 3 | 4.22 | 1.20x | 5.61x | 3.03 | 1.67x | 1.00x |
| 4 | 2.12 | 2.39x | 9.11x | 2.61 | 1.94x | 1.02x |
| 5 | 4.42 | 1.14x | 22.26x | 1.96 | 2.58x | 1.02x |
| 6 | 3.10 | 1.63x | 35.50x | **1.63** | **3.11x** | **1.05x** |

*Speedup = serial median / MPI median. Imbalance = max / min compute time over the ranks that compute
(all ranks for Fixed, workers only for Dynamic) — it measures how evenly the **computation** is spread,
not idle or messaging time; that is reflected in the total time.*

### What the numbers show

* **Load imbalance is real and measured, not assumed.** With Fixed at n=6, the ranks owning the middle
  rows `[100,200)` compute ~35x longer than those owning the edges (see `logs/fixed_n6_r*.log`).
  Fixed only speeds up when the cut happens to split the expensive middle evenly: n=2 (cut at row 150)
  and n=4 (cuts at 75/150/225) are fast; n=3 and n=5 put the whole middle on one rank and are *slower*
  than n=2.
* **Dynamic fixes it.** Workers that get cheap rows come back sooner and receive more chunks, so all
  workers finish within ~5% of each other and time keeps decreasing with n (3.11x at n=6 vs 1.63x for Fixed).
* **Dynamic loses at n=2** because rank 0 is only a coordinator: one worker does all the work, plus messaging.
* **Limits of this cluster:** the three "nodes" are containers on one laptop (AMD Ryzen 5 7520U, 8 logical
  cores), so 6 ranks compete for the same CPU, network traffic never leaves memory, and timings are noisy
  between repeats (hence medians). On real separate machines we expect higher speedups and higher
  communication cost.

## Our extension: dynamic Master-Worker scheduling + chunk-size study

The lab only covered static splitting. We added a dynamic scheduler
([`mpi_dynamic_mandelbrot.py`](src/distributed/mpi_dynamic_mandelbrot.py), protocol in
[`docs/design.md`](docs/design.md)) and studied **how the chunk size trades load balance against
message overhead** (n=6, 3 repeats, `./run.sh sweep`):

| Variant | Chunk (rows) | Chunks handed out | Time (s) | Imbalance |
|:-:|:-:|:-:|:-:|:-:|
| Fixed | – | 6 blocks of 50 | 7.87 | 28.39x |
| Dynamic | 1 | 300 | 3.64 | 1.06x |
| Dynamic | 2 | 150 | 4.23 | 1.03x |
| Dynamic | 5 | 60 | 3.75 | 1.02x |
| Dynamic | 10 | 30 | 3.97 | 1.11x |
| Dynamic | 25 | 12 | 3.88 | 1.40x |
| Dynamic | 50 | 6 | 7.06 | 13.41x |

*(This sweep ran while the laptop was more loaded than during the main benchmark, so absolute times are
higher than in the table above; compare rows within this table only.)*

* **Small chunks (1–10 rows)** keep the imbalance near 1.0x. On this cluster the extra messages are cheap
  (virtual network), so even chunk=1 is not penalised much.
* **Large chunks** bring the imbalance back: with chunk=50 there are only 6 chunks for 5 workers, which is
  essentially a static split again (13x imbalance, about as slow as Fixed).
* We use **chunk=5** as default: balanced (1.02x) with 60 messages instead of 300.

## Status

| Item | State |
| --- | --- |
| Serial oracle, MPI Fixed, MPI Dynamic | done, identical on every run |
| Cluster from `docker compose up` in this repo | done (`docker-compose.yml`, `docker/`) |
| Tests (`tests/`) | pass in the cluster and on Windows MS-MPI |
| Benchmarks with saved raw data | done (`benchmarks/results/`) |
| Extension (dynamic + chunk-size study) | done |
| Every teammate commits from their own account | **pending — see `CONTRIBUTIONS.md`** |

More detail: [`docs/cluster.md`](docs/cluster.md) (what the cluster is and how it works),
[`docs/design.md`](docs/design.md) (split strategies, Master-Worker protocol, pixel-mismatch causes).
