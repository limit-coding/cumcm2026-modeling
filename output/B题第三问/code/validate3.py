from dataclasses import asdict
import itertools
import json
import hashlib
from experiments3 import ROOT,suite
from controller import Config

if __name__=='__main__':
    selected=json.loads((ROOT/'results/selected_config.json').read_text())
    cases=list(itertools.product(range(200,220),('uniform','boundary','clustered','minimum_radius'),
                                 ('zero','constant_positive','constant_negative','hashed','smooth')))
    jobs=[]
    for name,cfg in [('selected',selected),('baseline',asdict(Config(policy='baseline',local='center')))]:
        for s,l,e in cases:
            keep=f'{name}_{s}_{l}_{e}' if s==200 and e=='smooth' else None
            jobs.append((s,l,e,cfg,keep))
    manifest={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()
              for folder in ('code','simulator/jammer_sim') for p in (ROOT/folder).glob('*.py')}
    (ROOT/'results/validation_source_hashes.json').write_text(json.dumps(manifest,indent=2))
    suite(jobs,'validation.json')
