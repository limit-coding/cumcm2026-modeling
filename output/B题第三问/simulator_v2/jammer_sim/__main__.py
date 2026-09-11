import argparse
import json
from pathlib import Path
import sys

from .analysis import read_jsonl, summarize_events
from .runner import batch, local_run, remote_run, serve
from .scenario import ERROR_MODELS, LAYOUTS, Scenario, generate


def scenario_args(parser):
    parser.add_argument("--scenario", type=Path, help="load an evaluator scenario JSON")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--count", type=int, choices=range(10, 17))
    parser.add_argument("--layout", choices=LAYOUTS, default="uniform")
    parser.add_argument("--error-model", choices=ERROR_MODELS, default="smooth")
    parser.add_argument("--error-scale", type=float, default=200)
    parser.add_argument("--error-per-channel", action="store_true")


def get_scenario(args):
    if args.scenario:
        return Scenario.load(args.scenario)
    return generate(args.seed, args.count, args.layout, args.error_model,
                    error_scale_m=args.error_scale, error_per_channel=args.error_per_channel)


def main():
    parser = argparse.ArgumentParser(description="Synthetic Q3 simulator. No official cases or scores.")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("generate", help="save a reusable synthetic scene")
    scenario_args(p)
    p.add_argument("--out", type=Path, required=True)
    p = sub.add_parser("demo", help="run an observation-only baseline and save an offline replay")
    scenario_args(p)
    p.add_argument("--out", required=True)
    p.add_argument("--policy", default="baseline", help="baseline, baseline_reverse, or module:function")
    p = sub.add_parser("serve", help="start a single local synthetic HTTP test; closes after exit/timeout")
    scenario_args(p)
    p.add_argument("--out", required=True)
    p.add_argument("--port", type=int, default=2027)
    p.add_argument("--robot-id", default="local-robot")
    p = sub.add_parser("remote", help="run the same policy through an explicitly selected HTTP backend")
    p.add_argument("--url", required=True)
    p.add_argument("--robot-id", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--policy", default="baseline")
    p = sub.add_parser("batch", help="repeatable paired smoke and robustness experiments")
    p.add_argument("--out", required=True)
    p.add_argument("--seeds", type=int, default=20)
    p.add_argument("--start-seed", type=int, default=0)
    p.add_argument("--single-policy", action="store_true")
    p = sub.add_parser("analyze", help="recompute metrics using only a public events.jsonl")
    p.add_argument("events", type=Path)
    p = sub.add_parser("parallel", help="bounded multiprocess runs with resume and static sharding")
    p.add_argument("--out", required=True)
    p.add_argument("--workers", default="auto")
    p.add_argument("--seeds", type=int, default=20)
    p.add_argument("--start-seed", type=int, default=0)
    p.add_argument("--layouts", nargs="+", choices=LAYOUTS, default=list(LAYOUTS))
    p.add_argument("--error-models", nargs="+", choices=ERROR_MODELS, default=list(ERROR_MODELS))
    p.add_argument("--policies", nargs="+", default=["baseline", "baseline_reverse"])
    p.add_argument("--policy-params", type=json.loads, default={})
    p.add_argument("--error-per-channel", action="store_true")
    p.add_argument("--shard-index", type=int, default=0)
    p.add_argument("--shard-count", type=int, default=1)
    p.add_argument("--resume", action="store_true")
    p.add_argument("--retry-failed", action="store_true")
    p.add_argument("--recover-lock", action="store_true")
    p.add_argument("--repair-corrupt", action="store_true")
    p.add_argument("--limit", type=int)
    p.add_argument("--job-timeout", type=float, default=120)
    p.add_argument("--max-retries", type=int, default=1)
    p.add_argument("--max-events", type=int, default=100000)
    p.add_argument("--checkpoint-mode", choices=["sync", "atomic"], default="sync",
                   help="sync fsyncs each result; atomic retains atomic replace but relies on OS writeback")
    p = sub.add_parser("merge", help="validate and combine shard checkpoints without duplicate counting")
    p.add_argument("--inputs", nargs="+", required=True)
    p.add_argument("--out", required=True)
    p = sub.add_parser("benchmark", help="compare real multiprocess throughput on identical scenes")
    p.add_argument("--out", required=True)
    p.add_argument("--workers", nargs="+", type=int, default=[1, 2, 4])
    p.add_argument("--seeds", type=int, default=10)
    p.add_argument("--repeats", type=int, default=3)
    p.add_argument("--checkpoint-mode", choices=["sync", "atomic"], default="sync")
    sub.add_parser("hardware", help="read CPU and optional NVIDIA GPU inventory")
    p = sub.add_parser("gpu-bench", help="optional CUDA candidate filter benchmark; not a GPU simulator")
    p.add_argument("--out", required=True)
    p.add_argument("--devices", nargs="+", type=int, default=[0])
    p.add_argument("--points", type=int, default=1000000)
    p.add_argument("--repeats", type=int, default=7)
    args = parser.parse_args()
    try:
        if args.command == "generate":
            if args.out.exists():
                raise FileExistsError(args.out)
            args.out.parent.mkdir(parents=True, exist_ok=True)
            get_scenario(args).save(args.out)
            result = {"scenario": str(args.out)}
        elif args.command == "demo":
            result = local_run(get_scenario(args), args.out, args.policy)
        elif args.command == "serve":
            result = serve(get_scenario(args), args.out, args.port, args.robot_id)
        elif args.command == "remote":
            result = remote_run(args.url, args.robot_id, args.out, args.policy)
        elif args.command == "batch":
            result = batch(args.out, args.seeds, args.start_seed, not args.single_policy)
        elif args.command == "parallel":
            from .scheduler import experiment, run_parallel
            config = experiment(args.seeds, args.start_seed, args.layouts, args.error_models,
                                args.policies, args.policy_params, args.error_per_channel)
            result = run_parallel(args.out, config, workers=args.workers, resume=args.resume,
                                  shard_index=args.shard_index, shard_count=args.shard_count, limit=args.limit,
                                  job_timeout=args.job_timeout, max_retries=args.max_retries,
                                  retry_failed=args.retry_failed, recover_lock=args.recover_lock,
                                  repair_corrupt=args.repair_corrupt, max_events=args.max_events,
                                  checkpoint_sync=args.checkpoint_mode == "sync")
        elif args.command == "merge":
            from .scheduler import merge
            result = merge(args.inputs, args.out)
        elif args.command == "benchmark":
            from .benchmarks import benchmark
            result = benchmark(args.out, args.workers, args.seeds, args.repeats, args.checkpoint_mode == "sync")
        elif args.command == "hardware":
            from .benchmarks import hardware
            result = hardware()
        elif args.command == "gpu-bench":
            from .gpu import gpu_benchmark
            result = gpu_benchmark(args.out, args.devices, args.points, args.repeats)
        else:
            result = summarize_events(read_jsonl(args.events))
        display = result
        if args.command == "demo":
            display = dict(output_directory=str(Path(args.out).resolve()),
                           replay=str((Path(args.out) / "replay.html").resolve()),
                           passed=result["passed"], error=result["error"],
                           evaluation=result["evaluation"],
                           failed_clear_count=result["public_metrics"]["failed_clear_count"])
        print(json.dumps(display, ensure_ascii=False, indent=2, allow_nan=False))
        if result.get("status") == "interrupted":
            return 130
        if result.get("status") == "scheduler_error" or result.get("failed", 0) > 0:
            return 1
        if args.command == "merge" and not result["complete"]:
            return 1
        if (result.get("passed") is False or result.get("completed") is False
                or (args.command == "batch" and result["passed"] != result["runs"])
                or result.get("integrity_ok") is False):
            return 1
        return 0
    except (OSError, ValueError, ImportError, AttributeError) as exc:
        parser.exit(2, f"{type(exc).__name__}: {exc}\n")


if __name__ == "__main__":
    sys.exit(main())
