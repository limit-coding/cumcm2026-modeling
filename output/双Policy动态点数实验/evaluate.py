import bootstrap_policy
from bootstrap_policy import HERE,PROJECT
import json
from contextlib import contextmanager
import numpy as np
import compare
from policies import SequentialPolicy

VARIANTS=('strong7','p1_fixed','p2_fixed','p1_dynamic','p2_dynamic')

def execute(job):
    seed,layout,error,variant,stress,keep=job
    class Policy(SequentialPolicy):
        def __init__(self,*args,**kwargs):
            super().__init__(*args,deferred=variant.startswith('p2'),dynamic=variant.endswith('dynamic'),**kwargs)
    original=compare.Base3;old_here=compare.HERE
    try:
        if variant!='strong7':compare.Base3=Policy
        compare.HERE=HERE
        r=compare.execute((3,seed,layout,error,'baseline',stress,keep))
    finally:compare.Base3=original;compare.HERE=old_here
    r['variant']=variant
    # State certificates are audited with true locations only after policy exits.
    if variant!='strong7':
        scenario=compare.stress_case(stress,error)[0] if stress is not None else compare.generate(seed=seed,layout=layout,error_model=error)
        sources={t.channel:np.array([t.x,t.y]) for t in scenario.targets}
        r['max_ready_true_distance_m']=max((float(np.linalg.norm(np.array(cert['point'])-sources[int(ch)])) for ch,cert in r['ready_certificates'].items()),default=0.)
    else:r['max_ready_true_distance_m']=0.
    if keep:
        path=HERE/'results'/keep/f'q3_{seed}_baseline'/'summary.json'
        path.write_text(json.dumps(r,indent=2),encoding='utf-8')
    return r

def valid(r):return compare.valid(r) and r['max_ready_true_distance_m']<=19.80001
