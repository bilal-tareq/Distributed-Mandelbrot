# Benchmark summary (median of repeats)

Source: `results.csv` (39 runs). Serial median = **5.0601 s** (3 runs). Speedup = serial / total.

| n | Fixed time (s) | Fixed speedup | Fixed imbalance | Dynamic time (s) | Dynamic speedup | Dynamic imbalance |
|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| 1 | 5.0136 | 1.01x | 1.00x | 3.7141 | 1.36x | 1.00x |
| 2 | 2.1946 | 2.31x | 1.02x | 7.1755 | 0.71x | 1.00x |
| 3 | 4.2198 | 1.20x | 5.61x | 3.0313 | 1.67x | 1.00x |
| 4 | 2.1157 | 2.39x | 9.11x | 2.6077 | 1.94x | 1.02x |
| 5 | 4.4195 | 1.14x | 22.26x | 1.9602 | 2.58x | 1.02x |
| 6 | 3.1035 | 1.63x | 35.50x | 1.6281 | 3.11x | 1.05x |

## Extension: chunk-size sweep (n=6)

| Variant | Chunk (rows) | Chunks handed out | Time (s) | Imbalance |
|:-:|:-:|:-:|:-:|:-:|
| fixed | - | - | 7.8727 | 28.39x |
| dynamic | 1 | 300 | 3.6379 | 1.06x |
| dynamic | 2 | 150 | 4.2335 | 1.03x |
| dynamic | 5 | 60 | 3.7500 | 1.02x |
| dynamic | 10 | 30 | 3.9678 | 1.11x |
| dynamic | 25 | 12 | 3.8789 | 1.40x |
| dynamic | 50 | 6 | 7.0612 | 13.41x |
