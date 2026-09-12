"""Fit counterfactual cost regressors; select using complete held-out training maps."""
import argparse
from collections import Counter
from pathlib import Path
import numpy as np
from adaptive_learning.common import read, save, digest, now, canonical, writer_lock
from adaptive_learning.statistics import paired
from .common import check_study
from .collect import evaluate
from .evaluate import candidate_id
from .policy import FEATURES, predict


def export_model(regressor, *, training_digest, config):
    trees = []
    for estimator in regressor.estimators_:
        tree = estimator.tree_
        trees.append(dict(left=tree.children_left.tolist(), right=tree.children_right.tolist(),
                          feature=tree.feature.tolist(), threshold=tree.threshold.tolist(),
                          value=tree.value[:, 0, 0].tolist(), samples=tree.n_node_samples.tolist()))
    return dict(schema_version=1, feature_names=list(FEATURES), trees=trees, config=config,
                label="counterfactual total seconds minus fixed continuation total seconds",
                training_dataset_sha256=training_digest,
                feature_importance=regressor.feature_importances_.tolist())


def fit(study, workers=16):
    from sklearn.ensemble import ExtraTreesRegressor
    study = Path(study).resolve()
    with writer_lock(study):
        manifest = check_study(study)
        contract = manifest["contract"]
        dataset = read(study / "collection_dataset.json")
        if read(study / "collection.json")["failures"]:
            raise ValueError("Incomplete counterfactual labels")
        expected = {r["id"] for r in read(study / "splits.json")["train"] if int(r["id"].rsplit("_", 1)[1]) in contract["fit_indices"]}
        if {r["case"]["id"] for r in dataset} != expected:
            raise ValueError("Missing fitting maps")
        counts = Counter(r["case"]["id"] for r in dataset)
        x = np.array([r["features"] for r in dataset])
        y = np.array([r["delta_total_s"] for r in dataset])
        weight = np.array([1. / r["case"]["count"] / counts[r["case"]["id"]] for r in dataset])
        models = []
        for i, config in enumerate(contract["tree_configs"]):
            reg = ExtraTreesRegressor(n_estimators=contract["trees"], max_features=.8, random_state=contract["tree_seed"] + i,
                                     n_jobs=1, **config).fit(x, y, sample_weight=weight)
            model = export_model(reg, training_digest=digest(dataset), config=config)
            expected_prediction = reg.predict(x)
            exported = np.array([predict(model, row) for row in x])
            if np.max(np.abs(exported - expected_prediction)) > 1e-8:
                raise ValueError("Tree export prediction mismatch")
            name = digest(model)
            save(study / "models" / (name + ".json"), model)
            models.append(dict(sha256=name, config=config, train_rmse=float(np.sqrt(np.mean((exported - y)**2))),
                               export_error=float(np.max(np.abs(exported - expected_prediction)))))
        save(study / "models.json", dict(created_at=now(), dataset_sha256=digest(dataset), models=models))
        records = [r for r in read(study / "splits.json")["train"] if int(r["id"].rsplit("_", 1)[1]) in contract["tune_indices"]]
        specs = [dict(mode="value", model_sha256=m["sha256"], margin_s=margin) for m in models for margin in contract["margins_s"]]
        reference = dict(mode="reference")
        rows = evaluate(study, "train", [(r, spec) for spec in [reference] + specs for r in records], workers)
        summaries = {}
        for spec in specs:
            name = candidate_id(spec)
            summaries[name] = paired([rows[(r["id"], name)] for r in records],
                                     [rows[(r["id"], candidate_id(reference))] for r in records])
        ranked = sorted((s for s in specs if summaries[candidate_id(s)]["all_valid"]),
                        key=lambda s: (summaries[candidate_id(s)]["candidate_mean"], -s["margin_s"]))
        chosen = ranked[:contract["development_finalists"]]
        result = dict(completed_at=now(), specs={candidate_id(s): s for s in specs}, summaries=summaries, selected=chosen)
        save(study / "tuning.json", result)
        print(canonical(dict(stage="value_tuning_complete", selected=chosen,
                             best=summaries[candidate_id(chosen[0])] if chosen else None)), flush=True)
        return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--study", required=True)
    p.add_argument("--workers", type=int, default=16)
    args = p.parse_args()
    fit(args.study, args.workers)
