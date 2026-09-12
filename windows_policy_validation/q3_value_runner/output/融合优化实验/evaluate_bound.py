import bootstrap_fusion
from bootstrap_fusion import HERE
import json
import compare,evaluate_fusion
from count_bound_policy import BoundFusion,BoundOriginal
from guarded_policy import GuardedFusion
from evaluate_fusion import valid

def execute(job):
    seed,layout,error,variant,stress,keep=job
    original=compare.Base3;fusion=evaluate_fusion.FusionPolicy
    base_variant={'bound_all':'all','bound_original':'strong7','guarded_all':'all'}.get(variant,variant)
    try:
        if variant=='bound_all':evaluate_fusion.FusionPolicy=BoundFusion
        if variant=='guarded_all':evaluate_fusion.FusionPolicy=GuardedFusion
        if variant=='bound_original':compare.Base3=BoundOriginal
        result=evaluate_fusion.execute((seed,layout,error,base_variant,stress,keep))
    finally:compare.Base3=original;evaluate_fusion.FusionPolicy=fusion
    result['variant']=variant
    if keep:(HERE/'results'/keep/f'q3_{seed}_baseline'/'summary.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    return result
