"""Append benchmark rows to a CSV file so every number in the README is traceable."""

import csv
import datetime
import os
import socket

FIELDS = [
    "timestamp", "host", "variant", "processes", "chunk",
    "width", "height", "max_iter",
    "total_time_s", "min_compute_s", "max_compute_s", "imbalance_ratio",
]


def append_result(path, *, variant, processes, chunk, width, height, max_iter,
                  total_time, min_compute, max_compute):
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    new_file = not os.path.exists(path) or os.path.getsize(path) == 0
    ratio = (max_compute / min_compute) if min_compute > 0 else float("inf")
    with open(path, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if new_file:
            writer.writerow(FIELDS)
        writer.writerow([
            datetime.datetime.now().isoformat(timespec="seconds"),
            socket.gethostname(),
            variant, processes, chunk,
            width, height, max_iter,
            f"{total_time:.4f}", f"{min_compute:.4f}", f"{max_compute:.4f}", f"{ratio:.2f}",
        ])
