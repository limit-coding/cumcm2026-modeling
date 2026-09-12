"""Collect matched-prefix counterfactual macro-action outcomes."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import gzip
import json
import multiprocessing
from pathlib import Path
import shutil
import time
import traceback
import uuid
import numpy as np
from adaptive_learning.common import digest, read, save, now, environment, writer_lock, canonical
from adaptive_learning.policy_factory import check_baseline
from adaptive_learning.make_splits import audit_splits
from .common import source_manifest, check_study, normalize_spec
from .evaluate import run_case, candidate_id
from .policy import FEATURES


def create(study, seed=2026091220):
    check_baseline()
    from jammer_sim.scenario import generate
    study = Path(study)
    if study.exists():
        raise FileExistsError(study)
    splits = {}
    for phase_index, (phase, size) in enumerate((("train", 20), ("development", 20), ("test", 100), ("stress", 20))):
        rows = []
        for count in range(10, 17):
            for index in range(size):
                case_seed = seed * 1000000 + phase_index * 100000 + (count - 10) * 10000 + index
                layout = ("uniform", "boundary", "clustered", "minimum_radius")[(index + count - 10) % 4]
                error = ("zero", "constant_positive", "constant_negative", "hashed", "smooth")[(index // 4 + count - 10) % 5]
                kwargs = {}
                if phase == "stress":
                    error = "smooth" if index % 2 == 0 else "hashed"
                    kwargs = dict(error_per_channel=True, error_scale_m=(25., 800.)[(index // 2) % 2])
                scene = generate(seed=case_seed, count=count, layout=layout, error_model=error, **kwargs).to_dict()
                case_id = f"{phase}_n{count}_{index:05d}"
                relative = f"scenarios/{case_id}.json"
                save(study / relative, scene, exclusive=True)
                rows.append(dict(id=case_id, path=relative, seed=case_seed, count=count, layout=layout,
                                 error=error, scenario_sha256=digest(scene)))
        splits[phase] = rows
    save(study / "splits.json", splits, exclusive=True)
    contract = dict(steps=[0, 3, 7, 12, 20, 28], max_alternatives=3, fit_indices=list(range(16)),
                    tune_indices=list(range(16, 20)), diagnostic_indices=[0, 1],
                    tree_configs=[dict(max_depth=6, min_samples_leaf=8), dict(max_depth=6, min_samples_leaf=16),
                                  dict(max_depth=10, min_samples_leaf=8)],
                    trees=64, tree_seed=912201, margins_s=[0., 5., 15., 30.], development_finalists=3,
                    objective="paired undiscounted total virtual seconds / N; public-state features only",
                    continuation="frozen learned version, future_weight=0.5")
    save(study / "manifest.json", dict(created_at=now(), source="synthetic_not_official", mode=3,
         split_seed=seed, splits_sha256=digest(splits), contract=contract,
         source_hashes=source_manifest(), environment=environment(), feature_names=list(FEATURES)), exclusive=True)
    return audit_splits(study)


def _worker(task):
    study, phase, record, spec, signature = task
    study = Path(study)
    folder = study / "runs" / phase / candidate_id(spec) / record["id"]
    folder.mkdir(parents=True, exist_ok=True)
    if (folder / "attempt.json").exists():
        archive = folder / "interrupted" / uuid.uuid4().hex
        archive.mkdir(parents=True)
        for name in ("attempt.json", "events.jsonl.gz", "decisions.jsonl.gz"):
            if (folder / name).exists():
                shutil.move(str(folder / name), str(archive / name))
    save(folder / "attempt.json", dict(started_at=now(), signature=signature, spec=spec, case=record))
    try:
        if digest(read(study / record["path"])) != record["scenario_sha256"]:
            raise ValueError("Scene hash mismatch")
        model = None
        if spec["mode"] == "value":
            model = read(study / "models" / (spec["model_sha256"] + ".json"))
            if digest(model) != spec["model_sha256"]:
                raise ValueError("Model hash mismatch")
        result = run_case(study / record["path"], spec, model=model, log_directory=folder)
    except Exception as exc:
        result = dict(valid=False, status="technical_error", spec=spec, error=dict(type=type(exc).__name__,
                      message=str(exc), traceback=traceback.format_exc()), seconds_per_target=None)
    result.update(case=record, signature=signature, directory=str(folder.relative_to(study)))
    save(folder / "summary.json", result)
    return result


def evaluate(study, phase, jobs, workers):
    study = Path(study).resolve()
    manifest = check_study(study)
    tasks, results = {}, {}
    for record, spec in jobs:
        spec = normalize_spec(spec)
        key = (record["id"], candidate_id(spec))
        signature = digest(dict(manifest=manifest, case=record, spec=spec))
        path = study / "runs" / phase / key[1] / key[0] / "summary.json"
        if path.exists():
            result = read(path)
            if result["signature"] != signature:
                raise ValueError("Cached rollout signature mismatch")
            results[key] = result
        else:
            tasks[key] = (str(study), phase, record, spec, signature)
    done, last = 0, time.monotonic()
    if tasks:
        with ProcessPoolExecutor(max_workers=workers, mp_context=multiprocessing.get_context("spawn")) as pool:
            futures = [pool.submit(_worker, task) for task in tasks.values()]
            for future in as_completed(futures):
                result = future.result()
                results[(result["case"]["id"], candidate_id(result["spec"]))] = result
                done += 1
                if time.monotonic() - last > 30:
                    print(canonical(dict(stage=phase, done=done, new_runs=len(tasks), time=now())), flush=True)
                    last = time.monotonic()
    return results


def choices(path):
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        return [row for row in map(json.loads, stream) if row.get("event") == "rollout_choice"]


def collect(study, workers=16, diagnostic=False):
    study = Path(study).resolve()
    with writer_lock(study):
        manifest = check_study(study)
        contract = manifest["contract"]
        indices = contract["diagnostic_indices"] if diagnostic else contract["fit_indices"]
        records = [r for r in read(study / "splits.json")["train"] if int(r["id"].rsplit("_", 1)[1]) in indices]
        reference = dict(mode="reference")
        baseline = evaluate(study, "train", [(r, reference) for r in records], workers)
        if any(not r["valid"] for r in baseline.values()):
            raise RuntimeError("Rollout reference failed")
        jobs, labels = [], []
        for record in records:
            base = baseline[(record["id"], candidate_id(reference))]
            for row in choices(study / base["directory"] / "decisions.jsonl.gz"):
                if row["step"] not in contract["steps"] or len(row["candidates"]) < 2:
                    continue
                alternatives = [c for c in row["candidates"] if not c["baseline"]]
                alternatives.sort(key=lambda c: (c["features"][0] + .25 * c["features"][1], c["action"]))
                chosen = [alternatives[0]]
                opposite = next((c for c in alternatives if c["features"][3] != c["features"][4]), None)
                if opposite is not None and opposite not in chosen:
                    chosen.append(opposite)
                for c in alternatives:
                    if len(chosen) >= contract["max_alternatives"]:
                        break
                    if c not in chosen:
                        chosen.append(c)
                for c in chosen:
                    spec = dict(mode="intervention", intervention=dict(step=row["step"], action=c["action"], state_signature=row["state_signature"]))
                    jobs.append((record, spec))
                    labels.append(dict(case=record, spec=spec, features=c["features"], state_time_s=row["virtual_time_s"],
                                       baseline_total_s=base["virtual_time_s"]))
        prefix = "diagnostic" if diagnostic else "collection"
        save(study / (prefix + "_pending.json"), dict(created_at=now(), jobs=labels))
        results = evaluate(study, "train", jobs, workers)
        failures, dataset = [], []
        for item in labels:
            result = results[(item["case"]["id"], candidate_id(item["spec"]))]
            if not result["valid"]:
                failures.append(dict(case=item["case"], spec=item["spec"], reason=result.get("policy", {}).get("stop_reason"), error=result.get("error")))
                continue
            dataset.append({**item, "delta_total_s": result["virtual_time_s"] - item["baseline_total_s"],
                            "result_directory": result["directory"], "result_signature": result["signature"]})
        by_map = {}
        for item in dataset:
            by_map.setdefault(item["case"]["id"], []).append(item["delta_total_s"] / item["case"]["count"])
        diagnostic_result = dict(completed_at=now(), maps=len(records), interventions=len(labels),
                                 valid_labels=len(dataset), failures=failures,
                                 better_branches=sum(r["delta_total_s"] < -1e-8 for r in dataset),
                                 hindsight_best_single_intervention_delta_s_per_target=float(np.mean([min(0., min(v)) for v in by_map.values()])),
                                 note="Hindsight training diagnostic over sampled alternatives, NOT a deployable policy score")
        save(study / (prefix + ".json"), diagnostic_result)
        save(study / (prefix + "_dataset.json"), dataset)
        print(canonical(diagnostic_result), flush=True)
        if failures:
            raise RuntimeError("Failed counterfactuals retained; investigate before fitting")
        return diagnostic_result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--study", required=True)
    p.add_argument("--workers", type=int, default=16)
    p.add_argument("--create", action="store_true")
    p.add_argument("--diagnostic", action="store_true")
    args = p.parse_args()
    if args.create:
        print(create(args.study), flush=True)
    collect(args.study, args.workers, args.diagnostic)
