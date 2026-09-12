"""Independent full-path arithmetic and old-policy trace identity checks."""
from pathlib import Path
import sys,json,math,importlib.util
import numpy as np
ROOT=Path(__file__).resolve().parent;HERE=ROOT/'output/路线边际价值实验'
sys.path.insert(0,str(HERE))
import experiment as ex
from routevalue_policy import marginal_cost

def geometry():
    rng=np.random.default_rng(16000912);worst=0.;checks=0
    def length(start,points):
        seq=[start]+list(points)
        return sum(math.dist(a,b) for a,b in zip(seq,seq[1:]))
    for n in range(17):
        for j in range(30):
            q=rng.uniform(-2000,2000,2);others=list(rng.uniform(-2000,2000,(n,2)))
            c=rng.uniform(-2000,2000,2);new=rng.uniform(-2000,2000,2)
            if j==0 and n:others=[q.copy() for _ in range(n)];c=q.copy()
            for index in range(n+1):
                for kind in ('fixed','insert'):
                    old=marginal_cost(q,others,index,c,kind)
                    after=marginal_cost(q,others,index,new,kind)
                    slots=[index] if kind=='fixed' else range(n+1)
                    fullold=min(length(q,others[:k]+[c]+others[k:]) for k in slots)
                    fullnew=min(length(q,others[:k]+[new]+others[k:]) for k in slots)
                    error=abs(after-old-(fullnew-fullold));worst=max(worst,error);checks+=1
                    assert error<1e-8
                    assert marginal_cost(q,others,index,c,kind)==old
    return dict(checks=checks,max_error_m=worst,valid=True)

def identity():
    spec=importlib.util.spec_from_file_location('old_transfer',ROOT/'output/01_41机制迁移实验/experiment.py')
    old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
    rows=[json.loads(s) for s in (HERE/'results/smoke.jsonl').read_text(encoding='utf-8').splitlines()]
    checks=[]
    for r in rows:
        if r['variant']!=ex.BASELINE:continue
        # Only old evaluator's module output directory is redirected; policy unchanged.
        old.old.HERE=HERE
        rr=old.execute((3,'identity',r['n'],r['seed'],r['layout'],r['error'],0,'bounded',True))
        keys=('virtual_time_s','action_trace_sha256','scenario_sha256','cleared_count')
        assert rr['valid'] and all(rr[k]==r[k] for k in keys)
        checks.append({k:r[k] for k in ('seed','n',*keys)})
    assert len(checks)==7
    return dict(valid=True,runs=7,checks=checks)

if __name__=='__main__':
    action=sys.argv[1];result=geometry() if action=='geometry' else identity()
    (HERE/'results').mkdir(exist_ok=True)
    (HERE/'results'/f'{action}.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result,indent=2))
