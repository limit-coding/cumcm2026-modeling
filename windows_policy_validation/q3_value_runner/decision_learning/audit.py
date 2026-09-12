"""Independent evidence re-computation and public-action replay, without policy execution."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
import gzip
import json
import multiprocessing
from pathlib import Path
import time
from adaptive_learning.common import read, save, now, digest, canonical
from adaptive_learning.make_splits import audit_splits
from adaptive_learning.statistics import paired
from .common import check_study
from .evaluate import candidate_id
from .pipeline import BASELINE, LEARNED
from .search import fitness, update


def replay(task):
    study, path = map(Path, task)
    from adaptive_learning.policy_factory import check_baseline
    check_baseline()
    from jammer_sim.engine import Session
    from jammer_sim.scenario import Scenario
    row = read(path)
    session = Session(Scenario.load(study / row["case"]["path"]))
    requests, pending, count = [], None, 0
    try:
        with gzip.open(path.parent / "events.jsonl.gz", "rt", encoding="utf-8") as stream:
            for line in stream:
                event = json.loads(line)
                if event["kind"] == "request":
                    if pending is not None:
                        raise ValueError("Unanswered request")
                    pending = event
                    requests.append(dict(path=event["path"], position=event["request"].get("position"),
                                         channel=event["request"].get("channel")))
                elif event["kind"] == "response":
                    if pending is None or event["request_id"] != pending["request"]["request_id"]:
                        raise ValueError("Unmatched response")
                    status, response = session.dispatch(pending["path"], canonical(pending["request"]).encode())
                    ignored = {"real_timestamp_ms", "remaining_real_duration_s"}
                    if status != event["http_status"] or {k: v for k, v in response.items() if k not in ignored} != {k: v for k, v in event["response"].items() if k not in ignored}:
                        raise ValueError(f"Replay response differs at action {count}")
                    pending = None
                    count += 1
                elif event["kind"] != "attempt":
                    raise ValueError("Unexpected log event")
        if pending is not None or digest(requests) != row["action_trace_sha256"]:
            raise ValueError("Incomplete/modified trace")
        final = session.evaluation()
        if final["cleared_count"] != final["total_targets"] or final["end_reason"] != "user_exit":
            raise ValueError("Replay incomplete")
        if final["virtual_time_s"] != row["virtual_time_s"] or row["seconds_per_target"] != final["virtual_time_s"] / final["total_targets"]:
            raise ValueError("Replay cost differs")
        return dict(path=str(path.relative_to(study)), passed=True, actions=count)
    except Exception as exc:
        return dict(path=str(path.relative_to(study)), passed=False, actions=count,
                    error=f"{type(exc).__name__}: {exc}")


def audit(study, workers=40):
    study = Path(study).resolve()
    manifest = check_study(study)
    splits = read(study / "splits.json")
    split_check = audit_splits(study)
    rows, paths, failures = {}, [], []
    candidate = read(study / "candidate.json") if (study / "candidate.json").exists() else None
    if candidate and digest(candidate) != read(study / "candidate_seal.json")["candidate_sha256"]:
        raise ValueError("Broken candidate seal")
    for path in sorted((study / "runs").rglob("summary.json")):
        row = read(path)
        phase, name = path.relative_to(study / "runs").parts[:2]
        if candidate_id(row["spec"]) != name:
            raise ValueError("Spec mismatch")
        if row["signature"] != digest(dict(manifest=manifest, case=row["case"], spec=row["spec"])):
            raise ValueError("Signature mismatch")
        if row["case"] not in splits[phase]:
            raise ValueError("Unmanifested map")
        if phase in ("test", "stress"):
            if candidate is None or read(path.parent / "attempt.json")["started_at"] < candidate["created_at"]:
                raise ValueError("Confirmation before freeze")
        group = rows.setdefault((phase, name), {})
        if row["case"]["id"] in group:
            raise ValueError("Duplicate run")
        group[row["case"]["id"]] = row
        if row["valid"]:
            checks = row["audit"]
            if not all(checks[k] for k in ("full_clear", "complete", "normal_exit", "evaluator_agrees")) or max(checks["max_inclusion_violation_m"], checks["max_clear_certificate_violation_m"]) >= 1e-6 or checks["time_error_s"] >= 1e-7:
                raise ValueError("Invalid audit accepted")
            paths.append(path)
        else:
            failures.append(dict(path=str(path.relative_to(study)), error=row.get("error"), phase=phase))
    baseline_id, learned_id = candidate_id(BASELINE), candidate_id(LEARNED)
    def get(phase, name, ids=None):
        records = rows[(phase, name)]
        ids = [r["id"] for r in splits[phase]] if ids is None else ids
        return [records[k] for k in ids]
    small = manifest["contract"]["small_train_ids"]
    feedback = 0
    for name in ["screen.json", "random_control.json"] + [f"generation_{i:02d}.json" for i in range(manifest["contract"]["generations"])]:
        path = study / name
        if not path.exists():
            continue
        for trial in read(path)["trials"]:
            actual = fitness(get("train", trial["candidate_id"], small), get("train", baseline_id, small))
            if abs(actual - trial["fitness"]) > 1e-10:
                raise ValueError("Training feedback mismatch")
            feedback += 1
        if name.startswith("generation_"):
            before = read(study / name.replace(".json", "_pending.json"))
            for state, group, expected in zip(before["states"], before["groups"], read(path)["next_states"]):
                trials = [dict(spec=s, fitness=fitness(get("train", candidate_id(s), small), get("train", baseline_id, small))) for s in {candidate_id(s): s for s in group}.values()]
                actual = update(state, trials, manifest["contract"]["elite_count"])
                if digest(actual) != digest(expected):
                    raise ValueError("CEM update mismatch")
    if (study / "full_training.json").exists():
        full = read(study / "full_training.json")
        for trial in full["trials"]:
            actual = paired(get("train", trial["candidate_id"]), get("train", baseline_id))
            if digest(actual) != digest(full["summaries"][trial["candidate_id"]]):
                raise ValueError("Full training summary mismatch")
    if (study / "development.json").exists():
        for name, expected in read(study / "development.json")["summaries"].items():
            if digest(paired(get("development", name), get("development", baseline_id))) != digest(expected):
                raise ValueError("Development summary mismatch")
    if (study / "validation.json").exists():
        validation = read(study / "validation.json")
        for phase in ("test", "stress"):
            for key, reference in (("against_bounded", baseline_id), ("against_learned", learned_id)):
                if digest(paired(get(phase, candidate["candidate_id"]), get(phase, reference), resamples=10000)) != digest(validation[key][phase]):
                    raise ValueError("Confirmation summary mismatch")
    replayed, started = [], time.monotonic()
    with ProcessPoolExecutor(max_workers=workers, mp_context=multiprocessing.get_context("spawn")) as pool:
        futures = [pool.submit(replay, (str(study), str(path))) for path in paths]
        for future in as_completed(futures):
            replayed.append(future.result())
            if time.monotonic() - started > 30:
                print(canonical(dict(stage="audit_replay", done=len(replayed), total=len(paths))), flush=True)
                started = time.monotonic()
    result = dict(created_at=now(), split_check=split_check, source_hashes_verified=True,
                  training_feedback_recomputed=feedback, completed_valid_runs=len(paths), failed_runs_retained=failures,
                  actions_replayed=sum(r["actions"] for r in replayed),
                  replay_failures=[r for r in replayed if not r["passed"]],
                  runs_by_phase=dict(Counter(phase for phase, name in rows for _ in rows[(phase, name)])),
                  passed=all(r["passed"] for r in replayed) and not any(r["phase"] in ("test", "stress") for r in failures))
    save(study / "independent_audit.json", result)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--study", required=True)
    p.add_argument("--workers", type=int, default=40)
    args = p.parse_args()
    print(canonical(audit(args.study, args.workers)), flush=True)
