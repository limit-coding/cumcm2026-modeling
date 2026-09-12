"""Freeze the published Windows kit and select only its four new candidates."""
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import run_official_batch as batch


def register():
    kit = ROOT / 'windows_policy_validation'
    folder = ROOT / 'output/官方八策略持续测试'
    manifest = json.loads((kit/'MANIFEST.json').read_text(encoding='utf-8'))
    hashes = manifest['files']
    version = hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()[:16]
    runtime = folder/'versions'/version/'source'
    for name, digest in hashes.items():
        raw = (kit/name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            raw = raw.replace(b'\r\n', b'\n')
        if hashlib.sha256(raw).hexdigest() != digest:
            raise RuntimeError('Published kit hash mismatch: '+name)
        dest = runtime/name
        if dest.exists() and dest.read_bytes() != raw:
            raise RuntimeError('Frozen source changed: '+name)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(raw)
    registry = ROOT/'official_batch/extra_candidates.json'
    entries = json.loads(registry.read_text(encoding='utf-8')) if registry.exists() else []
    added = []
    for question, policy, label in [(3, 'learned', '固定参数学习版'), (3, 'value', '价值树'),
                                     (4, 'rl4', '局部 RL'), (4, 'rl6', '扩展 RL')]:
        entry = dict(key=f'q{question}_{policy}_{version[:8]}', question=question,
                     label=f'{label} / {policy} [{version[:8]}]', implementation=policy,
                     adapter='windows_validation', source_version=version,
                     runtime=runtime.relative_to(folder).as_posix(), enabled=True,
                     source_kit='windows_policy_validation', source_release='85c2c31d')
        if not any(c['key'] == entry['key'] for c in entries):
            entries.append(entry)
        added.append(entry)
    batch.save(runtime.parent/'manifest.json', dict(version=version, files=hashes, candidates=added))
    batch.save(registry, entries)
    batch.save(ROOT/'official_batch/active_candidates.json', [c['key'] for c in added])
    print(json.dumps(dict(version=version, active=[c['key'] for c in added], files=len(hashes)), ensure_ascii=False))


if __name__ == '__main__':
    register()
