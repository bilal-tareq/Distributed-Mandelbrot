"""Distributed Mandelbrot - MPI Dynamic (Master-Worker load balancing).

Rank 0 is the master: it hands out chunks of `--chunk-size` rows on demand.
Ranks 1..N-1 are workers: compute a chunk, send it back, ask for the next one.

Run from the repo root:
    mpirun --hostfile benchmarks/hosts --map-by node -n 6 python3 -m src.distributed.mpi_dynamic_mandelbrot --chunk-size 5
"""

import argparse
import os

import numpy as np
from mpi4py import MPI

from src.partition import make_chunks
from src.results_csv import append_result
from src.serial.serial_mandelbrot import (
    DEFAULT_RESULTS_DIR,
    add_common_args,
    compute_mandelbrot_rows,
    ensure_parent_dir,
    save_png,
)

TAG_WORK = 1
TAG_STOP = 2
DEFAULT_CHUNK_SIZE = 5


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="MPI Mandelbrot (dynamic Master-Worker)")
    add_common_args(parser)
    parser.add_argument("--chunk-size", type=int, default=DEFAULT_CHUNK_SIZE)
    parser.add_argument("--output", type=str,
                        default=os.path.join(DEFAULT_RESULTS_DIR, "mpi_dynamic_mandelbrot.npy"))
    parser.add_argument("--png", type=str,
                        default=os.path.join(DEFAULT_RESULTS_DIR, "mpi_dynamic_mandelbrot.png"))
    return parser.parse_args()


def compute_chunk(config: dict, start_row: int, end_row: int) -> np.ndarray:
    return compute_mandelbrot_rows(
        start_row=start_row,
        end_row=end_row,
        width=config["width"],
        height=config["height"],
        x_min=config["x_min"],
        x_max=config["x_max"],
        y_min=config["y_min"],
        y_max=config["y_max"],
        max_iter=config["max_iter"],
    )


def run_master(comm: MPI.Comm, size: int, config: dict):
    """Hand out row chunks on demand and assemble the final image."""
    height, width = config["height"], config["width"]
    chunks = make_chunks(height, max(1, config["chunk_size"]))
    next_chunk = 0

    full_image = np.empty((height, width), dtype=np.int32)
    compute_times = {r: 0.0 for r in range(1, size)}
    rows_done = {r: 0 for r in range(1, size)}
    chunks_done = {r: 0 for r in range(1, size)}

    active_workers = 0
    for worker in range(1, size):
        if next_chunk < len(chunks):
            comm.send(chunks[next_chunk], dest=worker, tag=TAG_WORK)
            next_chunk += 1
            active_workers += 1
        else:
            comm.send(None, dest=worker, tag=TAG_STOP)

    status = MPI.Status()
    while active_workers > 0:
        start_row, end_row, block, chunk_time = comm.recv(
            source=MPI.ANY_SOURCE, tag=TAG_WORK, status=status
        )
        worker = status.Get_source()
        # Place the block by its GLOBAL row indices -> arrival order does not matter.
        full_image[start_row:end_row, :] = block
        compute_times[worker] += chunk_time
        rows_done[worker] += end_row - start_row
        chunks_done[worker] += 1

        if next_chunk < len(chunks):
            comm.send(chunks[next_chunk], dest=worker, tag=TAG_WORK)
            next_chunk += 1
        else:
            comm.send(None, dest=worker, tag=TAG_STOP)
            active_workers -= 1

    return full_image, compute_times, rows_done, chunks_done


def run_worker(comm: MPI.Comm, config: dict) -> None:
    status = MPI.Status()
    while True:
        task = comm.recv(source=0, tag=MPI.ANY_TAG, status=status)
        if status.Get_tag() == TAG_STOP:
            break
        start_row, end_row = task
        t0 = MPI.Wtime()
        block = compute_chunk(config, start_row, end_row)
        comm.send((start_row, end_row, block, MPI.Wtime() - t0), dest=0, tag=TAG_WORK)


def main() -> None:
    comm = MPI.COMM_WORLD
    rank = comm.Get_rank()
    size = comm.Get_size()

    config = vars(parse_args()) if rank == 0 else None
    config = comm.bcast(config, root=0)

    comm.Barrier()
    t_total_start = MPI.Wtime()

    full_image = compute_times = rows_done = chunks_done = None
    if size == 1:
        # No workers available: the single process computes everything itself.
        t0 = MPI.Wtime()
        full_image = compute_chunk(config, 0, config["height"])
        compute_times = {0: MPI.Wtime() - t0}
        rows_done = {0: config["height"]}
        chunks_done = {0: 1}
    elif rank == 0:
        full_image, compute_times, rows_done, chunks_done = run_master(comm, size, config)
    else:
        run_worker(comm, config)

    t_total_end = MPI.Wtime()
    all_hosts = comm.gather(MPI.Get_processor_name(), root=0)

    if rank == 0:
        total_time = t_total_end - t_total_start
        ensure_parent_dir(config["output"])
        np.save(config["output"], full_image)
        if config["png"]:
            save_png(full_image, config["max_iter"], config["png"])

        print(
            f"MPI Dynamic Mandelbrot ({config['width']}x{config['height']}, "
            f"max_iter={config['max_iter']}, processes={size}, chunk={config['chunk_size']}, "
            f"master={all_hosts[0]}) total_time={total_time:.4f}s -> {config['output']}"
        )
        role = "Solo" if size == 1 else "Worker"
        for r in sorted(compute_times):
            print(
                f"  Rank {r} ({role}, {all_hosts[r]}): {rows_done[r]} rows in "
                f"{chunks_done[r]} chunks -> compute_time={compute_times[r]:.4f}s"
            )

        times = list(compute_times.values())
        min_t, max_t = min(times), max(times)
        ratio = (max_t / min_t) if min_t > 0 else float("inf")
        print(f"  Worker imbalance: min={min_t:.4f}s, max={max_t:.4f}s, ratio={ratio:.2f}x")

        if config["csv"]:
            append_result(config["csv"], variant="dynamic", processes=size,
                          chunk=config["chunk_size"], width=config["width"],
                          height=config["height"], max_iter=config["max_iter"],
                          total_time=total_time, min_compute=min_t, max_compute=max_t)


if __name__ == "__main__":
    main()
