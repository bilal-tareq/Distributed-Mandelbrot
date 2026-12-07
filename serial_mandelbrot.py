"""Serial Mandelbrot set generator (oracle implementation)."""

import argparse
import time
import numpy as np
from PIL import Image


DEFAULT_WIDTH = 400
DEFAULT_HEIGHT = 300
DEFAULT_X_MIN = -2.0
DEFAULT_X_MAX = 1.0
DEFAULT_Y_MIN = -1.2
DEFAULT_Y_MAX = 1.2
DEFAULT_MAX_ITER = 500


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
    """Compute Mandelbrot iteration counts for rows [start_row, end_row).

    Shared by both the serial oracle and MPI workers so both use identical math.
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
    """Save a color RGB PNG preview from the iteration count array."""
    height, width = data.shape
    rgb = np.zeros((height, width, 3), dtype=np.uint8)

    if max_iter > 0:
        escaped = data < max_iter
        # Smooth cyclic/log-scaled coloring so low-iteration outer bands stay vivid
        t = np.log1p(data[escaped].astype(np.float64)) / np.log1p(max_iter)
        angle = 2.0 * np.pi * (3.0 * t)
        rgb[escaped, 0] = (127.5 * (1.0 + np.cos(angle + 0.0))).clip(0, 255).astype(np.uint8)
        rgb[escaped, 1] = (127.5 * (1.0 + np.cos(angle + 2.094))).clip(0, 255).astype(np.uint8)
        rgb[escaped, 2] = (127.5 * (1.0 + np.cos(angle + 4.188))).clip(0, 255).astype(np.uint8)

    Image.fromarray(rgb, mode="RGB").save(png_path)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Serial Mandelbrot oracle")
    parser.add_argument("--width", type=int, default=DEFAULT_WIDTH)
    parser.add_argument("--height", type=int, default=DEFAULT_HEIGHT)
    parser.add_argument("--x-min", type=float, default=DEFAULT_X_MIN)
    parser.add_argument("--x-max", type=float, default=DEFAULT_X_MAX)
    parser.add_argument("--y-min", type=float, default=DEFAULT_Y_MIN)
    parser.add_argument("--y-max", type=float, default=DEFAULT_Y_MAX)
    parser.add_argument("--max-iter", type=int, default=DEFAULT_MAX_ITER)
    parser.add_argument("--output", type=str, default="serial_mandelbrot.npy")
    parser.add_argument("--png", type=str, default="serial_mandelbrot.png")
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

    np.save(args.output, image_data)
    if args.png:
        save_png(image_data, args.max_iter, args.png)

    print(
        f"Serial Mandelbrot ({args.width}x{args.height}, max_iter={args.max_iter}) "
        f"completed in {elapsed:.4f}s -> {args.output}"
    )


if __name__ == "__main__":
    main()
