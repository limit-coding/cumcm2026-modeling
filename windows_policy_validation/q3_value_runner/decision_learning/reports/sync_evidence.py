"""Copy completed study evidence and verify every transferred file against its host."""
import argparse
import hashlib
import json
from pathlib import Path
import shlex
import subprocess
from datetime import datetime, timezone


def sync(host, remote, local):
    local = Path(local)
    local.mkdir(parents=True, exist_ok=True)
    program = """import hashlib,json,pathlib,sys
root=pathlib.Path(sys.argv[1])
audit=json.loads((root/'independent_audit.json').read_text())
if audit.get('passed') is not True:raise RuntimeError('Completed passing audit required')
files={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest()
       for p in sorted(root.rglob('*')) if p.is_file() and (p.name.endswith('.json') or p.name.endswith('.jsonl.gz'))}
print(json.dumps(files,sort_keys=True))
"""
    command = "python3 -c " + shlex.quote(program) + " " + shlex.quote(remote)
    expected = json.loads(subprocess.check_output(["ssh", host, command], text=True))
    print(f"Remote completed evidence: {len(expected)} files", flush=True)
    subprocess.run(["rsync", "-azc", "--include=*/", "--include=*.json", "--include=*.jsonl.gz", "--exclude=*",
                    host + ":" + remote.rstrip("/") + "/", str(local) + "/"], check=True)
    actual = {str(p.relative_to(local)): hashlib.sha256(p.read_bytes()).hexdigest()
              for p in sorted(local.rglob("*")) if p.is_file() and (p.name.endswith(".json") or p.name.endswith(".jsonl.gz"))}
    if actual != expected:
        missing = sorted(set(expected) - set(actual))
        extra = sorted(set(actual) - set(expected))
        changed = [name for name in expected.keys() & actual.keys() if expected[name] != actual[name]]
        raise RuntimeError(f"Evidence mismatch: missing={missing[:10]}, extra={extra[:10]}, changed={changed[:10]}")
    manifest = dict(verified_at=datetime.now(timezone.utc).isoformat(), host=host, remote=remote,
                    local=str(local.resolve()), passed=True, files=len(actual),
                    bytes=sum((local / name).stat().st_size for name in actual), sha256=actual)
    destination = local.parent / (local.name + "_transfer_manifest.json")
    destination.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in manifest.items() if k != "sha256"}, ensure_ascii=False), flush=True)
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="3090")
    parser.add_argument("--remote", required=True)
    parser.add_argument("--local", required=True)
    args = parser.parse_args()
    sync(args.host, args.remote, args.local)
