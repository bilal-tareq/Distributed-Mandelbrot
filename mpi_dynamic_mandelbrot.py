"""Distributed Mandelbrot set generator using MPI dynamic Master-Worker scheduling."""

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

TAG_WORK = 1
TAG_STOP = 2
DEFAULT_CHUNK_SIZE = 5


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="MPI Mandelbrot (dynamic Master-Worker)")
    parser.add_argument("--width", type=int, default=DEFAULT_WIDTH)
    parser.add_argument("--height", type=int, default=DEFAULT_HEIGHT)
    parser.add_argument("--x-min", type=float, default=DEFAULT_X_MIN)
    parser.add_argument("--x-max", type=float, default=DEFAULT_X_MAX)
    parser.add_argument("--y-min", type=float, default=DEFAULT_Y_MIN)
    parser.add_argument("--y-max", type=float, default=DEFAULT_Y_MAX)
    parser.add_argument("--max-iter", type=int, default=DEFAULT_MAX_ITER)
    parser.add_argument("--chunk-size", type=int, default=DEFAULT_CHUNK_SIZE)
    parser.add_argument("--output", type=str, default="mpi_dynamic_mandelbrot.npy")
    parser.add_argument("--png", type=str, default="mpi_dynamic_mandelbrot.png")
    return parser.parse_args()


def run_master(comm: MPI.Comm, size: int, config: dict) -> None:
    """Distribute row chunks dynamically to workers and assemble the final image."""
    width = config["width"]
    height = config["height"]
    chunk_size = max(1, config["chunk_size"])

    full_image = np.empty((height, width), dtype=np.int32)
    worker_compute_times = {r: 0.0 for r in range(1, size)}
    worker_rows_done = {r: 0 for r in range(1, size)}

    next_row = 0
    active_workers = 0

    for worker_rank in range(1, size):
        if next_row < height:
            end_row = min(next_row + chunk_size, height)
            comm.send((next_row, end_row), dest=worker_rank, tag=TAG_WORK)
            next_row = end_row
            active_workers += 1
        else:
            comm.send(None, dest=worker_rank, tag=TAG_STOP)

    status = MPI.Status()
    while active_workers > 0:
        start_row, end_row, block, chunk_time = comm.recv(
            source=MPI.ANY_SOURCE, tag=MPI.ANY_TAG, status=status
        )
        worker_rank = status.Get_source()
        full_image[start_row:end_row, :] = block
        worker_compute_times[worker_rank] += chunk_time
        worker_rows_done[worker_rank] += end_row - start_row

        if next_row < height:
            new_end = min(next_row + chunk_size, height)
            comm.send((next_row, new_end), dest=worker_rank, tag=TAG_WORK)
            next_row = new_end
        else:
            comm.send(None, dest=worker_rank, tag=TAG_STOP)
            active_workers -= 1

    return full_image, worker_compute_times, worker_rows_done


def run_worker(comm: MPI.Comm, config: dict) -> None:
    """Process row chunks received from master until TAG_STOP."""
    status = MPI.Status()
    while True:
        task = comm.recv(source=0, tag=MPI.ANY_TAG, status=status)
        if status.Get_tag() == TAG_STOP or task is None:
            break
        start_row, end_row = task
        t0 = MPI.Wtime()
        block = compute_mandelbrot_rows(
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
        t1 = MPI.Wtime()
        comm.send((start_row, end_row, block, t1 - t0), dest=0, tag=TAG_WORK)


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
            "chunk_size": args.chunk_size,
            "output": args.output,
            "png": args.png,
        }
    else:
        config = None

    config = comm.bcast(config, root=0)

    comm.Barrier()
    t_total_start = MPI.Wtime()

    if size == 1:
        t0 = MPI.Wtime()
        full_image = compute_mandelbrot_rows(
            start_row=0,
            end_row=config["height"],
            width=config["width"],
            height=config["height"],
            x_min=config["x_min"],
            x_max=config["x_max"],
            y_min=config["y_min"],
            y_max=config["y_max"],
            max_iter=config["max_iter"],
        )
        t1 = MPI.Wtime()
        worker_compute_times = {0: t1 - t0}
        worker_rows_done = {0: config["height"]}
    elif rank == 0:
        full_image, worker_compute_times, worker_rows_done = run_master(comm, size, config)
    else:
        run_worker(comm, config)
        full_image = None
        worker_compute_times = None
        worker_rows_done = None

    t_total_end = MPI.Wtime()
    all_hosts = comm.gather(MPI.Get_processor_name(), root=0)

    if rank == 0:
        total_time = t_total_end - t_total_start
        np.save(config["output"], full_image)
        if config["png"]:
            save_png(full_image, config["max_iter"], config["png"])

        print(
            f"MPI Dynamic Mandelbrot ({config['width']}x{config['height']}, "
            f"max_iter={config['max_iter']}, processes={size}, chunk={config['chunk_size']}, "
            f"master={all_hosts[0]}) total_time={total_time:.4f}s -> {config['output']}"
        )
        for r in sorted(worker_compute_times):
            role = "Master/Solo" if size == 1 else "Worker"
            print(
                f"  Rank {r} ({role}, {all_hosts[r]}): {worker_rows_done[r]} rows -> "
                f"compute_time={worker_compute_times[r]:.4f}s"
            )

        times = list(worker_compute_times.values())
        min_t = min(times)
        max_t = max(times)
        ratio = (max_t / min_t) if min_t > 0 else float("inf")
        print(f"  Worker imbalance: min={min_t:.4f}s, max={max_t:.4f}s, ratio={ratio:.2f}x")


if __name__ == "__main__":
    main()
