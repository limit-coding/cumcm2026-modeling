"""Bounded spawn workers, per-job atomic checkpoints and portable static shards.

Parallelism is between independent synthetic sessions only. An individual
session still receives exactly the same serial actions as v1.
"""
from collections import deque
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import multiprocessing as mp
from multiprocessing.connection import wait
import os
from pathlib import Path
import signal
import socket
import threading
import time
import traceback
import uuid

from .runner import code_hash, metadata, resolve_policy
from .scenario import ERROR_MODELS, LAYOUTS


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                    ensure_ascii=True, allow_nan=False).encode()).hexdigest()


def atomic_json(path, value, sync=True):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    try:
        with temp.open("x", encoding="utf-8") as stream:
            json.dump(value, stream, ensure_ascii=False, sort_keys=True, allow_nan=False)
            stream.write("\n")
            stream.flush()
            if sync:
                os.fsync(stream.fileno())
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def available_cpus():
    n = os.cpu_count() or 1
    if hasattr(os, "sched_getaffinity"):
        n = min(n, len(os.sched_getaffinity(0)))
    # Honour a common cgroup v2 CPU quota when inside a Linux container.
    try:
        quota, period = Path("/sys/fs/cgroup/cpu.max").read_text().split()
        if quota != "max":
            n = min(n, max(1, int(quota) // int(period)))
    except (OSError, ValueError):
        pass
    return max(1, n)


def worker_count(value):
    if value == "auto":
        return min(4, max(1, available_cpus() - 1))
    if value == "all":
        return available_cpus()
    n = int(value)
    if n < 1:
        raise ValueError("workers must be positive, auto, or all")
    return n


def pid_alive(pid):
    """Probe a lock owner without signalling it (os.kill(pid, 0) kills on Windows)."""
    if type(pid) is not int or pid <= 0:
        raise ValueError("invalid lock owner PID")
    if os.name != "nt":
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return False
        except PermissionError:
            return True
        return True
    import ctypes
    from ctypes import wintypes
    if pid > 0xFFFFFFFF:
        raise ValueError("invalid Windows lock owner PID")
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel.WaitForSingleObject.restype = wintypes.DWORD
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.CloseHandle.restype = wintypes.BOOL
    handle = kernel.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE only
    if not handle:
        error = ctypes.get_last_error()
        if error == 87:  # ERROR_INVALID_PARAMETER: no such PID
            return False
        if error == 5:  # Access denied is not evidence of a dead owner.
            return True
        raise ctypes.WinError(error)
    try:
        status = kernel.WaitForSingleObject(handle, 0)
        if status == 0:  # Process handle is signalled after termination.
            return False
        if status == 258:  # WAIT_TIMEOUT: still running.
            return True
        raise ctypes.WinError(ctypes.get_last_error())
    finally:
        kernel.CloseHandle(handle)


class RunLock:
    def __init__(self, out, recover=False):
        self.path = Path(out) / ".scheduler.lock"
        self.token = uuid.uuid4().hex
        self.recover = recover

    def __enter__(self):
        if self.path.exists() and self.recover:
            owner = read_json(self.path)
            if owner["host"] != socket.gethostname():
                raise ValueError("lock belongs to another host; verify its scheduler has stopped before moving its lock")
            if pid_alive(owner["pid"]):
                raise ValueError("scheduler lock owner is still alive")
            self.path.unlink()
        try:
            with self.path.open("x", encoding="utf-8") as stream:
                json.dump(dict(token=self.token, host=socket.gethostname(), pid=os.getpid()), stream)
        except FileExistsError:
            raise ValueError("output is locked; after a hard crash use --recover-lock on the original host") from None
        return self

    def __exit__(self, *args):
        if self.path.exists() and read_json(self.path).get("token") == self.token:
            self.path.unlink()


def experiment(seeds=20, start_seed=0, layouts=LAYOUTS, error_models=ERROR_MODELS,
               policies=("baseline", "baseline_reverse"), policy_params=None, error_per_channel=False):
    if type(seeds) is not int or seeds < 1:
        raise ValueError("seeds must be positive")
    for items, allowed, label in ((layouts, LAYOUTS, "layout"), (error_models, ERROR_MODELS, "error model")):
        if not items or len(set(items)) != len(items) or not set(items) <= set(allowed):
            raise ValueError(f"invalid or duplicated {label}")
    if not policies or len(set(policies)) != len(policies):
        raise ValueError("policies must be nonempty and unique")
    sources = {}
    for policy in policies:
        if policy not in ("baseline", "baseline_reverse"):
            module, name = policy.split(":", 1)
            if not name:
                raise ValueError("policy must be module:function")
            spec = importlib.util.find_spec(module)
            if spec is None or spec.origin is None or not Path(spec.origin).is_file():
                raise ValueError(f"cannot fingerprint policy module: {module}")
            sources[policy] = hashlib.sha256(Path(spec.origin).read_bytes()).hexdigest()
    params = {} if policy_params is None else policy_params
    if not isinstance(params, dict):
        raise ValueError("policy-params must be a JSON object")
    config = dict(schema_version=1, source="synthetic_not_official", code_sha256=code_hash(),
                  seeds=seeds, start_seed=start_seed, layouts=list(layouts), error_models=list(error_models),
                  policies=list(policies), policy_params=params, policy_sources=sources,
                  error_per_channel=bool(error_per_channel))
    config["experiment_id"] = digest(config)
    return config


def jobs_for(config):
    jobs = []
    for layout in config["layouts"]:
        for mode in config["error_models"]:
            for seed in range(config["start_seed"], config["start_seed"] + config["seeds"]):
                for policy in config["policies"]:
                    jobs.append(dict(job_id=f"job-{len(jobs):08d}", index=len(jobs), layout=layout,
                                     error_model=mode, seed=seed, policy=policy))
    return jobs


def execute_job(job, config, max_events=100000):
    from .analysis import summarize_events, verify_evaluation
    from .baseline import run as baseline
    from .client import LocalTransport, Robot
    from .engine import Session
    from .scenario import generate
    started = time.monotonic()
    events, truth, decisions = [], [], []

    def bounded(target):
        def append(row):
            if len(target) >= max_events:
                raise RuntimeError("per-job log record limit reached")
            target.append(row)
        return append

    scene = generate(job["seed"], layout=job["layout"], error_model=job["error_model"],
                     error_per_channel=config["error_per_channel"])
    session = Session(scene, audit=bounded(truth))
    robot = Robot(LocalTransport(session.dispatch), log=bounded(events), prefix="batch")
    error, stop = None, None
    try:
        robot.enter()
        if job["policy"] == "baseline_reverse":
            stop = baseline(robot, bounded(decisions), reverse=True, **config["policy_params"])
        else:
            stop = resolve_policy(job["policy"])(robot, bounded(decisions), **config["policy_params"])
        robot.exit()
    except Exception:
        error = traceback.format_exc(limit=5)
        session.abort()
    public = summarize_events(events)
    evaluation = session.evaluation()
    verification = verify_evaluation(public, evaluation)
    passed = (error is None and public["integrity_ok"] and public["clean_exit"]
              and verification["matches_truth_accounting"]
              and evaluation["cleared_count"] == evaluation["total_targets"])
    result = dict(passed=passed, error=error, stop=stop, evaluation=evaluation, public_metrics=public,
                  verification=verification, elapsed_s=time.monotonic() - started, worker_pid=os.getpid())
    if not passed:
        result["diagnostics"] = dict(scenario=scene.to_dict(), events=events, truth=truth, decisions=decisions)
    return result


def _worker(connection, config, max_events):
    # Limit nested BLAS/OpenMP parallelism before any policy imports.
    for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        os.environ[name] = "1"

    def parent_watch():
        parent = mp.parent_process()
        while parent is not None and parent.is_alive():
            time.sleep(.5)
        os._exit(1)

    threading.Thread(target=parent_watch, daemon=True).start()
    try:
        connection.send({"kind": "ready"})
        while True:
            job = connection.recv()
            if job is None:
                return
            try:
                result = execute_job(job, config, max_events)
            except Exception:
                result = dict(passed=False, error=traceback.format_exc(limit=5),
                              infrastructure_error="worker_exception", worker_pid=os.getpid())
            connection.send(dict(kind="result", job_id=job["job_id"], result=result))
    except (EOFError, BrokenPipeError, ConnectionResetError):
        return
    finally:
        connection.close()


def _spawn(config, max_events):
    parent, child = mp.get_context("spawn").Pipe()
    process = mp.get_context("spawn").Process(target=_worker, args=(child, config, max_events), daemon=True)
    process.start()
    child.close()
    return dict(process=process, connection=parent, job=None, ready=False, started=time.monotonic())


def _stop(worker):
    worker["connection"].close()
    process = worker["process"]
    if process.is_alive():
        process.terminate()
    process.join(timeout=2)
    if process.is_alive():
        process.kill()
        process.join(timeout=2)
    process.close()


def load_record(path, experiment_id, job):
    record = read_json(path)
    checksum = record.pop("checksum", None)
    if (checksum != digest(record) or record.get("experiment_id") != experiment_id or record.get("job") != job
            or not isinstance(record.get("result", {}).get("passed"), bool)):
        raise ValueError(f"invalid checkpoint: {path}")
    return record


def summarize(config, shard, records, wall_s, workers, status, error=None):
    by_policy = {}
    for policy in config["policies"]:
        subset = [r for r in records.values() if r["job"]["policy"] == policy]
        good = [r for r in subset if r["result"]["passed"]]
        times = [r["result"]["evaluation"]["virtual_time_s"] for r in good]
        by_policy[policy] = dict(completed=len(subset), passed=len(good),
                                mean_virtual_time_s=sum(times) / len(times) if times else None)
    total = sum(1 for j in jobs_for(config) if j["index"] % shard["count"] == shard["index"])
    done, passed = len(records), sum(r["result"]["passed"] for r in records.values())
    return dict(source="synthetic_not_official", experiment_id=config["experiment_id"], status=status,
                expected_jobs=total, completed=done, passed=passed, failed=done-passed, pending=total-done,
                complete=done == total, all_passed=done == total and passed == total,
                invocation_wall_s=wall_s, workers=workers, shard=shard, policies=by_policy, error=error)


def run_parallel(out, config, workers="auto", resume=False, shard_index=0, shard_count=1,
                 limit=None, job_timeout=120, max_retries=1, retry_failed=False,
                 recover_lock=False, repair_corrupt=False, max_events=100000, progress=True,
                 checkpoint_sync=True):
    workers = worker_count(workers)
    if (shard_count < 1 or not 0 <= shard_index < shard_count or job_timeout <= 0
            or max_retries < 0 or max_events < 1 or limit is not None and limit < 0):
        raise ValueError("invalid shard, limit, timeout, retry, or log bound")
    out = Path(out)
    if resume:
        if not out.is_dir():
            raise ValueError("resume directory does not exist")
    else:
        out.mkdir(parents=True, exist_ok=False)
    shard = dict(index=shard_index, count=shard_count)
    identity = dict(experiment=config, shard=shard)
    with RunLock(out, recover_lock):
        if resume:
            if read_json(out / "experiment.json") != identity:
                raise ValueError("resume configuration/code differs; use the original configuration or a new output directory")
        else:
            atomic_json(out / "experiment.json", identity)
        assigned = [j for j in jobs_for(config) if j["index"] % shard_count == shard_index]
        records, pending = {}, deque()
        for job in assigned:
            path = out / "checkpoints" / (job["job_id"] + ".json")
            if path.exists():
                try:
                    records[job["job_id"]] = load_record(path, config["experiment_id"], job)
                except (ValueError, KeyError, TypeError):
                    if not repair_corrupt:
                        raise ValueError(f"corrupt checkpoint {path}; inspect or resume with --repair-corrupt") from None
                    quarantine = out / "corrupt" / (path.name + "." + uuid.uuid4().hex)
                    quarantine.parent.mkdir(exist_ok=True)
                    path.rename(quarantine)
            if job["job_id"] not in records or retry_failed and not records[job["job_id"]]["result"]["passed"]:
                pending.append(job)
        if limit is not None:
            pending = deque(list(pending)[:limit])
        scheduled = len(pending)
        if progress:
            print(f"{len(records)}/{len(assigned)} checkpoints present; scheduling {scheduled} jobs with {min(workers, scheduled)} workers", flush=True)
        started = time.monotonic()
        pool, attempts = [], {}
        status, error = "finished", None

        def checkpoint(job, result):
            key = job["job_id"]
            previous = records.get(key)
            attempt = 1 + (previous["attempt"] if previous else 0)
            if previous:
                atomic_json(out / "history" / f"{key}-{previous['attempt']}.json", previous)
            diagnostics = result.pop("diagnostics", None)
            if diagnostics is not None:
                diag_path = out / "failures" / f"{key}-{attempt}.json"
                atomic_json(diag_path, diagnostics)
                result["diagnostics_file"] = str(diag_path.relative_to(out))
            record = dict(experiment_id=config["experiment_id"], job=job, result=result, attempt=attempt)
            atomic_json(out / "checkpoints" / (key + ".json"), {**record, "checksum": digest(record)}, sync=checkpoint_sync)
            records[key] = record

        def interrupted(signum, frame):
            raise KeyboardInterrupt

        old_term = None
        if threading.current_thread() is threading.main_thread():
            old_term = signal.signal(signal.SIGTERM, interrupted)
        try:
            pool = [_spawn(config, max_events) for _ in range(min(workers, scheduled))]
            while pending or any(w["job"] is not None for w in pool):
                for w in pool:
                    if w["ready"] and w["job"] is None and pending:
                        job = pending.popleft()
                        w["job"], w["started"] = job, time.monotonic()
                        w["connection"].send(job)
                readable = set(wait([w["connection"] for w in pool], timeout=.05))
                for w in list(pool):
                    if w["connection"] in readable:
                        try:
                            message = w["connection"].recv()
                        except (EOFError, OSError):
                            message = None
                        if message and message["kind"] == "ready":
                            w["ready"] = True
                        elif message and message["kind"] == "result":
                            job = w["job"]
                            if job is None or message["job_id"] != job["job_id"]:
                                raise RuntimeError("worker returned a mismatched job")
                            checkpoint(job, message["result"])
                            w["job"] = None
                            if progress and len(records) % 100 == 0:
                                print(f"Checkpointed {len(records)}/{len(assigned)} jobs", flush=True)
                    timeout = time.monotonic() - w["started"] > (job_timeout if w["job"] else 30)
                    failed = not w["process"].is_alive() or (not w["ready"] or w["job"] is not None) and timeout
                    if failed:
                        job = w["job"]
                        reason = "job_timeout" if timeout and job else "worker_exit"
                        exitcode = w["process"].exitcode
                        _stop(w)
                        pool.remove(w)
                        if job is None:
                            raise RuntimeError("worker failed during startup or while idle")
                        key = job["job_id"]
                        attempts[key] = attempts.get(key, 0) + 1
                        if attempts[key] <= max_retries:
                            pending.appendleft(job)
                        else:
                            checkpoint(job, dict(passed=False, error=reason, infrastructure_error=reason, exitcode=exitcode))
                        if pending:
                            pool.append(_spawn(config, max_events))
                if pending and not pool:
                    pool.append(_spawn(config, max_events))
        except KeyboardInterrupt:
            status = "interrupted"
        except Exception:
            status, error = "scheduler_error", traceback.format_exc(limit=5)
        finally:
            for w in pool:
                _stop(w)
            if old_term is not None:
                signal.signal(signal.SIGTERM, old_term)
        summary = summarize(config, shard, records, time.monotonic()-started, workers, status, error)
        summary["checkpoint_sync"] = checkpoint_sync
        atomic_json(out / "summary.json", summary)
        atomic_json(out / "results.json", [records[k] for k in sorted(records)])
        return summary


def merge(inputs, out):
    if not inputs:
        raise ValueError("at least one shard directory is required")
    config, records, sources = None, {}, []
    for folder in map(Path, inputs):
        identity = read_json(folder / "experiment.json")
        if config is None:
            config = identity["experiment"]
        elif identity["experiment"] != config:
            raise ValueError("shards have different experiment configurations/code")
        shard = identity["shard"]
        expected = {j["job_id"]: j for j in jobs_for(config) if j["index"] % shard["count"] == shard["index"]}
        for path in sorted((folder / "checkpoints").glob("*.json")):
            key = path.stem
            if key not in expected or key in records:
                raise ValueError(f"unexpected or duplicate job: {key}")
            records[key] = load_record(path, config["experiment_id"], expected[key])
        sources.append(str(folder.resolve()))
    destination = Path(out)
    destination.mkdir(parents=True, exist_ok=False)
    summary = summarize(config, dict(index=0, count=1), records, 0, None, "merged")
    summary["input_shards"] = sources
    atomic_json(destination / "experiment.json", dict(experiment=config, shard=dict(index=0, count=1)))
    atomic_json(destination / "summary.json", summary)
    atomic_json(destination / "results.json", [records[k] for k in sorted(records)])
    return summary
