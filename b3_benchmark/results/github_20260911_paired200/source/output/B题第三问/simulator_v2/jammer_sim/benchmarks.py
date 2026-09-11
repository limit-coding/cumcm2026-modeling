"""Measure actual end-to-end throughput, including spawn and checkpoints."""
import json
import os
from pathlib import Path
import platform
import shutil
import statistics
import subprocess

from .scheduler import atomic_json, available_cpus, digest, experiment, read_json, run_parallel


def hardware():
    result = dict(host=platform.node(), platform=platform.platform(), python=platform.python_version(),
                  logical_cpus=os.cpu_count(), available_cpus=available_cpus(), gpus=[])
    if shutil.which("nvidia-smi"):
        try:
            response = subprocess.run(["nvidia-smi", "--query-gpu=index,name,memory.total,memory.used,utilization.gpu",
                                       "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10)
            result["nvidia_smi_exitcode"] = response.returncode
            for line in response.stdout.splitlines():
                index, name, total, used, utilization = [part.strip() for part in line.split(",")]
                result["gpus"].append(dict(index=int(index), name=name, memory_total_mib=int(total),
                                          memory_used_mib=int(used), utilization_percent=int(utilization)))
        except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
            result["gpu_detection_error"] = str(exc)
    return result


def physics_digest(records):
    rows = []
    for record in sorted(records, key=lambda r: r["job"]["job_id"]):
        result = record["result"]
        evaluation = {k: v for k, v in result.get("evaluation", {}).items() if k != "program_runtime_s"}
        rows.append(dict(job=record["job"], passed=result["passed"], evaluation=evaluation))
    return digest(rows)


def benchmark(out, workers=(1, 2, 4), seeds=10, repeats=3, checkpoint_sync=True):
    if not workers or 1 not in workers or any(w < 1 for w in workers) or len(set(workers)) != len(workers) or repeats < 1:
        raise ValueError("benchmark needs distinct positive worker counts including 1, and positive repeats")
    out = Path(out)
    out.mkdir(parents=True, exist_ok=False)
    config = experiment(seeds=seeds)
    rows, reference = [], None
    for repetition in range(repeats):
        # Alternate order to reduce a simple warm-up/temperature ordering bias.
        order = list(workers) if repetition % 2 == 0 else list(reversed(workers))
        for count in order:
            target = out / f"workers-{count}-repeat-{repetition}"
            result = run_parallel(target, config, workers=str(count), progress=False, checkpoint_sync=checkpoint_sync)
            fingerprint = physics_digest(read_json(target / "results.json"))
            reference = fingerprint if reference is None else reference
            if not result["all_passed"] or fingerprint != reference:
                raise RuntimeError("benchmark physics/completeness mismatch; outputs retained")
            rows.append(dict(workers=count, repetition=repetition, wall_s=result["invocation_wall_s"],
                             jobs=result["completed"], physics_digest=fingerprint))
            print(f"workers={count}, repetition={repetition}: {result['completed']} jobs in {result['invocation_wall_s']:.3f}s", flush=True)
    medians = {count: statistics.median(r["wall_s"] for r in rows if r["workers"] == count) for count in workers}
    summary = dict(source="synthetic_not_official", hardware=hardware(), experiment_id=config["experiment_id"],
                   includes="spawn, simulation, public-log verification, checkpoint writes, worker cleanup",
                   excludes="final aggregate JSON export", checkpoint_sync=checkpoint_sync,
                   physics_identical=True, repeats=repeats, runs=rows,
                   comparison=[dict(workers=count, median_wall_s=medians[count], speedup=medians[1]/medians[count]) for count in workers])
    atomic_json(out / "benchmark.json", summary)
    return summary
