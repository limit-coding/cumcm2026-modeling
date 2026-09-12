"""Export only explicitly manifested source/config files for a fresh server job."""
import argparse
import hashlib
from pathlib import Path
import tarfile

from .common import PACKAGE, ROOT, source_manifest
from .policy_factory import check_baseline


def export(path):
    check_baseline()
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise FileExistsError(path)
    names = set(source_manifest())
    for name in ("README.md", "requirements.txt"):
        if (PACKAGE / name).exists():
            names.add(str((PACKAGE / name).relative_to(ROOT)))
    with tarfile.open(path, "w:gz") as archive:
        for name in sorted(names):
            archive.add(ROOT / name, arcname=name, recursive=False)
    return {"path": str(path.resolve()), "files": len(names),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path")
    print(export(parser.parse_args().path))
