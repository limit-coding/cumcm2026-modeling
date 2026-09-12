"""Frozen common-map selection and one-candidate confirmation across both learners."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import hashlib
import multiprocessing
from pathlib import Path
import shutil
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from adaptive_learning.common import canonical, digest, read, save, now, environment, writer_lock
from adaptive_learning.statistics import paired, gates
from decision_value.common import source_manifest
from decision_learning.common import normalize_spec


BOUNDED = dict(family="cem", spec=normalize_spec(dict(mode="bounded")))
LEARNED = dict(family="cem", spec=normalize_spec(dict(mode="identity")))


def key(candidate):
    return "c_" + digest(candidate)[:20]


def sources():
    files = source_manifest()
    for name in ("decision_learning/reports/final_comparison.py", "decision_learning/reports/FINAL_PROTOCOL.md",
                 "decision_value/reports/train_exact.py"):
        files[name] = hashlib.sha256((ROOT / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    return files


def check(study):
    manifest = read(Path(study) / "manifest.json")
    if manifest["source_hashes"] != sources() or manifest["environment"] != environment():
        raise ValueError("Final comparison source/environment changed")
    if digest(read(Path(study) / "splits.json")) != manifest["splits_sha256"]:
        raise ValueError("Final comparison scenarios changed")
    return manifest


def create(study, cem_study, value_study):
    study, cem_study, value_study = map(lambda p: Path(p).resolve(), (study, cem_study, value_study))
    if study.exists():
        raise FileExistsError(study)
    cem_manifest = read(cem_study / "manifest.json")
    value_manifest = read(value_study / "manifest.json")
    for upstream in (cem_manifest, value_manifest):
        for name, expected in upstream["source_hashes"].items():
            actual = hashlib.sha256((ROOT / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
            if actual != expected:
                raise ValueError("Upstream policy source differs: " + name)
        for package in ("numpy", "scipy", "shapely"):
            if upstream["environment"]["packages"][package] != environment()["packages"][package]:
                raise ValueError("Changed numerical dependency: " + package)
    for generation in range(cem_manifest["contract"]["generations"]):
        if not (cem_study / f"generation_{generation:02d}.json").exists():
            raise ValueError("Incomplete CEM budget")
    if not (cem_study / "random_control.json").exists() or not (cem_study / "full_training.json").exists():
        raise ValueError("Missing CEM controls/final training")
    collection = read(value_study / "collection.json")
    dataset = read(value_study / "collection_dataset.json")
    export_provenance = read(value_study / "model_export.json")
    if (export_provenance["source_sha256"] != hashlib.sha256((ROOT / export_provenance["script"]).read_bytes()).hexdigest()
            or export_provenance["collection_dataset_sha256"] != digest(dataset)):
        raise ValueError("Value model exporter provenance differs")
    if collection["failures"] or collection["valid_labels"] != len(dataset):
        raise ValueError("Unresolved counterfactual collection")
    cem_development = read(cem_study / "development.json")
    cem_training = read(cem_study / "full_training.json")
    value_tuning = read(value_study / "tuning.json")
    candidates = [BOUNDED, LEARNED, dict(family="cem", spec=cem_development["selected_spec"])]
    # Preserve one already-trained conservative alternative. An architecture's
    # fastest mean can fail a tail constraint while a nearby policy remains useful.
    risk_candidates = []
    for trial in cem_training["trials"]:
        summary = cem_training["summaries"][trial["candidate_id"]]
        previous = cem_development["summaries"].get(trial["candidate_id"])
        def feasible(s):
            return (s["all_valid"] and s["worst_regression_pct"] <= 10.
                    and all(g["regression_pct"] <= 1. for g in s["by_count"].values()))
        if feasible(summary) and (previous is None or feasible(previous)):
            risk_candidates.append(trial)
    if risk_candidates:
        extra = min(risk_candidates, key=lambda t: (cem_training["summaries"][t["candidate_id"]]["candidate_mean"], t["candidate_id"]))
        candidates.append(dict(family="cem", spec=extra["spec"]))
    candidates += [dict(family="value", spec=spec) for spec in value_tuning["selected"]]
    candidates = list({key(c): c for c in candidates}.values())
    value_splits = read(value_study / "splits.json")
    splits = {phase: value_splits[phase] for phase in ("development", "test", "stress")}
    training_hashes = {r["scenario_sha256"] for r in value_splits["train"]}
    training_hashes.update(r["scenario_sha256"] for rs in read(cem_study / "splits.json").values() for r in rs)
    seen = set()
    for records in splits.values():
        for record in records:
            if record["scenario_sha256"] in training_hashes or record["scenario_sha256"] in seen:
                raise ValueError("Final map overlap")
            seen.add(record["scenario_sha256"])
            data = read(value_study / record["path"])
            if digest(data) != record["scenario_sha256"]:
                raise ValueError("Borrowed held-out map changed")
            save(study / record["path"], data, exclusive=True)
    for candidate in candidates:
        if candidate["family"] == "value":
            name = candidate["spec"]["model_sha256"]
            model = read(value_study / "models" / (name + ".json"))
            if digest(model) != name:
                raise ValueError("Training model changed")
            if model["training_dataset_sha256"] != digest(dataset):
                raise ValueError("Model belongs to different labels")
            save(study / "models" / (name + ".json"), model)
    save(study / "splits.json", splits, exclusive=True)
    for name, data in (("cem_development", cem_development), ("cem_full_training", cem_training), ("value_tuning", value_tuning)):
        save(study / "selection_inputs" / (name + ".json"), data, exclusive=True)
    save(study / "manifest.json", dict(created_at=now(), candidates=candidates, source="synthetic_not_official",
         source_hashes=sources(), environment=environment(), splits_sha256=digest(splits),
         upstream=dict(cem_manifest_sha256=digest(cem_manifest),
                       cem_development_sha256=digest(cem_development), cem_full_training_sha256=digest(cem_training),
                       value_manifest_sha256=digest(value_manifest),
                       value_tuning_sha256=digest(value_tuning), value_dataset_sha256=digest(dataset),
                       value_export_sha256=digest(export_provenance)),
         protocol=dict(minimum_gain_pct=.5, max_count_regression_pct=1., max_case_regression_pct=10., p95_may_increase=False)), exclusive=True)


def worker(task):
    study, phase, record, candidate, signature = task
    study = Path(study)
    folder = study / "runs" / phase / key(candidate) / record["id"]
    folder.mkdir(parents=True, exist_ok=True)
    if (folder / "attempt.json").exists():
        raise RuntimeError("Interrupted final attempt requires explicit archival before retry")
    save(folder / "attempt.json", dict(started_at=now(), signature=signature, candidate=candidate, case=record))
    try:
        if digest(read(study / record["path"])) != record["scenario_sha256"]:
            raise ValueError("Map changed")
        if candidate["family"] == "cem":
            from decision_learning.evaluate import run_case
            result = run_case(study / record["path"], candidate["spec"], log_directory=folder)
        else:
            from decision_value.evaluate import run_case
            model = read(study / "models" / (candidate["spec"]["model_sha256"] + ".json"))
            if digest(model) != candidate["spec"]["model_sha256"]:
                raise ValueError("Model changed")
            result = run_case(study / record["path"], candidate["spec"], model=model, log_directory=folder)
    except Exception as exc:
        result = dict(valid=False, error=dict(type=type(exc).__name__, message=str(exc), traceback=traceback.format_exc()), seconds_per_target=None)
    result.update(signature=signature, case=record, candidate=candidate, candidate_key=key(candidate), directory=str(folder.relative_to(study)))
    save(folder / "summary.json", result)
    return result


def evaluate(study, phase, candidates, workers):
    study = Path(study).resolve()
    manifest = check(study)
    records = read(study / "splits.json")[phase]
    candidates = list({key(c): c for c in candidates}.values())
    tasks, rows = [], {key(c): {} for c in candidates}
    for candidate in candidates:
        for record in records:
            signature = digest(dict(manifest=manifest, case=record, candidate=candidate))
            path = study / "runs" / phase / key(candidate) / record["id"] / "summary.json"
            if path.exists():
                row = read(path)
                if row["signature"] != signature:
                    raise ValueError("Cached final result changed")
                rows[key(candidate)][record["id"]] = row
            else:
                tasks.append((str(study), phase, record, candidate, signature))
    last, done = time.monotonic(), 0
    if tasks:
        with ProcessPoolExecutor(max_workers=workers, mp_context=multiprocessing.get_context("spawn")) as pool:
            for future in as_completed([pool.submit(worker, task) for task in tasks]):
                row = future.result()
                rows[row["candidate_key"]][row["case"]["id"]] = row
                done += 1
                if time.monotonic() - last > 30:
                    print(canonical(dict(stage=phase, done=done, new_runs=len(tasks), time=now())), flush=True)
                    last = time.monotonic()
    return {name: [rr[r["id"]] for r in records] for name, rr in rows.items()}


def run(study, workers=40, stop_after="test"):
    study = Path(study).resolve()
    with writer_lock(study):
        manifest = check(study)
        if not (study / "candidate.json").exists():
            if not (study / "development.json").exists():
                rows = evaluate(study, "development", manifest["candidates"], workers)
                if not all(r["valid"] for r in rows[key(BOUNDED)]):
                    raise ValueError("Final development baseline failed")
                summaries = {name: paired(group, rows[key(BOUNDED)], resamples=10000) for name, group in rows.items()}
                eligible = [c for c in manifest["candidates"] if summaries[key(c)]["all_valid"]
                            and summaries[key(c)]["worst_regression_pct"] <= 10.
                            and all(g["regression_pct"] <= 1. for g in summaries[key(c)]["by_count"].values())]
                winner = min(eligible, key=lambda c: (summaries[key(c)]["candidate_mean"], key(c)))
                save(study / "development.json", dict(completed_at=now(), summaries=summaries, selected=winner, eligible=[key(c) for c in eligible]))
            development = read(study / "development.json")
            print(canonical(dict(stage="final_development_complete", selected=development["selected"])), flush=True)
            if stop_after == "development":
                return
            candidate = dict(created_at=now(), candidate=development["selected"], manifest_sha256=digest(manifest),
                             development_sha256=digest(development), test_used_for_selection=False)
            save(study / "candidate.json", candidate, exclusive=True)
            save(study / "candidate_seal.json", dict(sha256=digest(candidate)), exclusive=True)
        sealed = read(study / "candidate.json")
        if digest(sealed) != read(study / "candidate_seal.json")["sha256"] or sealed["manifest_sha256"] != digest(manifest) or sealed["development_sha256"] != digest(read(study / "development.json")):
            raise ValueError("Final freeze changed")
        candidate = sealed["candidate"]
        results, controls = {}, {}
        for phase in ("test", "stress"):
            rows = evaluate(study, phase, [BOUNDED, LEARNED, candidate], workers)
            results[phase] = paired(rows[key(candidate)], rows[key(BOUNDED)], resamples=10000)
            controls[phase] = paired(rows[key(candidate)], rows[key(LEARNED)], resamples=10000)
        checks = gates(results["test"], manifest["protocol"])
        checks["beats_old_learning"] = controls["test"]["all_valid"] and controls["test"].get("gain_ci95_pct", [0])[0] > 0
        stress = results["stress"]
        checks["stress"] = stress["all_valid"] and stress.get("gain_pct", -1) >= 0 and stress.get("worst_regression_pct", 100) <= 10
        result = dict(completed_at=now(), candidate=sealed, against_bounded=results, against_learned=controls,
                      gates=checks, adopt=all(checks.values()))
        save(study / "validation.json", result)
        print(canonical(dict(stage="final_confirmation_complete", **result)), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--study", required=True)
    p.add_argument("--cem-study")
    p.add_argument("--value-study")
    p.add_argument("--create", action="store_true")
    p.add_argument("--workers", type=int, default=40)
    p.add_argument("--stop-after", choices=("development", "test"), default="test")
    args = p.parse_args()
    if args.create:
        if not args.cem_study or not args.value_study:
            p.error("--create requires both upstream studies")
        create(args.study, args.cem_study, args.value_study)
    run(args.study, args.workers, args.stop_after)
