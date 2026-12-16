"""Turn benchmarks/results/*.csv into benchmarks/results/summary.md (median of repeats).

Run from the repo root:  python3 -m benchmarks.summarize
"""

import csv
import os
import statistics
from collections import defaultdict

OUT = os.path.join("benchmarks", "results")


def load(name):
    path = os.path.join(OUT, name)
    if not os.path.exists(path):
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def median_by(rows, key_fn, field):
    groups = defaultdict(list)
    for row in rows:
        groups[key_fn(row)].append(float(row[field]))
    return {k: (statistics.median(v), len(v)) for k, v in groups.items()}


def main():
    lines = ["# Benchmark summary (median of repeats)", ""]

    results = load("results.csv")
    if results:
        serial = [float(r["total_time_s"]) for r in results if r["variant"] == "serial"]
        t_serial = statistics.median(serial)
        key = lambda r: (r["variant"], int(r["processes"]))
        total = median_by(results, key, "total_time_s")
        imb = median_by(results, key, "imbalance_ratio")
        procs = sorted({int(r["processes"]) for r in results if r["variant"] != "serial"})
        lines += [
            f"Source: `results.csv` ({len(results)} runs). Serial median = **{t_serial:.4f} s** "
            f"({len(serial)} runs). Speedup = serial / total.",
            "",
            "| n | Fixed time (s) | Fixed speedup | Fixed imbalance | "
            "Dynamic time (s) | Dynamic speedup | Dynamic imbalance |",
            "|:-:|:-:|:-:|:-:|:-:|:-:|:-:|",
        ]
        for n in procs:
            f_t, _ = total.get(("fixed", n), (float("nan"), 0))
            d_t, _ = total.get(("dynamic", n), (float("nan"), 0))
            f_i, _ = imb.get(("fixed", n), (float("nan"), 0))
            d_i, _ = imb.get(("dynamic", n), (float("nan"), 0))
            lines.append(
                f"| {n} | {f_t:.4f} | {t_serial / f_t:.2f}x | {f_i:.2f}x | "
                f"{d_t:.4f} | {t_serial / d_t:.2f}x | {d_i:.2f}x |"
            )
        lines.append("")

    sweep = load("chunk_sweep.csv")
    if sweep:
        key = lambda r: (r["variant"], r["chunk"] or "-")
        total = median_by(sweep, key, "total_time_s")
        imb = median_by(sweep, key, "imbalance_ratio")
        n = sweep[0]["processes"]
        lines += [
            f"## Extension: chunk-size sweep (n={n})",
            "",
            "| Variant | Chunk (rows) | Chunks handed out | Time (s) | Imbalance |",
            "|:-:|:-:|:-:|:-:|:-:|",
        ]
        height = int(sweep[0]["height"])
        ordered = sorted(total, key=lambda k: (k[0] != "fixed", int(k[1]) if k[1] != "-" else 0))
        for variant, chunk in ordered:
            t, _ = total[(variant, chunk)]
            i, _ = imb[(variant, chunk)]
            handed = "-" if chunk == "-" else str(-(-height // int(chunk)))
            lines.append(f"| {variant} | {chunk} | {handed} | {t:.4f} | {i:.2f}x |")
        lines.append("")

    path = os.path.join(OUT, "summary.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print("\n".join(lines))
    print(f"-> {path}")


if __name__ == "__main__":
    main()
