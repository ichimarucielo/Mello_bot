"""Reproducible, synthetic capacity runs in isolated worker processes."""

import argparse
import ctypes
import json
import os
import platform
import statistics
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory


def peak_memory_mb():
    if os.name == "nt":
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                        ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                        ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]
        counters = Counters()
        counters.cb = ctypes.sizeof(counters)
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        psapi = ctypes.WinDLL("psapi", use_last_error=True)
        kernel.GetCurrentProcess.restype = wintypes.HANDLE
        psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
        if not psapi.GetProcessMemoryInfo(kernel.GetCurrentProcess(), ctypes.byref(counters), counters.cb):
            raise ctypes.WinError(ctypes.get_last_error())
        return counters.PeakWorkingSetSize / 1024**2
    import resource

    divisor = 1024**2 if sys.platform == "darwin" else 1024
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / divisor


def worker(rows, root):
    import numpy as np
    import pandas as pd
    from core.models import Manifest
    from core.pipeline_engine import PipelineEngine

    ids = np.arange(rows)
    frame = pd.DataFrame({"cliente": ids % min(rows, 10000), "aberto": ids % 1000 + 10,
                          "recebido": ids % 7})
    expected = int((frame["aberto"] - frame["recebido"]).sum())
    source = root / "input.csv"
    frame.to_csv(source, sep=";", index=False)
    del frame, ids
    manifest = Manifest.model_validate({
        "id": "benchmark", "name": "Synthetic benchmark", "category": "test",
        "description": "Synthetic capacity measurement", "project_path": ".",
        "entrypoint": {"script": "unused.py"}, "contract_version": 3, "runtime": "declarative",
        "required_files": [{"id": "billing", "display_name": "Synthetic", "accepted_extensions": ["csv"],
                            "required_columns": ["cliente", "aberto", "recebido"]}],
        "pipeline": {"operations": [
            {"operation": "calculate", "source": "billing", "target": "saldos",
             "parameters": {"column": "saldo", "formula": "aberto - recebido"}},
            {"operation": "aggregate", "source": "saldos", "target": "resumo",
             "parameters": {"group_by": "cliente", "aggregations": {"total": {"column": "saldo", "function": "sum"}}}},
            {"operation": "export", "source": "saldos", "parameters": {"file": "details.csv"}},
            {"operation": "export", "source": "resumo", "parameters": {"file": "summary.csv"}},
        ]}, "outputs": ["details.csv", "summary.csv"],
    })
    started = time.perf_counter()
    result = PipelineEngine().run(manifest, {"billing": str(source)}, root)
    duration = time.perf_counter() - started
    actual = int(pd.read_csv(root / "data/output/summary.csv", sep=";")["total"].sum())
    if actual != expected:
        raise AssertionError("Benchmark result differs from independent control.")
    return {"rows": rows, "duration_seconds": round(duration, 6), "peak_process_mb": round(peak_memory_mb(), 2),
            "steps": result["steps"], "control_matches": actual == expected,
            "pandas": pd.__version__}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker", type=int)
    parser.add_argument("--workdir")
    parser.add_argument("--output")
    parser.add_argument("--sizes", type=int, nargs="+", default=[10000, 100000, 300000])
    parser.add_argument("--repeats", type=int, default=2)
    args = parser.parse_args()
    if args.worker:
        print(json.dumps(worker(args.worker, Path(args.workdir))))
        return
    if not args.output:
        parser.error("--output is required")
    root = Path(__file__).resolve().parents[1]
    environment = os.environ.copy()
    environment["PYTHONPATH"] = os.pathsep.join(filter(None, [str(root), environment.get("PYTHONPATH")]))
    work_root = root / ".benchmark-work"
    work_root.mkdir(exist_ok=True)

    def run(rows):
        with TemporaryDirectory(dir=work_root) as directory:
            completed = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--worker", str(rows), "--workdir", directory],
                                       env=environment, capture_output=True, text=True, timeout=180)
            if completed.returncode:
                raise RuntimeError(completed.stderr)
            return json.loads(completed.stdout.strip().splitlines()[-1])

    measured = []
    for size in args.sizes:
        runs = [run(size) for _ in range(args.repeats)]
        measured.append({"rows": size, "median_seconds": round(statistics.median(item["duration_seconds"] for item in runs), 6),
                         "max_peak_process_mb": max(item["peak_process_mb"] for item in runs), "runs": runs})
    started = time.perf_counter()
    with ThreadPoolExecutor(max_workers=2) as pool:
        concurrent = list(pool.map(run, [100000, 100000]))
    result = {"python": platform.python_version(), "platform": platform.platform(), "cpu_count": os.cpu_count(),
              "synthetic": True, "sequential": measured,
              "concurrent": {"processes": 2, "rows_per_process": 100000,
                             "wall_seconds_including_startup": round(time.perf_counter() - started, 6),
                             "sum_individual_peaks_mb_upper_bound": round(sum(item["peak_process_mb"] for item in concurrent), 2),
                             "runs": concurrent},
              "method": "CSV read + calculation + 10000-group aggregation + detail/summary exports. Each worker is fresh. Duration excludes data generation/import; peak includes process imports, generation and validation. Concurrent peak sum is an upper bound, not simultaneous sampled RSS."}
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps({"sequential": [{key: item[key] for key in ("rows", "median_seconds", "max_peak_process_mb")} for item in measured],
                      "concurrent_wall_seconds": result["concurrent"]["wall_seconds_including_startup"]}))


if __name__ == "__main__":
    main()
