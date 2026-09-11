"""Local runs, repeatable paired experiments, and server lifecycle."""
from datetime import datetime, timezone
import hashlib
import importlib
import json
from pathlib import Path
import statistics
import threading

from . import __version__
from .analysis import read_jsonl, summarize_events, verify_evaluation
from .baseline import run as baseline
from .client import HttpTransport, JsonlWriter, LocalTransport, Robot
from .engine import Session
from .report import write_report
from .scenario import ERROR_MODELS, LAYOUTS, generate
from .server import make_server


def save_json(path, data):
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def new_directory(path):
    path = Path(path)
    path.mkdir(parents=True, exist_ok=False)
    return path


def code_hash():
    h = hashlib.sha256()
    for p in sorted(Path(__file__).parent.glob("*.py")):
        h.update(p.name.encode())
        h.update(p.read_bytes())
    return h.hexdigest()


def metadata(**fields):
    return dict(simulator_version=__version__, code_sha256=code_hash(),
                created_at_utc=datetime.now(timezone.utc).isoformat(), **fields)


def resolve_policy(spec):
    if spec == "baseline":
        return baseline
    if spec == "baseline_reverse":
        return lambda robot, log: baseline(robot, log, reverse=True)
    module, function = spec.split(":", 1)
    return getattr(importlib.import_module(module), function)


def local_run(scenario, out, policy="baseline"):
    # Validate the policy before creating output files or entering a session.
    solve = resolve_policy(policy)
    out = new_directory(out)
    scenario.save(out / "scenario.json")
    info = metadata(source="synthetic_not_official", backend="local", policy=policy,
                    seed=scenario.seed, error_model=scenario.error_model, status="running")
    save_json(out / "run.json", info)
    events, truth, decisions = (JsonlWriter(out / name) for name in ("events.jsonl", "truth.jsonl", "decisions.jsonl"))
    session = Session(scenario, audit=truth)
    robot = Robot(LocalTransport(session.dispatch), log=events, prefix="run")
    error, stop = None, None
    try:
        robot.enter()
        stop = solve(robot, decisions)
        if session.state == "active":
            robot.exit()
    except Exception as exc:
        error = f"{type(exc).__name__}: {exc}"
        # Retain the failed state; never report an incomplete run as a success.
        session.abort()
    finally:
        events.close()
        truth.close()
        decisions.close()
    public = summarize_events(read_jsonl(out / "events.jsonl"))
    evaluation = session.evaluation()
    verification = verify_evaluation(public, evaluation)
    summary = dict(source="synthetic_not_official", policy=policy, policy_stop=stop,
                   error=error, evaluation=evaluation, public_metrics=public, verification=verification)
    summary["passed"] = (error is None and public["integrity_ok"] and public["clean_exit"]
                         and verification["matches_truth_accounting"]
                         and evaluation["cleared_count"] == evaluation["total_targets"])
    save_json(out / "summary.json", summary)
    info.update(status="passed" if summary["passed"] else "failed", policy_stop=stop, error=error)
    save_json(out / "run.json", info)
    write_report(out / "replay.html", scenario, read_jsonl(out / "truth.jsonl"), summary)
    return summary


def remote_run(url, robot_id, out, policy="baseline"):
    solve = resolve_policy(policy)
    out = new_directory(out)
    info = metadata(source="remote_unverified", backend="http", url=url, policy=policy, status="running")
    save_json(out / "run.json", info)
    events, decisions = JsonlWriter(out / "events.jsonl"), JsonlWriter(out / "decisions.jsonl")
    robot = Robot(HttpTransport(url), robot_id=robot_id, log=events, prefix="remote")
    error, stop = None, None
    try:
        robot.enter()
        stop = solve(robot, decisions)
        robot.exit()
    except Exception as exc:
        error = f"{type(exc).__name__}: {exc}"
    finally:
        events.close()
        decisions.close()
    summary = dict(source="remote_unverified", policy=policy, policy_stop=stop, error=error,
                   public_metrics=summarize_events(read_jsonl(out / "events.jsonl")))
    summary["completed"] = error is None and summary["public_metrics"]["clean_exit"] and summary["public_metrics"]["integrity_ok"]
    save_json(out / "summary.json", summary)
    info.update(status="completed" if summary["completed"] else "failed", error=error)
    save_json(out / "run.json", info)
    return summary


def serve(scenario, out, port=2027, robot_id="local-robot"):
    out = new_directory(out)
    scenario.save(out / "scenario.json")
    truth = JsonlWriter(out / "truth.jsonl")
    session = Session(scenario, robot_id=robot_id, audit=truth)
    info = metadata(source="synthetic_not_official", backend="http_server", seed=scenario.seed, status="running")
    save_json(out / "run.json", info)
    try:
        server = make_server(session, port)
    except Exception:
        truth.close()
        info.update(status="startup_failed")
        save_json(out / "run.json", info)
        raise
    stopped = threading.Event()

    def monitor():
        while not stopped.wait(0.05):
            if session.poll() == "ended":
                server.shutdown()
                return

    watcher = threading.Thread(target=monitor, daemon=True)
    watcher.start()
    print(f"Synthetic Q3 interface ready: http://127.0.0.1:{server.server_port} (robot_id={robot_id})", flush=True)
    try:
        server.serve_forever(poll_interval=0.05)
    except KeyboardInterrupt:
        session.abort()
    finally:
        stopped.set()
        server.server_close()
        watcher.join(timeout=1)
        if session.state != "ended":
            session.abort()
        truth.close()
    evaluation = session.evaluation()
    save_json(out / "summary.json", evaluation)
    info.update(status="ended", end_reason=session.end_reason)
    save_json(out / "run.json", info)
    write_report(out / "replay.html", scenario, read_jsonl(out / "truth.jsonl"), evaluation)
    return evaluation


def batch(out, seeds=20, start_seed=0, paired=True):
    if seeds <= 0:
        raise ValueError("seeds must be positive")
    out = new_directory(out)
    rows, scenarios = [], []
    policies = ("baseline", "baseline_reverse") if paired else ("baseline",)
    for layout in LAYOUTS:
        for error_model in ERROR_MODELS:
            for seed in range(start_seed, start_seed + seeds):
                scenario = generate(seed, layout=layout, error_model=error_model)
                case_id = f"{layout}-{error_model}-{seed}"
                scenarios.append(dict(case_id=case_id, scenario=scenario.to_dict()))
                for policy in policies:
                    events, truth, decisions = [], [], []
                    session = Session(scenario, audit=truth.append)
                    robot = Robot(LocalTransport(session.dispatch), log=events.append, prefix="batch")
                    error = None
                    try:
                        robot.enter()
                        stop = resolve_policy(policy)(robot, decisions.append)
                        robot.exit()
                    except Exception as exc:
                        error = f"{type(exc).__name__}: {exc}"
                        stop = None
                        session.abort()
                    public, evaluation = summarize_events(events), session.evaluation()
                    verification = verify_evaluation(public, evaluation)
                    passed = (error is None and public["integrity_ok"] and public["clean_exit"]
                              and verification["matches_truth_accounting"]
                              and evaluation["cleared_count"] == evaluation["total_targets"])
                    rows.append(dict(case_id=case_id, policy=policy, passed=passed, error=error,
                                     stop=stop["reason"] if stop else None, **evaluation,
                                     failed_clear_count=public["failed_clear_count"]))
                    if not passed:
                        failure = new_directory(out / f"failure-{case_id}-{policy}")
                        for name, records in (("events", events), ("truth", truth), ("decisions", decisions)):
                            (failure / f"{name}.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf-8")
                        scenario.save(failure / "scenario.json")
            print(f"Checked {layout} / {error_model}: {seeds} scenes × {len(policies)} policies", flush=True)
    grouped = {}
    for policy in policies:
        selected = [r for r in rows if r["policy"] == policy]
        durations = [r["virtual_time_s"] for r in selected]
        grouped[policy] = dict(runs=len(selected), passed=sum(r["passed"] for r in selected),
                               mean_virtual_time_s=statistics.mean(durations),
                               median_virtual_time_s=statistics.median(durations),
                               min_virtual_time_s=min(durations), max_virtual_time_s=max(durations),
                               mean_failed_clear_count=statistics.mean(r["failed_clear_count"] for r in selected))
    comparison = None
    if paired:
        lookup = {(r["case_id"], r["policy"]): r for r in rows}
        differences = [lookup[(c["case_id"], "baseline_reverse")]["virtual_time_s"]
                       - lookup[(c["case_id"], "baseline")]["virtual_time_s"] for c in scenarios]
        comparison = dict(definition="baseline_reverse minus baseline on identical synthetic scenes",
                          pairs=len(differences), mean_delta_virtual_time_s=statistics.mean(differences),
                          reverse_faster=sum(x < 0 for x in differences), equal=sum(x == 0 for x in differences))
    summary = metadata(source="synthetic_not_official", scenario_count=len(scenarios), runs=len(rows),
                       passed=sum(r["passed"] for r in rows), seeds=seeds, start_seed=start_seed,
                       error_models=list(ERROR_MODELS), layouts=list(LAYOUTS), policies=grouped,
                       paired_comparison=comparison)
    save_json(out / "scenarios.json", scenarios)
    save_json(out / "results.json", rows)
    save_json(out / "summary.json", summary)
    return summary
