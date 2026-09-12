"""Verify the complete bundle without executing any bundled skill code."""
from pathlib import Path
import hashlib, json, sys

def verify(root):
    root=Path(root).resolve()
    manifest=json.loads((root/'manifest.json').read_text(encoding='utf-8'))
    problems=[]
    for item in manifest['files']:
        path=(root/item['path']).resolve()
        if not path.is_relative_to(root):
            problems.append('Unsafe manifest path'); continue
        if not path.is_file():
            problems.append('Missing: '+item['path']); continue
        content=path.read_bytes()
        if len(content)!=item['size'] or hashlib.sha256(content).hexdigest()!=item['sha256']:
            problems.append('Mismatch: '+item['path'])
    for skill in manifest['skills']:
        skill_path=(root/skill['path']).resolve()
        if not skill_path.is_relative_to(root) or not (skill_path/'SKILL.md').is_file():
            problems.append('Missing/invalid skill: '+skill['name'])
    listed={item['path'] for item in manifest['files']}|{'manifest.json'}
    for path in root.rglob('*'):
        if path.is_file() and '__pycache__' not in path.parts and path.relative_to(root).as_posix() not in listed:
            problems.append('Unlisted: '+path.relative_to(root).as_posix())
    if problems:
        raise ValueError('\n'.join(problems))
    return manifest

if __name__=='__main__':
    root=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1]
    try:
        result=verify(root)
        print(f"Verified {len(result['files'])} files and {len(result['skills'])} skills.")
    except (OSError,ValueError,KeyError) as exc:
        print(str(exc),file=sys.stderr);sys.exit(1)
