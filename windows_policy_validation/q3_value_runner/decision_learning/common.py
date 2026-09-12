"""Study contracts and immutable policy/scenario identities."""
import hashlib
from pathlib import Path
from adaptive_learning.common import ROOT, canonical, digest, read, save, now, environment
from adaptive_learning.common import source_manifest as baseline_manifest
from .policy import parameters, MODES

PACKAGE = Path(__file__).resolve().parent


def normalize_spec(spec):
    if set(spec) - {"mode", "weights"}:
        raise ValueError("Unknown policy spec field")
    mode = spec["mode"]
    if mode == "bounded":
        if spec.get("weights"):
            raise ValueError("Bounded baseline cannot be changed")
        return {"mode": mode, "weights": {}}
    if mode not in MODES:
        raise ValueError(mode)
    return {"mode": mode, "weights": parameters(spec.get("weights"))}


def source_manifest():
    files = baseline_manifest()
    for path in PACKAGE.glob("*.py"):
        files[str(path.relative_to(ROOT))] = hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    return dict(sorted(files.items()))


def check_study(study):
    study = Path(study)
    manifest = read(study / "manifest.json")
    if manifest["source_hashes"] != source_manifest():
        raise RuntimeError("Source differs from study; use a fresh study/version")
    if manifest["environment"] != environment():
        raise RuntimeError("Study numerical environment changed")
    if manifest["splits_sha256"] != digest(read(study / "splits.json")):
        raise RuntimeError("Split manifest changed")
    return manifest
