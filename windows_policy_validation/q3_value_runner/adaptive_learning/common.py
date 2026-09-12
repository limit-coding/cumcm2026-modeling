"""Portable artifacts, integrity checks and exclusive study writers."""
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = Path(__file__).resolve().parent


def now():
    return datetime.now(timezone.utc).isoformat()


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def save(path, value, *, exclusive=False):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    content = json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    if exclusive:
        with path.open("x", encoding="utf-8") as stream:
            stream.write(content)
        return
    fd, temp = tempfile.mkstemp(prefix=path.name + ".", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


@contextmanager
def writer_lock(directory):
    """OS lock releases on crashes; lock file itself may safely remain."""
    import fcntl
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / ".writer.lock").open("a+") as stream:
        try:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise RuntimeError("Another process is writing this study") from exc
        try:
            yield
        finally:
            fcntl.flock(stream, fcntl.LOCK_UN)


def source_manifest():
    """Capture both the audited baseline dependency closure and this implementation."""
    decision = ROOT / "output/01_41机制迁移实验/results/decision.json"
    files = set(read(decision)["hashes"])
    files.update({"released_transfer_model.py", str(decision.relative_to(ROOT)),
                  "output/01_41机制迁移实验/canonical_source_hashes.json"})
    files.update(str(p.relative_to(ROOT)) for p in PACKAGE.glob("*.py"))
    files.add(str((PACKAGE / "search_space.json").relative_to(ROOT)))
    return {name: hashlib.sha256((ROOT / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
            for name in sorted(files)}


def environment():
    versions = {}
    for name in ("numpy", "scipy", "shapely", "scikit-learn"):
        try:
            versions[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            versions[name] = None
    return {"python": platform.python_version(), "platform": platform.platform(), "packages": versions}


def revision():
    result = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True)
    return result.stdout.strip() if result.returncode == 0 else "exported-source"


def check_study(study, *, require_environment=True):
    study = Path(study)
    manifest = read(study / "manifest.json")
    if manifest["source_hashes"] != source_manifest():
        raise RuntimeError("Study source changed; create a new study instead of mixing versions")
    if require_environment and manifest["environment"] != environment():
        raise RuntimeError("Study environment changed; use a separate study for another environment")
    split_manifest = read(study / "splits.json")
    if digest(split_manifest) != manifest["splits_sha256"]:
        raise RuntimeError("Split manifest changed")
    return manifest
