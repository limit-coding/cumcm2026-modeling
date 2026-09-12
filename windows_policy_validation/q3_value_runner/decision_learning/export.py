"""Explicit source-only export; never include credentials or unrelated work."""
import argparse
import hashlib
from pathlib import Path
import tarfile
from adaptive_learning.common import ROOT
from .common import source_manifest


def export(path):
    path = Path(path)
    if path.exists():
        raise FileExistsError(path)
    names = set(source_manifest())
    names.update({"decision_learning/PLAN.md", "decision_learning/README.md"})
    with tarfile.open(path, "w:gz") as archive:
        for name in sorted(names):
            archive.add(ROOT / name, arcname=name, recursive=False)
    return dict(path=str(path.resolve()), files=len(names), sha256=hashlib.sha256(path.read_bytes()).hexdigest())


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("path")
    print(export(p.parse_args().path))
