"""Contracts for rollout counterfactuals and model artifacts."""
import hashlib
from pathlib import Path
from adaptive_learning.common import ROOT, digest, read, save, now, canonical, environment
from decision_learning.common import source_manifest as decision_manifest

PACKAGE = Path(__file__).resolve().parent


def normalize_spec(spec):
    if spec["mode"] == "bounded":
        if set(spec) != {"mode"}:
            raise ValueError("Frozen bounded has no options")
    elif spec["mode"] == "reference":
        if set(spec) != {"mode"}:
            raise ValueError("Reference has no options")
    elif spec["mode"] == "intervention":
        if set(spec) != {"mode", "intervention"} or set(spec["intervention"]) != {"step", "action", "state_signature"}:
            raise ValueError("Invalid intervention")
    elif spec["mode"] == "value":
        if set(spec) != {"mode", "model_sha256", "margin_s"} or not 0 <= spec["margin_s"] <= 100:
            raise ValueError("Invalid model policy")
    else:
        raise ValueError("Unknown value policy")
    return spec


def source_manifest():
    files = decision_manifest()
    for path in PACKAGE.glob("*.py"):
        files[str(path.relative_to(ROOT))] = hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    return dict(sorted(files.items()))


def check_study(study):
    manifest = read(Path(study) / "manifest.json")
    if manifest["source_hashes"] != source_manifest() or manifest["environment"] != environment():
        raise ValueError("Value study code/environment changed")
    if manifest["splits_sha256"] != digest(read(Path(study) / "splits.json")):
        raise ValueError("Value study split changed")
    return manifest
