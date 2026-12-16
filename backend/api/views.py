"""REST API views for configuring, running, and inspecting Distributed Mandelbrot."""

import csv
import re
import shutil
import statistics
import subprocess
import sys
import time
from collections import defaultdict
from pathlib import Path

from django.conf import settings
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import (
    BenchmarksResponseSerializer,
    HealthResponseSerializer,
    RunMandelbrotRequestSerializer,
    RunMandelbrotResponseSerializer,
)

REPO_ROOT: Path = settings.REPO_ROOT
RESULTS_DIR: Path = REPO_ROOT / "benchmarks" / "results"
WEB_RUNS_DIR: Path = RESULTS_DIR / "web_runs"

RANK_LINE_RE = re.compile(
    r"^\s*Rank\s+(?P<rank>\d+)\s+\((?P<meta>[^)]+)\):\s+(?P<detail>.+?)\s+->\s+compute_time=(?P<time>[0-9.]+)s"
)
TOTAL_TIME_RE = re.compile(r"total_time=(?P<time>[0-9.]+)s")
SERIAL_TIME_RE = re.compile(r"completed in\s+(?P<time>[0-9.]+)s")
IMBALANCE_RE = re.compile(r"imbalance:\s+min=(?P<min>[0-9.]+)s,\s+max=(?P<max>[0-9.]+)s,\s+ratio=(?P<ratio>[0-9.]+)x")


def _find_mpi_launcher() -> str | None:
    for name in ("mpiexec", "mpirun"):
        path = shutil.which(name)
        if path:
            return path
    return None


def _read_csv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _summarize_results(rows: list[dict]) -> dict:
    if not rows:
        return {"serial_median_s": None, "rows": []}
    serial_times = [float(r["total_time_s"]) for r in rows if r["variant"] == "serial"]
    serial_med = statistics.median(serial_times) if serial_times else None

    grouped_time = defaultdict(list)
    grouped_imb = defaultdict(list)
    procs_set = set()
    for r in rows:
        if r["variant"] == "serial":
            continue
        n = int(r["processes"])
        procs_set.add(n)
        grouped_time[(r["variant"], n)].append(float(r["total_time_s"]))
        grouped_imb[(r["variant"], n)].append(float(r["imbalance_ratio"]))

    table = []
    for n in sorted(procs_set):
        ft = statistics.median(grouped_time[("fixed", n)]) if ("fixed", n) in grouped_time else None
        dt = statistics.median(grouped_time[("dynamic", n)]) if ("dynamic", n) in grouped_time else None
        fi = statistics.median(grouped_imb[("fixed", n)]) if ("fixed", n) in grouped_imb else None
        di = statistics.median(grouped_imb[("dynamic", n)]) if ("dynamic", n) in grouped_imb else None
        table.append({
            "processes": n,
            "fixed_time_s": round(ft, 4) if ft is not None else None,
            "fixed_speedup": round(serial_med / ft, 2) if (serial_med and ft) else None,
            "fixed_imbalance": round(fi, 2) if fi is not None else None,
            "dynamic_time_s": round(dt, 4) if dt is not None else None,
            "dynamic_speedup": round(serial_med / dt, 2) if (serial_med and dt) else None,
            "dynamic_imbalance": round(di, 2) if di is not None else None,
        })

    return {
        "serial_median_s": round(serial_med, 4) if serial_med is not None else None,
        "rows": table,
    }


def _summarize_sweep(rows: list[dict]) -> list[dict]:
    if not rows:
        return []
    grouped_time = defaultdict(list)
    grouped_imb = defaultdict(list)
    height = int(rows[0]["height"])
    for r in rows:
        key = (r["variant"], r["chunk"] or "-")
        grouped_time[key].append(float(r["total_time_s"]))
        grouped_imb[key].append(float(r["imbalance_ratio"]))

    ordered = sorted(grouped_time, key=lambda k: (k[0] != "fixed", int(k[1]) if k[1] != "-" else 0))
    out = []
    for variant, chunk in ordered:
        med_t = statistics.median(grouped_time[(variant, chunk)])
        med_i = statistics.median(grouped_imb[(variant, chunk)])
        handed = None if chunk == "-" else -(-height // int(chunk))
        out.append({
            "variant": variant,
            "chunk": chunk,
            "chunks_handed": handed,
            "time_s": round(med_t, 4),
            "imbalance": round(med_i, 2),
        })
    return out


def _parse_run_output(stdout: str, variant: str) -> dict:
    ranks = []
    total_time_s = None
    imbalance = None

    for line in stdout.splitlines():
        if variant == "serial":
            m = SERIAL_TIME_RE.search(line)
            if m:
                total_time_s = float(m.group("time"))
        else:
            m_tot = TOTAL_TIME_RE.search(line)
            if m_tot:
                total_time_s = float(m_tot.group("time"))
            m_rank = RANK_LINE_RE.match(line)
            if m_rank:
                ranks.append({
                    "rank": int(m_rank.group("rank")),
                    "meta": m_rank.group("meta"),
                    "detail": m_rank.group("detail"),
                    "compute_time_s": float(m_rank.group("time")),
                })
            m_imb = IMBALANCE_RE.search(line)
            if m_imb:
                imbalance = {
                    "min_s": float(m_imb.group("min")),
                    "max_s": float(m_imb.group("max")),
                    "ratio": float(m_imb.group("ratio")),
                }

    return {
        "total_time_s": total_time_s,
        "ranks": ranks,
        "imbalance": imbalance,
    }


class HealthView(APIView):
    @extend_schema(
        summary="Health check",
        description="Check backend status and available MPI launcher.",
        responses=HealthResponseSerializer,
    )
    def get(self, request):
        return Response({
            "status": "ok",
            "mpi_launcher": _find_mpi_launcher(),
            "python": sys.executable,
        })


class BenchmarksView(APIView):
    @extend_schema(
        summary="Get cluster benchmarks",
        description="Return saved 3-node Open MPI cluster benchmarks, chunk-size sweep, and output image URLs.",
        responses=BenchmarksResponseSerializer,
    )
    def get(self, request):
        results_rows = _read_csv(RESULTS_DIR / "results.csv")
        sweep_rows = _read_csv(RESULTS_DIR / "chunk_sweep.csv")
        cluster_info = (RESULTS_DIR / "cluster_info.log").read_text(encoding="utf-8") if (RESULTS_DIR / "cluster_info.log").exists() else ""
        compare_log = (RESULTS_DIR / "compare.log").read_text(encoding="utf-8") if (RESULTS_DIR / "compare.log").exists() else ""

        images = []
        for fname, label in (
            ("serial_mandelbrot.png", "Serial Oracle"),
            ("mpi_mandelbrot.png", "MPI Fixed"),
            ("mpi_dynamic_mandelbrot.png", "MPI Dynamic"),
        ):
            if (RESULTS_DIR / fname).exists():
                images.append({"name": label, "url": f"/media/{fname}"})

        return Response({
            "cluster_info": cluster_info,
            "summary": _summarize_results(results_rows),
            "chunk_sweep": _summarize_sweep(sweep_rows),
            "compare_lines": [line for line in compare_log.splitlines() if line.strip()][:12],
            "images": images,
        })


class RunMandelbrotView(APIView):
    @extend_schema(
        summary="Run Mandelbrot computation",
        description="Execute Serial, MPI Fixed, or MPI Dynamic Mandelbrot with custom parameters and return image URL and timing metrics.",
        request=RunMandelbrotRequestSerializer,
        responses=RunMandelbrotResponseSerializer,
    )
    def post(self, request):
        data = request.data
        variant = str(data.get("variant", "dynamic")).lower()
        if variant not in ("serial", "fixed", "dynamic"):
            return Response({"error": "variant must be serial, fixed, or dynamic"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            width = max(32, min(1600, int(data.get("width", 400))))
            height = max(32, min(1200, int(data.get("height", 300))))
            max_iter = max(10, min(5000, int(data.get("max_iter", 500))))
            processes = max(1, min(16, int(data.get("processes", 6))))
            chunk_size = max(1, min(height, int(data.get("chunk_size", 5))))
            x_min = float(data.get("x_min", -2.0))
            x_max = float(data.get("x_max", 1.0))
            y_min = float(data.get("y_min", -1.2))
            y_max = float(data.get("y_max", 1.2))
        except (TypeError, ValueError) as exc:
            return Response({"error": f"Invalid numeric parameter: {exc}"}, status=status.HTTP_400_BAD_REQUEST)

        if x_min >= x_max or y_min >= y_max:
            return Response({"error": "x_min < x_max and y_min < y_max are required"}, status=status.HTTP_400_BAD_REQUEST)

        WEB_RUNS_DIR.mkdir(parents=True, exist_ok=True)
        run_id = f"{variant}_{int(time.time() * 1000)}"
        npy_rel = f"benchmarks/results/web_runs/{run_id}.npy"
        png_rel = f"benchmarks/results/web_runs/{run_id}.png"

        common_flags = [
            "--width", str(width),
            "--height", str(height),
            "--x-min", str(x_min),
            "--x-max", str(x_max),
            "--y-min", str(y_min),
            "--y-max", str(y_max),
            "--max-iter", str(max_iter),
            "--output", npy_rel,
            "--png", png_rel,
        ]

        if variant == "serial":
            cmd = [sys.executable, "-m", "src.serial.serial_mandelbrot", *common_flags]
        else:
            launcher = _find_mpi_launcher()
            if not launcher:
                return Response(
                    {"error": "No MPI launcher (mpiexec/mpirun) found on PATH"},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR,
                )
            module = "src.distributed.mpi_mandelbrot" if variant == "fixed" else "src.distributed.mpi_dynamic_mandelbrot"
            extra = ["--chunk-size", str(chunk_size)] if variant == "dynamic" else []
            cmd = [launcher, "-n", str(processes), sys.executable, "-m", module, *common_flags, *extra]

        try:
            proc = subprocess.run(
                cmd,
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                timeout=180,
                check=True,
            )
        except subprocess.TimeoutExpired:
            return Response({"error": "Execution timed out (180s limit)"}, status=status.HTTP_504_GATEWAY_TIMEOUT)
        except subprocess.CalledProcessError as exc:
            return Response(
                {"error": "Execution failed", "stderr": exc.stderr, "stdout": exc.stdout},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        parsed = _parse_run_output(proc.stdout, variant)

        compare_result = None
        if variant != "serial" and data.get("compare", True):
            ref_path = RESULTS_DIR / "serial_mandelbrot.npy"
            is_default_window = (
                width == 400 and height == 300 and max_iter == 500
                and abs(x_min + 2.0) < 1e-9 and abs(x_max - 1.0) < 1e-9
                and abs(y_min + 1.2) < 1e-9 and abs(y_max - 1.2) < 1e-9
            )
            if is_default_window and ref_path.exists():
                cmp_proc = subprocess.run(
                    [sys.executable, "-m", "src.compare", str(ref_path), npy_rel],
                    cwd=str(REPO_ROOT),
                    capture_output=True,
                    text=True,
                )
                compare_result = cmp_proc.stdout.strip()

        return Response({
            "run_id": run_id,
            "variant": variant,
            "processes": 1 if variant == "serial" else processes,
            "chunk_size": chunk_size if variant == "dynamic" else None,
            "image_url": f"/media/web_runs/{run_id}.png",
            "total_time_s": parsed["total_time_s"],
            "ranks": parsed["ranks"],
            "imbalance": parsed["imbalance"],
            "compare_result": compare_result,
            "raw_log": proc.stdout,
        })
