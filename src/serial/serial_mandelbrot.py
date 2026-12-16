"""Serial Mandelbrot set generator (the oracle).

Run from the repo root:
    python3 -m src.serial.serial_mandelbrot
"""

import argparse
import os
import time

import numpy as np
from PIL import Image

from src.results_csv import append_result

DEFAULT_WIDTH = 400
DEFAULT_HEIGHT = 300
DEFAULT_X_MIN = -2.0
DEFAULT_X_MAX = 1.0
DEFAULT_Y_MIN = -1.2
DEFAULT_Y_MAX = 1.2
DEFAULT_MAX_ITER = 500
DEFAULT_RESULTS_DIR = os.path.join("benchmarks", "results")


def mandelbrot_point(c: complex, max_iter: int) -> int:
    """Return the escape iteration count for a single complex point c."""
    z = 0j
    for n in range(max_iter):
        if (z.real * z.real + z.imag * z.imag) > 4.0:
            return n
        z = z * z + c
    return max_iter


def compute_mandelbrot_rows(
    start_row: int,
    end_row: int,
    width: int,
    height: int,
    x_min: float = DEFAULT_X_MIN,
    x_max: float = DEFAULT_X_MAX,
    y_min: float = DEFAULT_Y_MIN,
    y_max: float = DEFAULT_Y_MAX,
    max_iter: int = DEFAULT_MAX_ITER,
) -> np.ndarray:
    """Compute iteration counts for global rows [start_row, end_row).

    Shared by the serial oracle and every MPI variant, so all of them use
    exactly the same math. `row` is always the GLOBAL row index.
    """
    num_rows = end_row - start_row
    result = np.empty((num_rows, width), dtype=np.int32)

    dx = (x_max - x_min) / (width - 1) if width > 1 else 0.0
    dy = (y_max - y_min) / (height - 1) if height > 1 else 0.0

    for local_y, row in enumerate(range(start_row, end_row)):
        imag = y_min + row * dy
        for col in range(width):
            real = x_min + col * dx
            result[local_y, col] = mandelbrot_point(complex(real, imag), max_iter)

    return result


def save_png(data: np.ndarray, max_iter: int, png_path: str) -> None:
    """Save a colour (RGB) PNG preview. Points inside the set are black."""
    ensure_parent_dir(png_path)
    height, width = data.shape
    rgb = np.zeros((height, width, 3), dtype=np.uint8)

    if max_iter > 0:
        escaped = data < max_iter
        t = np.log1p(data[escaped].astype(np.float64)) / np.log1p(max_iter)
        angle = 2.0 * np.pi * (3.0 * t)
        rgb[escaped, 0] = (127.5 * (1.0 + np.cos(angle + 0.0))).clip(0, 255).astype(np.uint8)
        rgb[escaped, 1] = (127.5 * (1.0 + np.cos(angle + 2.094))).clip(0, 255).astype(np.uint8)
        rgb[escaped, 2] = (127.5 * (1.0 + np.cos(angle + 4.188))).clip(0, 255).astype(np.uint8)

    Image.fromarray(rgb, mode="RGB").save(png_path)


def ensure_parent_dir(path: str) -> None:
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)


def add_common_args(parser: argparse.ArgumentParser) -> None:
    """Image/view-window arguments shared by every variant."""
    parser.add_argument("--width", type=int, default=DEFAULT_WIDTH)
    parser.add_argument("--height", type=int, default=DEFAULT_HEIGHT)
    parser.add_argument("--x-min", type=float, default=DEFAULT_X_MIN)
    parser.add_argument("--x-max", type=float, default=DEFAULT_X_MAX)
    parser.add_argument("--y-min", type=float, default=DEFAULT_Y_MIN)
    parser.add_argument("--y-max", type=float, default=DEFAULT_Y_MAX)
    parser.add_argument("--max-iter", type=int, default=DEFAULT_MAX_ITER)
    parser.add_argument("--csv", type=str, default="",
                        help="Append one timing row to this CSV file (optional)")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Serial Mandelbrot oracle")
    add_common_args(parser)
    parser.add_argument("--output", type=str,
                        default=os.path.join(DEFAULT_RESULTS_DIR, "serial_mandelbrot.npy"))
    parser.add_argument("--png", type=str,
                        default=os.path.join(DEFAULT_RESULTS_DIR, "serial_mandelbrot.png"))
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    t_start = time.perf_counter()
    image_data = compute_mandelbrot_rows(
        start_row=0,
        end_row=args.height,
        width=args.width,
        height=args.height,
        x_min=args.x_min,
        x_max=args.x_max,
        y_min=args.y_min,
        y_max=args.y_max,
        max_iter=args.max_iter,
    )
    elapsed = time.perf_counter() - t_start

    ensure_parent_dir(args.output)
    np.save(args.output, image_data)
    if args.png:
        save_png(image_data, args.max_iter, args.png)

    print(
        f"Serial Mandelbrot ({args.width}x{args.height}, max_iter={args.max_iter}) "
        f"completed in {elapsed:.4f}s -> {args.output}"
    )

    if args.csv:
        append_result(args.csv, variant="serial", processes=1, chunk="",
                      width=args.width, height=args.height, max_iter=args.max_iter,
                      total_time=elapsed, min_compute=elapsed, max_compute=elapsed)


if __name__ == "__main__":
    main()
