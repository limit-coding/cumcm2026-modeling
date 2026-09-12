"""Freeze the two audited releases; register unique, source-versioned candidates."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import run_official_batch as batch


def main():
    folder=ROOT/'output/官方八策略持续测试'
    lanes=[(3,'bounded','released_transfer_model','output/01_41机制迁移实验'),
           (4,'exact','released_q4_redesign','output/第四问结构优化实验')]
    registry=ROOT/'official_batch/extra_candidates.json'
    entries=json.loads(registry.read_text(encoding='utf-8')) if registry.exists() else []
    commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    for question,variant,module,directory in lanes:
        decision=json.loads((ROOT/directory/'results/decision.json').read_text(encoding='utf-8'))
        canonical=json.loads((ROOT/directory/'canonical_source_hashes.json').read_text(encoding='utf-8'))
        names=set(decision['hashes']) | {module+'.py',directory+'/results/decision.json',directory+'/canonical_source_hashes.json',
                     'output/B题第四问/results/selected_config.json','output/科研迁移稳定性实验/results/final_decision.json'}
        files={}
        for name in sorted(names):
            raw=(ROOT/name).read_bytes().replace(b'\r\n',b'\n')
            if name in canonical and hashlib.sha256(raw).hexdigest()!=canonical[name]:
                raise RuntimeError('Audited canonical source mismatch: '+name)
            files[name]=raw
        hashes={name:hashlib.sha256(raw).hexdigest() for name,raw in files.items()}
        version=hashlib.sha256(json.dumps(hashes,sort_keys=True).encode()).hexdigest()[:16]
        runtime=folder/'versions'/version/'source'
        for name,raw in files.items():
            path=runtime/name
            if path.exists() and path.read_bytes()!=raw:
                raise RuntimeError('Existing frozen source differs: '+str(path))
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(raw)
        entry=dict(key=f'q{question}_{variant}_{version[:8]}',question=question,label=f'新发布 {variant} [{version[:8]}]',
                   implementation=variant,factory=module,source_version=version,runtime=str(runtime.relative_to(folder)),enabled=True,
                   added_commit=commit)
        batch.save(runtime.parent/'manifest.json',dict(version=version,files=hashes,candidates=[entry],source_commit=commit))
        if not any(c['key']==entry['key'] for c in entries):
            entries.append(entry)
        print(f'Registered Q{question} {variant}: {version}, {len(files)} source files')
    batch.save(registry,entries)


if __name__=='__main__':main()
