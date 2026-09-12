"""Independent seal, selection, summary and complete public-action replay audit."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
import hashlib
import multiprocessing
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from adaptive_learning.common import read, save, digest, canonical, now
from adaptive_learning.statistics import paired, gates
from decision_learning.audit import replay
from decision_learning.reports.final_comparison import check, key, BOUNDED, LEARNED


def audit(study, workers=40):
    study = Path(study).resolve()
    manifest = check(study)
    if manifest["source"] == "synthetic_not_official":
        inputs = {name: read(study / "selection_inputs" / (name + ".json"))
                  for name in ("cem_development", "cem_full_training", "value_tuning")}
        if any(digest(data) != manifest["upstream"][name + "_sha256"] for name, data in inputs.items()):
            raise ValueError("Upstream candidate-selection inputs differ")
        dev, train, tune = inputs["cem_development"], inputs["cem_full_training"], inputs["value_tuning"]
        expected = [BOUNDED, LEARNED, dict(family="cem", spec=dev["selected_spec"])]
        permitted = []
        for trial in train["trials"]:
            relevant = [train["summaries"][trial["candidate_id"]]]
            if trial["candidate_id"] in dev["summaries"]:
                relevant.append(dev["summaries"][trial["candidate_id"]])
            if all(s["all_valid"] and s["worst_regression_pct"] <= 10.
                   and max(g["regression_pct"] for g in s["by_count"].values()) <= 1. for s in relevant):
                permitted.append(trial)
        if permitted:
            ranked = sorted(permitted, key=lambda t: (train["summaries"][t["candidate_id"]]["candidate_mean"], t["candidate_id"]))
            expected.append(dict(family="cem", spec=ranked[0]["spec"]))
        expected += [dict(family="value", spec=s) for s in tune["selected"]]
        expected = list({key(c): c for c in expected}.values())
        if expected != manifest["candidates"] or len(expected) > 7:
            raise ValueError("Candidate pool differs from the prespecified two-learner selection")
    splits = read(study / "splits.json")
    seen = set()
    for records in splits.values():
        for record in records:
            fingerprint = digest(read(study / record["path"]))
            if fingerprint != record["scenario_sha256"] or fingerprint in seen:
                raise ValueError("Scenario changed or duplicated across splits")
            seen.add(fingerprint)
    sealed = read(study / "candidate.json")
    development = read(study / "development.json")
    validation = read(study / "validation.json")
    if (digest(sealed) != read(study / "candidate_seal.json")["sha256"]
            or sealed["manifest_sha256"] != digest(manifest)
            or sealed["development_sha256"] != digest(development)
            or sealed["test_used_for_selection"] is not False
            or validation["candidate"] != sealed):
        raise ValueError("Candidate seal or provenance differs")
    rows, paths, failures = {}, [], []
    for path in sorted((study / "runs").glob("*/*/*/summary.json")):
        row = read(path)
        phase, name, case = path.relative_to(study / "runs").parts[:3]
        allowed = manifest["candidates"] if phase == "development" else [BOUNDED, LEARNED, sealed["candidate"]]
        if (row["candidate"] not in allowed or key(row["candidate"]) != name
                or row["case"] not in splits[phase] or row["case"]["id"] != case
                or row["signature"] != digest(dict(manifest=manifest, case=row["case"], candidate=row["candidate"]))):
            raise ValueError("Run candidate, scenario or signature differs")
        attempt = read(path.parent / "attempt.json")
        if attempt["signature"] != row["signature"]:
            raise ValueError("Attempt signature differs")
        if phase in ("test", "stress") and attempt["started_at"] < sealed["created_at"]:
            raise ValueError("Test inspected before candidate freeze")
        if phase == "development" and attempt["started_at"] > sealed["created_at"]:
            raise ValueError("Selection data generated after freeze")
        rows.setdefault((phase, name), {})[case] = row
        if row["valid"]:
            checks = row["audit"]
            if (not all(checks[k] for k in ("full_clear", "complete", "normal_exit", "evaluator_agrees"))
                    or max(checks["max_inclusion_violation_m"], checks["max_clear_certificate_violation_m"]) >= 1e-6
                    or checks["time_error_s"] >= 1e-7):
                raise ValueError("Incorrect correctness audit accepted")
            paths.append(path)
        else:
            failures.append(dict(path=str(path.relative_to(study)), phase=phase, error=row.get("error")))
    def get(phase, candidate):
        return [rows[(phase, key(candidate))][r["id"]] for r in splits[phase]]
    summaries = {key(c): paired(get("development", c), get("development", BOUNDED), resamples=10000)
                 for c in manifest["candidates"]}
    if digest(summaries) != digest(development["summaries"]):
        raise ValueError("Selection summaries differ")
    eligible = [c for c in manifest["candidates"] if summaries[key(c)]["all_valid"]
                and summaries[key(c)]["worst_regression_pct"] <= 10.
                and all(g["regression_pct"] <= 1. for g in summaries[key(c)]["by_count"].values())]
    selected = min(eligible, key=lambda c: (summaries[key(c)]["candidate_mean"], key(c)))
    if (selected != sealed["candidate"] or selected != development["selected"]
            or [key(c) for c in eligible] != development["eligible"]):
        raise ValueError("Selection does not follow preregistered rule")
    computed = {}
    for label, control in (("against_bounded", BOUNDED), ("against_learned", LEARNED)):
        computed[label] = {phase: paired(get(phase, selected), get(phase, control), resamples=10000)
                           for phase in ("test", "stress")}
        if digest(computed[label]) != digest(validation[label]):
            raise ValueError("Confirmation summaries differ")
    checks = gates(computed["against_bounded"]["test"], manifest["protocol"])
    learned = computed["against_learned"]["test"]
    checks["beats_old_learning"] = learned["all_valid"] and learned.get("gain_ci95_pct", [0])[0] > 0
    stress = computed["against_bounded"]["stress"]
    checks["stress"] = stress["all_valid"] and stress.get("gain_pct", -1) >= 0 and stress.get("worst_regression_pct", 100) <= 10
    if checks != validation["gates"] or all(checks.values()) != validation["adopt"]:
        raise ValueError("Adoption gates differ")
    results, started = [], time.monotonic()
    with ProcessPoolExecutor(max_workers=workers, mp_context=multiprocessing.get_context("spawn")) as pool:
        for future in as_completed([pool.submit(replay, (str(study), str(p))) for p in paths]):
            results.append(future.result())
            if time.monotonic() - started > 30:
                print(canonical(dict(stage="final_audit_replay", done=len(results), total=len(paths))), flush=True)
                started = time.monotonic()
    result = dict(created_at=now(), source_hashes_verified=True, scenarios_verified=len(seen),
                  selection_and_confirmation_recomputed=True, freeze_order_verified=True,
                  valid_runs_replayed=len(results), actions_replayed=sum(r["actions"] for r in results),
                  runs_by_phase=dict(Counter(phase for phase, name in rows for _ in rows[(phase, name)])),
                  replay_failures=[r for r in results if not r["passed"]], failed_runs_retained=failures,
                  auditor_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  passed=all(r["passed"] for r in results) and not any(r["phase"] in ("test", "stress") for r in failures))
    save(study / "independent_audit.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--study", required=True)
    parser.add_argument("--workers", type=int, default=40)
    args = parser.parse_args()
    print(canonical(audit(args.study, args.workers)), flush=True)
