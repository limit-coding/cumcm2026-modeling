"""Recompute counterfactual labels/prefixes, refit models, and replay every valid run."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import gzip
import hashlib
import json
import multiprocessing
from pathlib import Path
import sys
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from adaptive_learning.common import digest, read, save, now, canonical
from adaptive_learning.make_splits import audit_splits
from adaptive_learning.statistics import paired
from decision_value.common import check_study
from decision_value.collect import choices
from decision_value.evaluate import candidate_id
from decision_learning.audit import replay


def prefix(path, until):
    requests, pending = [], None
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        for event in map(json.loads, stream):
            if event["kind"] == "request":
                pending = dict(path=event["path"], position=event["request"].get("position"), channel=event["request"].get("channel"))
            elif event["kind"] == "response":
                if event["response"]["virtual_time_s"] <= until:
                    requests.append(pending)
                else:
                    break
    return requests


def audit(study, workers=16):
    study = Path(study).resolve()
    manifest = check_study(study)
    split_check = audit_splits(study)
    dataset = read(study / "collection_dataset.json")
    if read(study / "collection.json")["failures"]:
        raise ValueError("Collection failed")
    reference_key = candidate_id(dict(mode="reference"))
    cached = {}
    def reference(case):
        if case not in cached:
            folder = study / "runs/train" / reference_key / case
            cached[case] = (folder, read(folder / "summary.json"), choices(folder / "decisions.jsonl.gz"))
        return cached[case]
    for label in dataset:
        folder = study / label["result_directory"]
        row = read(folder / "summary.json")
        base_folder, base, base_choices = reference(label["case"]["id"])
        if row["signature"] != label["result_signature"] or row["signature"] != digest(dict(manifest=manifest, case=label["case"], spec=label["spec"])):
            raise ValueError("Label result signature changed")
        if not row["valid"] or not base["valid"]:
            raise ValueError("Invalid counterfactual labelled as valid")
        if row["virtual_time_s"] - base["virtual_time_s"] != label["delta_total_s"]:
            raise ValueError("Counterfactual label differs from episode costs")
        instruction = label["spec"]["intervention"]
        source_choice = next(r for r in base_choices if r["step"] == instruction["step"])
        branch_choice = next(r for r in choices(folder / "decisions.jsonl.gz") if r["step"] == instruction["step"])
        chosen = branch_choice["candidates"][branch_choice["chosen"]]
        if source_choice["state_signature"] != instruction["state_signature"] or branch_choice["state_signature"] != instruction["state_signature"]:
            raise ValueError("Public-state mismatch")
        if chosen["features"] != label["features"] or chosen["action"] != instruction["action"]:
            raise ValueError("Label attached to a different action/features")
        if row["policy"]["value_stats"]["changes"] != 1 or row["policy"]["value_stats"]["interventions"] != 1:
            raise ValueError("Counterfactual changed more than one decision")
        if prefix(folder / "events.jsonl.gz", label["state_time_s"]) != prefix(base_folder / "events.jsonl.gz", label["state_time_s"]):
            raise ValueError("Counterfactual action prefix differs")
    from sklearn.ensemble import ExtraTreesRegressor
    from decision_value.reports.train_exact import export_model
    export_provenance = read(study / "model_export.json")
    if (export_provenance["source_sha256"] != hashlib.sha256((ROOT / export_provenance["script"]).read_bytes()).hexdigest()
            or export_provenance["collection_dataset_sha256"] != digest(dataset)):
        raise ValueError("Exact-export provenance differs")
    count = Counter(r["case"]["id"] for r in dataset)
    x = np.asarray([r["features"] for r in dataset])
    y = np.asarray([r["delta_total_s"] for r in dataset])
    weight = np.asarray([1. / r["case"]["count"] / count[r["case"]["id"]] for r in dataset])
    models = read(study / "models.json")["models"]
    for i, meta in enumerate(models):
        model = read(study / "models" / (meta["sha256"] + ".json"))
        reg = ExtraTreesRegressor(n_estimators=manifest["contract"]["trees"], max_features=.8,
                                 random_state=manifest["contract"]["tree_seed"] + i, n_jobs=1,
                                 **meta["config"]).fit(x, y, sample_weight=weight)
        actual = export_model(reg, training_digest=digest(dataset), config=meta["config"])
        if digest(model) != meta["sha256"] or digest(actual) != meta["sha256"]:
            raise ValueError("Independently refit model differs")
    tuning = read(study / "tuning.json")
    records = [r for r in read(study / "splits.json")["train"] if int(r["id"].rsplit("_", 1)[1]) in manifest["contract"]["tune_indices"]]
    if {r["case"]["id"] for r in dataset} & {r["id"] for r in records}:
        raise ValueError("Map leaked from fitting into tuning")
    for name, spec in tuning["specs"].items():
        a = [read(study / "runs/train" / name / r["id"] / "summary.json") for r in records]
        b = [read(study / "runs/train" / reference_key / r["id"] / "summary.json") for r in records]
        if digest(paired(a, b)) != digest(tuning["summaries"][name]):
            raise ValueError("Closed-loop tuning summary differs")
    paths, failures = [], []
    for path in (study / "runs").glob("*/*/*/summary.json"):
        row = read(path)
        if row["signature"] != digest(dict(manifest=manifest, case=row["case"], spec=row["spec"])):
            raise ValueError("Run signature differs")
        if row["valid"]:
            paths.append(path)
        else:
            failures.append(str(path.relative_to(study)))
    replayed = []
    with ProcessPoolExecutor(max_workers=workers, mp_context=multiprocessing.get_context("spawn")) as pool:
        for i, result in enumerate(pool.map(replay, [(str(study), str(p)) for p in paths], chunksize=8)):
            replayed.append(result)
            if (i + 1) % 400 == 0:
                print(canonical(dict(stage="value_audit_replay", completed=i + 1, total=len(paths))), flush=True)
    result = dict(created_at=now(), split_check=split_check, labels_and_prefixes_recomputed=len(dataset),
                  refit_models=len(models), tuning_maps=len(records), tuning_candidates=len(tuning["specs"]),
                  valid_runs_replayed=len(paths), actions_replayed=sum(r["actions"] for r in replayed),
                  replay_failures=[r for r in replayed if not r["passed"]], failed_runs_retained=failures,
                  auditor_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  passed=all(r["passed"] for r in replayed))
    save(study / "independent_audit.json", result)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--study", required=True)
    p.add_argument("--workers", type=int, default=16)
    args = p.parse_args()
    print(canonical(audit(args.study, args.workers)), flush=True)
