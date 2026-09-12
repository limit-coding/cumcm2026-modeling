"""Same-scene evaluation in separate sessions with evaluator-only correctness checks."""
from concurrent.futures import ProcessPoolExecutor, as_completed
import gzip
import hashlib
import json
import math
import multiprocessing
from pathlib import Path
import time
import traceback
import shutil
import uuid

from adaptive_learning.common import canonical, digest, now, read, save

from adaptive_learning.policy_factory import check_baseline, config
from .policy import ValuePolicy
from .common import normalize_spec


def candidate_id(spec):
    return "p_" + digest(normalize_spec(spec))[:16]


def run_case(scenario_path, spec, *, model=None, log_directory=None):
    """Truth is used only by the auditing subclass after public actions, never for scoring."""
    check_baseline()
    import numpy as np
    from shapely.geometry import Point, Polygon
    from jammer_sim.scenario import Scenario
    from jammer_sim.engine import Session
    from jammer_sim.client import LocalTransport, Robot
    from released_transfer_model import Hybrid

    spec = normalize_spec(spec)
    original = spec["mode"] == "bounded"
    values = {}
    scenario = Scenario.load(scenario_path)
    session = Session(scenario)
    events, decisions = [], []
    robot = Robot(LocalTransport(session.dispatch), log=events.append, prefix="learning")
    truth = {t.channel: Point(t.x, t.y) for t in scenario.targets}
    violations, clear_violations = [], []
    accounting_us = [0]
    last_public = [None]
    parent = Hybrid if original else ValuePolicy

    class Audited(parent):
        def call(self, path, p=None, ch=None):
            before = self.position.copy()
            previous = self.channel
            result = super().call(path, p, ch)
            if p is not None:
                accounting_us[0] += round(math.dist(before, p) / 5. * 1_000_000)
                if path == "/measure":
                    accounting_us[0] += 5_000_000 + int(previous != ch) * 1_000_000
                elif path == "/clear":
                    accounting_us[0] += 3_000_000 + int(result["clear_result"] == "success") * 2_000_000
            last_public[0] = (path, None if p is None else tuple(p), ch, result)
            return result

        def measure(self, ch, q):
            result = super().measure(ch, q)
            if ch in self.known:
                violations.append(float(Polygon(self.known[ch]).distance(truth[ch])))
            return result

        def clear(self, ch, q):
            previous = last_public[0]
            near = (previous is not None and previous[0] == "/measure" and previous[2] == ch
                    and previous[1] == tuple(q) and previous[3].get("measure_result") == "near")
            if not near:
                violation = (max(0., float(np.linalg.norm(self.known[ch] - q, axis=1).max()) - 20.)
                             if ch in self.known else 1e9)
                clear_violations.append(violation)
            return super().clear(ch, q)

    kwargs = {"research_variant": "bounded"} if original else {"model": model, "margin_s": spec.get("margin_s", 5.), "intervention": spec.get("intervention")}
    controller = Audited(lambda path, args: robot.action(path, **args), config(), decisions.append, **kwargs)
    started = time.monotonic()
    error = None
    try:
        policy_result = controller.run()
    except Exception as exc:
        error = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
        policy_result = {"complete": False, "stop_reason": f"exception: {type(exc).__name__}: {exc}",
                         "cleared_count": len(controller.cleared), "virtual_time_s": controller.virtual_time}
    evaluation = session.evaluation()
    if session.state != "ended":
        session.abort()
    total = evaluation["total_targets"]
    elapsed = time.monotonic() - started
    time_error = abs(evaluation["virtual_time_s"] - accounting_us[0] / 1_000_000)
    agrees = (policy_result["cleared_count"] == evaluation["cleared_count"]
              and abs(policy_result["virtual_time_s"] - evaluation["virtual_time_s"]) < 1e-7)
    audit = {"full_clear": evaluation["cleared_count"] == total,
             "complete": bool(policy_result.get("complete")),
             "normal_exit": evaluation["end_reason"] == "user_exit",
             "max_inclusion_violation_m": max(violations, default=0.),
             "max_clear_certificate_violation_m": max(clear_violations, default=0.),
             "inclusion_checks": len(violations), "clear_certificate_checks": len(clear_violations),
             "time_error_s": time_error, "evaluator_agrees": agrees}
    valid = (error is None and audit["full_clear"] and audit["complete"] and audit["normal_exit"]
             and agrees and time_error < 1e-7 and audit["max_inclusion_violation_m"] < 1e-6
             and audit["max_clear_certificate_violation_m"] < 1e-6)
    requests = [{"path": e["path"], "position": e["request"].get("position"),
                 "channel": e["request"].get("channel")}
                for e in events if e.get("kind") == "request"]
    result = {"valid": valid, "status": "complete" if valid else "failed",
              "parameters": values, "spec": spec, "original_baseline": original,
              "virtual_time_s": evaluation["virtual_time_s"], "total_targets": total,
              "cleared_count": evaluation["cleared_count"],
              "seconds_per_target": evaluation["virtual_time_s"] / total,
              "wall_time_s": elapsed, "audit": audit, "policy": policy_result,
              "evaluation": evaluation, "error": error, "action_trace_sha256": digest(requests),
              "source": "local synthetic scenario; not official", "created_at": now()}
    if log_directory is not None:
        folder = Path(log_directory)
        folder.mkdir(parents=True, exist_ok=True)
        for name, records in (("events", events), ("decisions", decisions)):
            with gzip.open(folder / f"{name}.jsonl.gz", "wt", encoding="utf-8") as stream:
                for record in records:
                    stream.write(canonical(record) + "\n")
    return result

