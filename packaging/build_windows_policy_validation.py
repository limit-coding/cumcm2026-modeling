"""Build the independent six-policy Windows validation ZIP from explicit roots."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / 'windows_policy_validation'
EXCLUDED = {'.venv', 'runs', 'manual_runs', '__pycache__', '.git'}
ALLOWED = {'.py', '.json', '.md', '.png', '.cmd', '.command', '.txt'}


def payload():
    for path in sorted(PACKAGE.rglob('*')):
        rel = path.relative_to(PACKAGE)
        if not path.is_file() or set(rel.parts) & EXCLUDED or rel.as_posix() == 'MANIFEST.json':
            continue
        if path.suffix not in ALLOWED and path.name not in {'.gitignore', '.gitattributes'}:
            continue
        yield rel.as_posix(), path.read_bytes()


def verify(archive):
    with zipfile.ZipFile(archive) as z:
        manifest = json.loads(z.read('windows_policy_validation/MANIFEST.json'))
        expected = {'windows_policy_validation/' + n for n in manifest['files']}
        if set(z.namelist()) != expected | {'windows_policy_validation/MANIFEST.json'}:
            raise RuntimeError('ZIP contains missing or unexpected files')
        for name, digest in manifest['files'].items():
            if hashlib.sha256(z.read('windows_policy_validation/' + name)).hexdigest() != digest:
                raise RuntimeError('ZIP hash mismatch: ' + name)
    print(f'ZIP verified: {len(expected)} payload files')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--verify', type=Path)
    args = parser.parse_args()
    if args.verify:
        verify(args.verify)
        return
    files = dict(payload())
    manifest = dict(package='windows_policy_validation', date='2026-09-13',
                    policies=['bounded', 'learned', 'value', 'combo35', 'rl4', 'rl6'],
                    files={name: hashlib.sha256(raw).hexdigest() for name, raw in files.items()})
    raw = (json.dumps(manifest, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    (PACKAGE / 'MANIFEST.json').write_bytes(raw)
    files['MANIFEST.json'] = raw
    output = ROOT / 'releases/Windows-Policy-Validation-20260913.zip'
    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as z:
        for name, data in sorted(files.items()):
            entry = zipfile.ZipInfo('windows_policy_validation/' + name, (2026, 9, 13, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = (0o100755 if name.endswith('.command') else 0o100644) << 16
            z.writestr(entry, data)
    output.with_suffix('.zip.sha256').write_text(hashlib.sha256(output.read_bytes()).hexdigest() + '  ' + output.name + '\n', encoding='ascii')
    verify(output)
    print(f'Built {output.name}: {output.stat().st_size} bytes')


if __name__ == '__main__':
    main()
