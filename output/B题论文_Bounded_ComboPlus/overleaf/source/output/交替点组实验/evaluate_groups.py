import bootstrap_groups
from bootstrap_groups import HERE,PROJECT
import json
import numpy as np
from shapely.geometry import Point
import compare
from group_policy import GroupPolicy

VARIANTS={'strong7':None,'tri_pool':(3,'pool'),'tri_stage':(3,'stage'),'tri_adaptive':(3,'adaptive'),
          'square_pool':(4,'pool'),'square_stage':(4,'stage'),'square_adaptive':(4,'adaptive'),'square_rr':(4,'rr')}

def execute(job):
    seed,layout,error,variant,stress,keep=job
    scenario=compare.stress_case(stress,error)[0] if stress is not None else compare.generate(seed=seed,layout=layout,error_model=error)
    sources={t.channel:Point(t.x,t.y) for t in scenario.targets};negative_misses=[]
    class Policy(GroupPolicy):
        def __init__(self,*args,**kwargs):super().__init__(*args,m=VARIANTS[variant][0],mode=VARIANTS[variant][1],**kwargs)
        def measure(self,ch,q):
            response=super().measure(ch,q)
            if ch in self.unknown and ch in sources:negative_misses.append(self.rem_by_channel[ch].distance(sources[ch]))
            return response
    original=compare.Base3;old_here=compare.HERE
    try:
        if variant!='strong7':compare.Base3=Policy
        compare.HERE=HERE
        result=compare.execute((3,seed,layout,error,'baseline',stress,keep))
    finally:compare.Base3=original;compare.HERE=old_here
    result.update(variant=variant,max_negative_miss_m=max(negative_misses,default=0.),negative_checks=len(negative_misses))
    if keep:(HERE/'results'/keep/f'q3_{seed}_baseline'/'summary.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    return result

def valid(r):return compare.valid(r) and r['max_negative_miss_m']<1e-6
