"""Distributed Mandelbrot set generator using MPI static row decomposition."""

import argparse
import numpy as np
from mpi4py import MPI

from serial_mandelbrot import (
    DEFAULT_HEIGHT,
    DEFAULT_MAX_ITER,
    DEFAULT_WIDTH,
    DEFAULT_X_MAX,
    DEFAULT_X_MIN,
    DEFAULT_Y_MAX,
    DEFAULT_Y_MIN,
    compute_mandelbrot_rows,
    save_png,
)


def get_row_range(rank: int, size: int, height: int) -> tuple[int, int]:
    """Return [start_row, end_row) assigned to this rank via static block split."""
    base_rows, remainder = divmod(height, size)
    start_row = rank * base_rows + min(rank, remainder)
    row_count = base_rows + (1 if rank < remainder else 0)
    return start_row, start_row + row_count


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="MPI Mandelbrot (static row split)")
    parser.add_argument("--width", type=int, default=DEFAULT_WIDTH)
    parser.add_argument("--height", type=int, default=DEFAULT_HEIGHT)
    parser.add_argument("--x-min", type=float, default=DEFAULT_X_MIN)
    parser.add_argument("--x-max", type=float, default=DEFAULT_X_MAX)
    parser.add_argument("--y-min", type=float, default=DEFAULT_Y_MIN)
    parser.add_argument("--y-max", type=float, default=DEFAULT_Y_MAX)
    parser.add_argument("--max-iter", type=int, default=DEFAULT_MAX_ITER)
    parser.add_argument("--output", type=str, default="mpi_mandelbrot.npy")
    parser.add_argument("--png", type=str, default="mpi_mandelbrot.png")
    return parser.parse_args()


def main() -> None:
    comm = MPI.COMM_WORLD
    rank = comm.Get_rank()
    size = comm.Get_size()

    if rank == 0:
        args = parse_args()
        config = {
            "width": args.width,
            "height": args.height,
            "x_min": args.x_min,
            "x_max": args.x_max,
            "y_min": args.y_min,
            "y_max": args.y_max,
            "max_iter": args.max_iter,
            "output": args.output,
            "png": args.png,
        }
    else:
        config = None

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
    t_comp_end = MPI.Wtime()
    local_compute_time = t_comp_end - t_comp_start

    if rank == 0:
        full_image = np.empty((height, width), dtype=np.int32)
        counts = []
        displs = []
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
        np.save(config["output"], full_image)
        if config["png"]:
            save_png(full_image, config["max_iter"], config["png"])

        print(
            f"MPI Mandelbrot ({width}x{height}, max_iter={config['max_iter']}, "
            f"processes={size}) total_time={total_time:.4f}s -> {config['output']}"
        )
        for r, ((r_start, r_end), r_time, r_host) in enumerate(
            zip(all_ranges, all_compute_times, all_hosts)
        ):
            print(f"  Rank {r} ({r_host}): rows [{r_start}, {r_end}) -> compute_time={r_time:.4f}s")

        min_t = min(all_compute_times)
        max_t = max(all_compute_times)
        ratio = (max_t / min_t) if min_t > 0 else float("inf")
        print(f"  Rank imbalance: min={min_t:.4f}s, max={max_t:.4f}s, ratio={ratio:.2f}x")


if __name__ == "__main__":
    main()
