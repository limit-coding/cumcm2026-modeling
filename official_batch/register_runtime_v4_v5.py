"""Freeze the algorithm-only Git release and append its two official candidates."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from run_official_batch import save


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT)


def register(ref='origin/runtime-v4-v5', activate=False):
    commit = git('rev-parse', '--verify', ref+'^{commit}').decode().strip()
    folder = ROOT/'output/官方八策略持续测试'
    registry = ROOT/'official_batch/extra_candidates.json'
    selection = ROOT/'official_batch/active_candidates.json'
    entries = json.loads(registry.read_text(encoding='utf-8'))
    added = []
    analysis = (ROOT/'output/B题第三问/simulator/jammer_sim/analysis.py').read_bytes().replace(b'\r\n', b'\n')
    for package, mode, strategy, label in (
        ('v4', 3, 'local_50', 'v4 残差预测 / local_50'),
        ('v5', 4, 'j1_w100', 'v5 跨频道探针 / j1_w100'),
    ):
        manifest_raw = git('show', f'{commit}:{package}/MANIFEST.json')
        manifest = json.loads(manifest_raw)
        if manifest['mode'] != mode or manifest['strategy'] != strategy:
            raise RuntimeError('Unexpected upstream algorithm: '+package)
        files = {'MANIFEST.json': manifest_raw}
        for name, digest in manifest['files'].items():
            path = PurePosixPath(name)
            if path.is_absolute() or '..' in path.parts or '\\' in name:
                raise RuntimeError('Invalid package path: '+name)
            raw = git('show', f'{commit}:{package}/{name}')
            if hashlib.sha256(raw).hexdigest() != digest:
                raise RuntimeError('Upstream package hash mismatch: '+name)
            files[name] = raw
        # Public-event metrics are frozen alongside, outside the upstream manifest.
        files['_official_analysis.py'] = analysis
        hashes = {name: hashlib.sha256(raw).hexdigest() for name, raw in files.items()}
        version = hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()[:16]
        runtime = folder/'versions'/version/'source'
        for name, raw in files.items():
            dest = runtime/name
            if dest.exists() and dest.read_bytes() != raw:
                raise RuntimeError('Existing frozen file differs: '+str(dest))
            dest.parent.mkdir(parents=True, exist_ok=True)
            if not dest.exists():
                dest.write_bytes(raw)
        entry = dict(key=f'q{mode}_{package}_{strategy}_{version[:8]}', question=mode,
                     label=f'{label} [{version[:8]}]', implementation=strategy,
                     adapter='runtime_v4_v5', source_version=version,
                     runtime=runtime.relative_to(folder).as_posix(), enabled=True,
                     source_branch='runtime-v4-v5', source_release=commit, package=package)
        existing = next((e for e in entries if e['key'] == entry['key']), None)
        if existing and any(existing[k] != entry[k] for k in ('implementation', 'adapter', 'runtime', 'question')):
            raise RuntimeError('Candidate key conflicts with existing registry')
        if not existing:
            entries.append(entry)
        save(runtime.parent/'manifest.json', dict(version=version, files=hashes, candidates=[entry], source_commit=commit))
        added.append(entry)
    save(registry, entries)
    if activate:
        keys = json.loads(selection.read_text(encoding='utf-8')) if selection.exists() else [e['key'] for e in entries if e.get('enabled', True)]
        save(selection, list(dict.fromkeys(keys+[e['key'] for e in added])))
    print(json.dumps(dict(source_commit=commit, activated=activate, candidates=added), ensure_ascii=False, indent=2))
    return added


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ref', default='origin/runtime-v4-v5')
    parser.add_argument('--activate', action='store_true', help='Append both candidates, preserving the current selection')
    args = parser.parse_args()
    register(args.ref, args.activate)
