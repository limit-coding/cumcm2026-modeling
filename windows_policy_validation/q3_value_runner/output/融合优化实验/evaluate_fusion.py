import bootstrap_fusion
from bootstrap_fusion import HERE,PROJECT
import json
from shapely.geometry import Point
import compare
from group_policy import GroupPolicy
from fusion_policy import FusionPolicy,OPTIONS

VARIANTS=['strong7','tri_pool']+list(OPTIONS)
def execute(job):
    seed,layout,error,variant,stress,keep=job
    scenario=compare.stress_case(stress,error)[0] if stress is not None else compare.generate(seed=seed,layout=layout,error_model=error)
    truth={t.channel:Point(t.x,t.y) for t in scenario.targets};negative=[]
    Parent=GroupPolicy if variant=='tri_pool' else FusionPolicy
    class Policy(Parent):
        def __init__(self,*args,**kwargs):
            kwargs.update(dict(m=3,mode='pool') if variant=='tri_pool' else dict(variant=variant))
            super().__init__(*args,**kwargs)
        def measure(self,ch,q):
            kind=super().measure(ch,q)
            if ch in truth and (ch in self.unknown or ch in self.empty):negative.append(self.rem_by_channel[ch].distance(truth[ch]) if not self.rem_by_channel[ch].is_empty else float('inf'))
            return kind
    original=compare.Base3;old_here=compare.HERE
    try:
        if variant!='strong7':compare.Base3=Policy
        compare.HERE=HERE
        result=compare.execute((3,seed,layout,error,'baseline',stress,keep))
    finally:compare.Base3=original;compare.HERE=old_here
    result.update(variant=variant,max_negative_miss_m=max(negative,default=0.),negative_checks=len(negative))
    if keep:(HERE/'results'/keep/f'q3_{seed}_baseline'/'summary.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    return result

def valid(r):return compare.valid(r) and r['max_negative_miss_m']<1e-6
