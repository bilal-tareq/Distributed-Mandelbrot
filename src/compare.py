"""Compare serial and MPI Mandelbrot .npy outputs pixel by pixel.

Run from the repo root:
    python3 -m src.compare benchmarks/results/serial_mandelbrot.npy benchmarks/results/mpi_mandelbrot.npy
"""

import argparse
import sys
import numpy as np


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Pixel-by-pixel comparison of two Mandelbrot arrays")
    parser.add_argument("serial_file", nargs="?", default="benchmarks/results/serial_mandelbrot.npy")
    parser.add_argument("mpi_file", nargs="?", default="benchmarks/results/mpi_mandelbrot.npy")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    serial_arr = np.load(args.serial_file)
    mpi_arr = np.load(args.mpi_file)

    if serial_arr.shape != mpi_arr.shape:
        print(
            f"DIFFERENT SHAPES: {args.serial_file} has shape {serial_arr.shape}, "
            f"{args.mpi_file} has shape {mpi_arr.shape}"
        )
        sys.exit(1)

    if np.array_equal(serial_arr, mpi_arr):
        print(
            f"identical ({args.serial_file} == {args.mpi_file}, "
            f"shape={serial_arr.shape}, dtype={serial_arr.dtype})"
        )
        return

    diff_indices = np.argwhere(serial_arr != mpi_arr)
    first_row, first_col = diff_indices[0]
    print(
        f"DIFFERENT: {len(diff_indices)} pixels differ. "
        f"First mismatch at (row={first_row}, col={first_col}): "
        f"serial={serial_arr[first_row, first_col]}, mpi={mpi_arr[first_row, first_col]}"
    )
    sys.exit(1)


if __name__ == "__main__":
    main()
