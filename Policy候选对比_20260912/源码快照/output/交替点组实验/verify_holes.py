"""Adversarial evidence check, separate from the locked performance samples."""
import bootstrap_groups
from bootstrap_groups import HERE
import json, math
import compare
from jammer_sim.scenario import Scenario,Target
from evaluate_groups import execute,valid
from geometry_groups import points,selected_radius

def main():
    rows=[]
    original=compare.generate
    try:
        for m,prefix in ((3,'tri'),(4,'square')):
            angle=math.pi/m
            xy=(1799*math.cos(angle),1799*math.sin(angle))
            aa,bb=points(m,selected_radius(m))
            assert min(math.dist(xy,q) for q in aa)>1000
            assert min(math.dist(xy,q) for q in bb)<1000
            case=Scenario(90002+m,tuple(Target(ch,*xy,1000.) for ch in range(1,11)),error_model='hashed',layout='A_group_hole')
            compare.generate=lambda **kwargs:case
            for mode in (('stage','adaptive') if m==3 else ('stage','adaptive','rr')):
                v=prefix+'_'+mode
                r=execute((case.seed,case.layout,case.error_model,v,None,f'hole/{v}'))
                assert valid(r),(v,r['stop_reason'])
                assert len(r['discovery_group'])==10 and set(r['discovery_group'].values())=={1}
                rows.append(dict(variant=v,valid=True,source_position=xy,cleared=r['cleared_count'],all_first_detected_in_B=True))
    finally:
        compare.generate=original
    (HERE/'results/hole_checks.json').write_text(json.dumps(rows,indent=2),encoding='utf-8')
    print(json.dumps(rows,indent=2))

if __name__=='__main__':main()
