"""Correctness tests: oracle sanity + every MPI variant must match the oracle pixel by pixel.

The MPI tests launch real `mpirun`/`mpiexec` processes on a small image and
are skipped automatically when no MPI launcher is available.

Run:  python3 -m pytest tests/      (or without pytest: python3 -m tests.test_correctness)
"""

import os
import shutil
import subprocess
import sys
import tempfile

import numpy as np

from src.serial.serial_mandelbrot import compute_mandelbrot_rows, mandelbrot_point

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REFERENCE = os.path.join(REPO_ROOT, "data", "reference", "serial_400x300_iter500.npy")
SMALL = dict(width=60, height=37, max_iter=200)  # 37 rows: not divisible by most rank counts


def test_known_points():
    assert mandelbrot_point(0j, 100) == 100          # origin is inside the set
    assert mandelbrot_point(-1 + 0j, 100) == 100     # period-2 bulb
    assert mandelbrot_point(2 + 2j, 100) == 1        # escapes immediately


def test_rows_are_independent():
    """Computing rows in pieces must equal computing them all at once."""
    w, h, it = SMALL["width"], SMALL["height"], SMALL["max_iter"]
    whole = compute_mandelbrot_rows(0, h, w, h, max_iter=it)
    pieces = np.vstack([compute_mandelbrot_rows(s, min(s + 5, h), w, h, max_iter=it)
                        for s in range(0, h, 5)])
    assert whole.dtype == np.int32
    assert np.array_equal(whole, pieces)


def test_reference_oracle_is_reproducible():
    """The committed oracle output in data/reference/ must be reproducible bit for bit."""
    if not os.path.exists(REFERENCE):
        return
    ref = np.load(REFERENCE)
    # Spot-check a band of rows through the middle of the set (fast).
    band = compute_mandelbrot_rows(140, 160, 400, 300, max_iter=500)
    assert np.array_equal(ref[140:160], band)


def _mpi_launcher():
    for name in ("mpirun", "mpiexec"):
        path = shutil.which(name)
        if path:
            return path
    return None


def _run_mpi(module, nprocs, out_path, extra=()):
    launcher = _mpi_launcher()
    cmd = [launcher]
    if os.path.basename(launcher).startswith("mpirun"):
        cmd += ["--oversubscribe"]
    cmd += ["-n", str(nprocs), sys.executable, "-m", module,
            "--width", str(SMALL["width"]), "--height", str(SMALL["height"]),
            "--max-iter", str(SMALL["max_iter"]), "--output", out_path,
            "--png", out_path.replace(".npy", ".png"), *extra]
    subprocess.run(cmd, cwd=REPO_ROOT, check=True, capture_output=True, timeout=120)
    return np.load(out_path)


def test_mpi_variants_match_oracle():
    if _mpi_launcher() is None:
        print("SKIP test_mpi_variants_match_oracle (no mpirun/mpiexec found)")
        return
    w, h, it = SMALL["width"], SMALL["height"], SMALL["max_iter"]
    oracle = compute_mandelbrot_rows(0, h, w, h, max_iter=it)
    with tempfile.TemporaryDirectory() as tmp:
        for n in (1, 2, 3, 4):
            fixed = _run_mpi("src.distributed.mpi_mandelbrot", n, os.path.join(tmp, f"f{n}.npy"))
            assert np.array_equal(oracle, fixed), f"fixed n={n}"
            for chunk in (1, 4, 50):
                dyn = _run_mpi("src.distributed.mpi_dynamic_mandelbrot", n,
                               os.path.join(tmp, f"d{n}_{chunk}.npy"),
                               extra=("--chunk-size", str(chunk)))
                assert np.array_equal(oracle, dyn), f"dynamic n={n} chunk={chunk}"


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print(f"PASS {name}")
