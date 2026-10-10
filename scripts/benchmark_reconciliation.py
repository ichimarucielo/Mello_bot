"""Fresh-process benchmark of an outer NF/value reconciliation and CSV export."""
import json
import os
import statistics
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.benchmark_pipeline import peak_memory_mb


def worker(rows, root):
    import numpy as np
    import pandas as pd
    from core.models import Manifest
    from core.pipeline_engine import PipelineEngine

    shift = rows // 4
    ids = np.arange(rows)
    right_ids = ids + shift
    pd.DataFrame({"nf": ids.astype(str), "valor": ids % 1000}).to_csv(root / "left.csv", sep=";", index=False)
    pd.DataFrame({"nf": right_ids.astype(str), "valor": right_ids % 1000 + (right_ids % 10 == 0)}).to_csv(root / "right.csv", sep=";", index=False)
    changed = int(((right_ids < rows) & (right_ids % 10 == 0)).sum())
    expected = {"matched": rows - shift - changed, "different_values": changed, "left_only": shift, "right_only": shift}
    del ids, right_ids
    manifest = Manifest.model_validate({
        "id": "benchmark", "name": "Reconciliation", "category": "test", "description": "Capacity",
        "project_path": ".", "entrypoint": {"script": "unused.py"}, "contract_version": 3, "runtime": "declarative",
        "required_files": [{"id": id, "display_name": id, "accepted_extensions": ["csv"], "required_columns": ["nf", "valor"], "dtypes": {"nf": "string"}} for id in ["left", "right"]],
        "pipeline": {"operations": [
            {"operation": "reconcile", "source": "left", "target": "result", "parameters": {"right": "right", "left_on": "nf", "right_on": "nf", "compare": [{"left": "valor", "right": "valor"}], "tolerance": 0.01}},
            {"operation": "export", "source": "result", "parameters": {"file": "reconciliation.csv"}}]}, "outputs": ["reconciliation.csv"]})
    started = time.perf_counter()
    result = PipelineEngine().run(manifest, {id: str(root / f"{id}.csv") for id in ["left", "right"]}, root)
    duration = time.perf_counter() - started
    counts = pd.read_csv(root / "data/output/reconciliation.csv", sep=";")["reconciliation_status"].value_counts().to_dict()
    assert counts == expected, (counts, expected)
    return {"rows_per_input": rows, "duration_seconds": round(duration, 6), "peak_process_mb": round(peak_memory_mb(), 2), "control_matches": True, "counts": counts, "runtime": result}


if __name__ == "__main__":
    if len(sys.argv) > 1:
        print(json.dumps(worker(int(sys.argv[1]), Path(sys.argv[2]))))
    else:
        workspace = Path(__file__).resolve().parents[1]
        def run(rows):
            with TemporaryDirectory(dir=workspace / ".benchmark-work") as directory:
                completed = subprocess.run([sys.executable, __file__, str(rows), directory], capture_output=True, text=True, timeout=180, env=os.environ.copy())
                if completed.returncode:
                    raise RuntimeError(completed.stderr)
                return json.loads(completed.stdout)
        sequential = []
        for rows in [100000, 300000]:
            runs = [run(rows) for _ in range(2)]
            sequential.append({"rows_per_input": rows, "median_seconds": statistics.median(item["duration_seconds"] for item in runs), "max_peak_process_mb": max(item["peak_process_mb"] for item in runs), "runs": runs})
        started = time.perf_counter()
        with ThreadPoolExecutor(max_workers=2) as pool:
            concurrent = list(pool.map(run, [100000, 100000]))
        result = {"sequential": sequential, "concurrent": {"runs": concurrent, "wall_seconds_including_startup": time.perf_counter() - started, "sum_individual_peaks_mb_upper_bound": sum(item["peak_process_mb"] for item in concurrent)},
                  "method": "Two CSV inputs of N rows; 75% overlapping NF; one-to-one outer merge with amount comparison and full CSV export. Duration excludes generation/imports; peak memory includes them. Fresh workers, two repetitions; concurrent projects isolated."}
        (workspace / "reports/benchmarks/reconcile.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
        print(json.dumps([{key: value for key, value in item.items() if key != "runs"} for item in sequential]))
