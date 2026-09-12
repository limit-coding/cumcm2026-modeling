import bootstrap_density
from bootstrap_density import HERE
import json,math
import numpy as np
from shapely.ops import unary_union
from density import functions,safe_bounds,execute,VARIANTS
from geometry3 import cover_disk,DOMAIN
import compare

def main():
    results=[]
    for variant,(total,free) in VARIANTS.items():
        stations,sectors,route=functions(total,free)
        lo,hi=safe_bounds(total) if free else (1125.,1725.)
        for rotation in np.arange(12)*math.pi/36:
            cells=sectors(rotation)
            for rho in (lo,hi):
                qs=stations(rho,rotation)
                for cell,q in zip(cells,qs):
                    missing=cell.difference(cover_disk([0,0])).difference(cover_disk(q))
                    assert missing.is_empty,(variant,rotation,rho,missing.area)
                assert DOMAIN.difference(unary_union([cover_disk([0,0])]+[cover_disk(q) for q in qs])).is_empty
        results.append(dict(variant=variant,radial_bounds_m=[lo,hi],rotations_checked=12,endpoint_cover_checks='passed'))
    for seed in (70001,70002,70003):
        for layout in ('uniform','boundary'):
            a=compare.execute((3,seed,layout,'hashed','baseline',None,None))
            b=execute((seed,layout,'hashed','base7',None))
            assert a['action_trace_sha256']==b['action_trace_sha256']
            assert a['virtual_time_s']==b['virtual_time_s'] and compare.valid(b)
    (HERE/'results').mkdir(exist_ok=True)
    (HERE/'results/geometry_validation.json').write_text(json.dumps(dict(geometry=results,baseline_equivalence_cases=6),indent=2),encoding='utf-8')
    print(json.dumps(results,indent=2));print('Baseline action equivalence: 6/6')

if __name__=='__main__':main()
