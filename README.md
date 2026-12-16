# Distributed Mandelbrot (MPI on a 3-Node Docker Cluster)

## 1. Problem Statement

Computing a Mandelbrot set image requires iterating $z = z^2 + c$ for every pixel, and the compute cost per pixel varies dramatically: points outside the set escape in 1–5 iterations while interior points run the full `max_iter` iterations. We distribute row computation across a 3-node Open MPI Docker cluster, verify **pixel-by-pixel equivalence** against a serial oracle, demonstrate static load imbalance, and resolve it with a dynamic Master-Worker scheduler.

---

## 2. Team & Contributions

See [`CONTRIBUTIONS.md`](CONTRIBUTIONS.md) for the role breakdown and Git workflow instructions.

---

## 3. Live Demo & Web Dashboard

- **Online Gradio Space (lightweight Serial + Cluster Benchmarks):** https://huggingface.co/spaces/Bilal340R/project
- **Local Full-Stack Dashboard (Vue 3 + Django REST, runs Serial / MPI Fixed / MPI Dynamic):**
  ```powershell
  # Terminal 1 (Backend)
  python backend/manage.py runserver 8000
  # Terminal 2 (Frontend)
  cd frontend && npm run dev   # http://localhost:5173
  ```

---

## 4. Architecture

![Distributed Mandelbrot Architecture](docs/architecture.png)

- Cluster setup and multi-node SSH/MPI flow: [`docs/cluster.md`](docs/cluster.md)
- Partitioning math, Master-Worker protocol, and pixel-mismatch guards: [`docs/design.md`](docs/design.md)
- Presentation slides: [`docs/slides.pdf`](docs/slides.pdf)

---

## 5. Repository Structure

```text
.
├── docker-compose.yml              # 3-node Open MPI cluster (node0, node1, node2)
├── docker/                         # Dockerfile + entrypoint.sh (Open MPI 4.1.4, mpi4py, NumPy, Pillow)
├── src/
│   ├── serial/serial_mandelbrot.py # Serial oracle + shared compute_mandelbrot_rows()
│   ├── distributed/
│   │   ├── mpi_mandelbrot.py       # MPI Fixed (static block split, bcast + Gatherv)
│   │   └── mpi_dynamic_mandelbrot.py # MPI Dynamic (Master-Worker, chunked rows)
│   ├── partition.py                # Pure-Python row splitting helpers (unit tested)
│   ├── compare.py                  # Pixel-by-pixel verification (numpy.array_equal)
│   └── results_csv.py              # CSV benchmark logger
├── data/
│   ├── download.sh                 # Deterministic sample & reference generator
│   ├── sample/                     # 100x100 sample (.npy + .png)
│   └── reference/                  # 400x300 oracle reference (.npy + .png)
├── tests/                          # Unit tests + MPI-vs-oracle correctness tests
├── benchmarks/
│   ├── hosts                       # Open MPI hostfile (node0, node1, node2, slots=2)
│   ├── run_benchmarks.sh           # Runs bench + sweep + summary -> benchmarks/results.csv
│   ├── summarize.py                # Aggregates CSV repeats using medians
│   ├── results.csv                 # Main benchmark CSV (copied from results/)
│   ├── chunk_sweep.csv             # Chunk-size sweep CSV
│   └── results/                    # Raw per-run logs/, compare.log, cluster_info.log, .npy/.png
├── docs/                           # architecture.png, speedup.png, FAILURE_LOG.md, slides.pdf, screenshots/
├── backend/                        # Django 5.1 + DRF REST API
├── frontend/                       # Vue 3 + Vite dashboard
├── run.sh                          # Unified cluster runner (test | bench | sweep | summary | all)
├── Makefile                        # Host shortcuts (make up / test / bench / all / down)
├── requirements.txt
└── .env.example
```

---

## 6. Quick Start

### Start the 3-node cluster and run everything

```bash
docker compose up -d --build
docker compose ps                   # node0, node1, node2 must be "healthy"
docker compose exec -u student -w /home/student/work node0 bash

# Inside node0:
./data/download.sh                  # generate data/sample/ and data/reference/
./run.sh test                       # unit + MPI correctness tests
./benchmarks/run_benchmarks.sh      # full benchmark + chunk sweep + benchmarks/results.csv
```

### Stop the cluster

```bash
docker compose down
```

---

## 7. Results & Speedup (3-Node Cluster, 400×300, `max_iter=500`)

![Speedup and Load Imbalance](docs/speedup.png)

All 57 cluster MPI runs (`Fixed` and `Dynamic`, `n=1..6`, all chunk sizes, 3 repeats) matched the Serial Oracle pixel by pixel (`identical` in [`benchmarks/results/compare.log`](benchmarks/results/compare.log)). Raw data: [`benchmarks/results.csv`](benchmarks/results.csv) and [`benchmarks/results/summary.md`](benchmarks/results/summary.md).

| Processes (`n`) | Fixed Time (s) | Fixed Speedup | Fixed Imbalance | Dynamic Time (s) | Dynamic Speedup | Dynamic Imbalance |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 1 | `5.01` | `1.01x` | `1.00x` | `3.71` | `1.36x` | `1.00x` |
| 2 | `2.19` | `2.31x` | `1.02x` | `7.18` | `0.71x` | `1.00x` |
| 3 | `4.22` | `1.20x` | `5.61x` | `3.03` | `1.67x` | `1.00x` |
| 4 | `2.12` | `2.39x` | `9.11x` | `2.61` | `1.94x` | `1.02x` |
| 5 | `4.42` | `1.14x` | `22.26x` | `1.96` | `2.58x` | `1.02x` |
| 6 | `3.10` | `1.63x` | `35.50x` | **`1.63`** | **`3.11x`** | **`1.05x`** |

![Identical Outputs](docs/screenshots/identical_outputs.png)

---

## 8. Our Extension: Dynamic Master-Worker & Chunk-Size Study

Beyond the lab's static split, we implemented **Dynamic Master-Worker scheduling** ([`mpi_dynamic_mandelbrot.py`](src/distributed/mpi_dynamic_mandelbrot.py)) and ran a **chunk-size sweep** (`1, 2, 5, 10, 25, 50` rows) at `n=6` across 3 repeats ([`benchmarks/chunk_sweep.csv`](benchmarks/chunk_sweep.csv)):

| Variant | Chunk (rows) | Chunks Handed Out | Time (s) | Imbalance (`max/min`) |
| :---: | :---: | :---: | :---: | :---: |
| Fixed | – | 6 blocks of 50 | `7.87` | `28.39x` |
| Dynamic | 1 | 300 | `3.64` | `1.06x` |
| Dynamic | 2 | 150 | `4.23` | `1.03x` |
| Dynamic | 5 | 60 | `3.75` | `1.02x` |
| Dynamic | 10 | 30 | `3.97` | `1.11x` |
| Dynamic | 25 | 12 | `3.88` | `1.40x` |
| Dynamic | 50 | 6 | `7.06` | `13.41x` |

![Chunk-Size Sweep](docs/screenshots/chunk_sweep.png)

- Small chunks (`1–10`) maintain near-ideal worker compute balance (`1.02x–1.11x`).
- Large chunks (`50`) degrade back toward static splitting (`13.41x` imbalance, `7.06s`).

---

## 9. Failure Log (E5)

Two real failures were documented and resolved using the full E5 debugging template in [`docs/FAILURE_LOG.md`](docs/FAILURE_LOG.md):
1. **Windows MS-MPI `mpiexec` empty-argument stripping** causing `tests/test_correctness.py` exit code 2 (`--png ""`).
2. **Static split slowdown at `n=3` and `n=5`** (`4.22s` / `4.42s` vs `2.19s` at `n=2`), diagnosed via per-rank `MPI.Wtime()` logging and resolved via Dynamic Master-Worker scheduling.

---

## 10. Limitations

- **Single-host Docker simulation:** `node0`, `node1`, and `node2` run as containers on one laptop CPU (AMD Ryzen 5 7520U, 8 logical cores), so 6 MPI ranks compete for shared CPU cores and communicate over an in-memory Docker bridge rather than physical NICs.
- **Master-Worker at `n=2`:** Rank 0 coordinates without computing pixels, leaving only 1 worker (`7.18s` vs `2.19s` Fixed at `n=2`).
- **Online Hugging Face Space:** Runs in lightweight `Serial` + pre-computed benchmark mode without Open MPI compilation overhead.

---

## 11. Tech Stack

| Layer | Technology & Verified Version |
| :--- | :--- |
| Language & Runtime | Python `3.11.2` (cluster) / `3.13.7` (host) |
| MPI & Parallelism | Open MPI `4.1.4` (`mpirun`), `mpi4py` `3.1.4` (cluster) / MS-MPI (Windows) |
| Numerical & Imaging | `NumPy` `1.24.2` / `2.2.5`, `Pillow` `9.4.0` / `12.3.0`, `Matplotlib` `3.10.8` |
| Containers | Docker Compose (`debian:bookworm-slim` 3-node SSH + Open MPI cluster) |
| Web Backend | `Django` `5.1.15`, `djangorestframework` `3.15.2`, `django-cors-headers` `4.9.0` |
| Web Frontend | `Vue` `3.5.13`, `Vite` `6.0.5`, `Node.js` `22.18.0` |
| Cloud Demo | `Gradio` `6.12.0` on Hugging Face Spaces |

---

## 12. Acknowledgements

- Course lab infrastructure (`scx61-week1` / Week 2 Open MPI Docker cluster configuration and entrypoint pattern).
- Open MPI, `mpi4py`, NumPy, Pillow, Django, Vue, and Gradio open-source communities.
