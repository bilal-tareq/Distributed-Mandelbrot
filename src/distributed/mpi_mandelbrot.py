"""Distributed Mandelbrot - MPI Fixed (static block row split).

Run from the repo root:
    mpirun --hostfile benchmarks/hosts --map-by node -n 6 python3 -m src.distributed.mpi_mandelbrot
"""

import argparse
import os

import numpy as np
from mpi4py import MPI

from src.partition import get_row_range
from src.results_csv import append_result
from src.serial.serial_mandelbrot import (
    DEFAULT_RESULTS_DIR,
    add_common_args,
    compute_mandelbrot_rows,
    ensure_parent_dir,
    save_png,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="MPI Mandelbrot (static row split)")
    add_common_args(parser)
    parser.add_argument("--output", type=str,
                        default=os.path.join(DEFAULT_RESULTS_DIR, "mpi_mandelbrot.npy"))
    parser.add_argument("--png", type=str,
                        default=os.path.join(DEFAULT_RESULTS_DIR, "mpi_mandelbrot.png"))
    return parser.parse_args()


def main() -> None:
    comm = MPI.COMM_WORLD
    rank = comm.Get_rank()
    size = comm.Get_size()

    # Only rank 0 parses arguments; every rank gets the SAME config via bcast,
    # so all ranks map (row, col) -> c identically and use the same max_iter.
    config = vars(parse_args()) if rank == 0 else None
    config = comm.bcast(config, root=0)

    width = config["width"]
    height = config["height"]
    start_row, end_row = get_row_range(rank, size, height)

    comm.Barrier()
    t_total_start = MPI.Wtime()

    t_comp_start = MPI.Wtime()
    local_rows = compute_mandelbrot_rows(
        start_row=start_row,
        end_row=end_row,
        width=width,
        height=height,
        x_min=config["x_min"],
        x_max=config["x_max"],
        y_min=config["y_min"],
        y_max=config["y_max"],
        max_iter=config["max_iter"],
    )
    local_compute_time = MPI.Wtime() - t_comp_start

    if rank == 0:
        full_image = np.empty((height, width), dtype=np.int32)
        counts, displs = [], []
        for r in range(size):
            r_start, r_end = get_row_range(r, size, height)
            counts.append((r_end - r_start) * width)
            displs.append(r_start * width)
        recvbuf = [full_image, counts, displs, MPI.INT32_T]
    else:
        full_image = None
        recvbuf = None

    comm.Gatherv(np.ascontiguousarray(local_rows, dtype=np.int32), recvbuf, root=0)
    t_total_end = MPI.Wtime()

    all_compute_times = comm.gather(local_compute_time, root=0)
    all_ranges = comm.gather((start_row, end_row), root=0)
    all_hosts = comm.gather(MPI.Get_processor_name(), root=0)

    if rank == 0:
        total_time = t_total_end - t_total_start
        ensure_parent_dir(config["output"])
        np.save(config["output"], full_image)
        if config["png"]:
            save_png(full_image, config["max_iter"], config["png"])

        print(
            f"MPI Fixed Mandelbrot ({width}x{height}, max_iter={config['max_iter']}, "
            f"processes={size}) total_time={total_time:.4f}s -> {config['output']}"
        )
        for r, ((r_start, r_end), r_time, r_host) in enumerate(
            zip(all_ranges, all_compute_times, all_hosts)
        ):
            print(f"  Rank {r} ({r_host}): rows [{r_start}, {r_end}) -> compute_time={r_time:.4f}s")

        min_t, max_t = min(all_compute_times), max(all_compute_times)
        ratio = (max_t / min_t) if min_t > 0 else float("inf")
        print(f"  Rank imbalance: min={min_t:.4f}s, max={max_t:.4f}s, ratio={ratio:.2f}x")

        if config["csv"]:
            append_result(config["csv"], variant="fixed", processes=size, chunk="",
                          width=width, height=height, max_iter=config["max_iter"],
                          total_time=total_time, min_compute=min_t, max_compute=max_t)


if __name__ == "__main__":
    main()
