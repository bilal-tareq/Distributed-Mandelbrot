# data/

Mandelbrot has **no input dataset**: every pixel is generated from the image size,
the view window on the complex plane and `max_iter` (see `.env.example`).

What lives here is the **oracle reference output** that every distributed run is
checked against:

| File | What it is |
| --- | --- |
| `reference/serial_400x300_iter500.npy` | Serial oracle output, `int32`, shape `(300, 400)`, view `[-2, 1] x [-1.2, 1.2]`, `max_iter=500` |
| `reference/serial_400x300_iter500.png` | Colour preview of the same array |

Regenerate (from the repo root):

```bash
python3 -m src.serial.serial_mandelbrot \
  --output data/reference/serial_400x300_iter500.npy \
  --png    data/reference/serial_400x300_iter500.png
```

`tests/test_correctness.py` re-computes a band of rows and checks it matches this file bit for bit.
Benchmark outputs (logs, CSVs, images) go to `benchmarks/results/`, not here.
