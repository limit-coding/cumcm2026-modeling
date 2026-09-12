"""Read-only integrity checks; output is confined to the experiments directory."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
from . import ROOT, HERE


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda: f.read(4 * 1024 * 1024), b''):
            h.update(b)
    return h.hexdigest()


def check(full=False):
    before = json.loads((HERE / 'audit/before.json').read_text())['files']
    changed, missing, added = [], [], []
    for rel, old in before.items():
        p = ROOT / rel
        if not p.exists() and not p.is_symlink():
            missing.append(rel)
        elif 'symlink' in old:
            if not p.is_symlink() or os.readlink(p) != old['symlink']:
                changed.append(rel)
        else:
            s = p.stat()
            core = (rel.startswith('output/B题第三问/code/') or
                    rel.startswith('output/B题第三问/simulator') or
                    rel.startswith('output/B题第一问/code/') or
                    rel == 'output/B题第三问/results/selected_config.json' or
                    rel.startswith('run_b3_'))
            if full or core or s.st_size != old['size'] or s.st_mtime_ns != old['mtime_ns']:
                if digest(p) != old['sha256']:
                    changed.append(rel)
    for d, dirs, names in os.walk(ROOT):
        dirs[:] = [x for x in dirs if not (Path(d) == ROOT and x in ('.git', 'policy_experiments'))]
        for name in names:
            rel = str((Path(d) / name).relative_to(ROOT))
            if rel not in before:
                added.append(rel)
    diff = subprocess.check_output(['git', 'diff', '--binary', 'HEAD'], cwd=ROOT)
    result = dict(full_hash=full, existing_files_checked=len(before), changed=changed,
                  missing=missing, additions_outside_experiments=added,
                  git_diff_unchanged=diff == (HERE / 'audit/git_diff_before.patch').read_bytes(),
                  commit_unchanged=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT).decode()==(HERE/'audit/commit.txt').read_text())
    protected = set(json.loads((HERE / 'audit/baseline_manifest.json').read_text())['dependencies'])
    result['baseline_changed'] = sorted(protected.intersection(changed))
    result['baseline_missing'] = sorted(protected.intersection(missing))
    result['baseline_passed'] = not result['baseline_changed'] and not result['baseline_missing']
    result['existing_file_differences'] = {
        rel: {'before_sha256': before[rel].get('sha256'), 'after_sha256': digest(ROOT / rel)}
        for rel in changed if not (ROOT / rel).is_symlink()
    }
    result['passed'] = not changed and not missing and not added and result['git_diff_unchanged'] and result['commit_unchanged']
    return result


if __name__ == '__main__':
    result = check(full=True)
    (HERE / 'audit/after.json').write_text(json.dumps(result, ensure_ascii=False, indent=2))
    # Include the inventory itself, which is also newly created.
    inventory = HERE / 'audit/added_files.txt'
    inventory.touch(exist_ok=True)
    inventory.write_text('\n'.join(sorted(str(p.relative_to(ROOT)) for p in HERE.rglob('*') if p.is_file()))+'\n')
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(0 if result['passed'] else 1)
