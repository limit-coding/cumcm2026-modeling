"""Exact float32-grid tree export, with the original fitted models and budgets.

NumPy weak scalar promotion can round a Python double threshold to float32.
For float32 inputs, comparison with a double threshold is exactly comparison
with the greatest float32 value no larger than that threshold. Serialize that
grid boundary so the frozen policy evaluator agrees with scikit-learn for all
finite float32 inputs, including values adjacent to a split threshold.
"""
import argparse
import hashlib
from pathlib import Path
import sys
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from adaptive_learning.common import digest, read, save, now, canonical
from decision_value.train import export_model as original_export


def floor_float32(value):
    rounded = np.float32(value)
    if float(rounded) > value:
        rounded = np.nextafter(rounded, np.float32(-np.inf))
    return float(rounded)


def export_model(regressor, *, training_digest, config):
    model = original_export(regressor, training_digest=training_digest, config=config)
    for tree in model["trees"]:
        for node, threshold in enumerate(tree["threshold"]):
            boundary = floor_float32(threshold)
            # Check the representable grid points immediately around every split.
            grid = np.float32(boundary)
            for x in (grid, np.nextafter(grid, np.float32(-np.inf)), np.nextafter(grid, np.float32(np.inf))):
                if bool(float(x) <= threshold) != bool(x <= boundary):
                    raise ValueError("Float32-grid export changes a tree split")
            tree["threshold"][node] = boundary
    model["threshold_encoding"] = "greatest_float32_not_greater_than_original_double"
    return model


def fit(study, workers=16):
    from decision_value import train
    study = Path(study).resolve()
    provenance = dict(created_at=now(), source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                      script="decision_value/reports/train_exact.py", schema_version=1,
                      collection_dataset_sha256=digest(read(study / "collection_dataset.json")),
                      change="Lossless split-threshold serialization on float32 input grid; fitted trees, labels, seeds and budgets unchanged",
                      reason="Original export parity check rejected a threshold rounding mismatch before closed-loop tuning")
    save(study / "model_export.json", provenance)
    # Only the serialization hook changes. The original fit/tune implementation,
    # study manifest and all collection-policy sources stay byte-for-byte intact.
    train.export_model = export_model
    return train.fit(study, workers)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--study", required=True)
    p.add_argument("--workers", type=int, default=16)
    args = p.parse_args()
    fit(args.study, args.workers)
