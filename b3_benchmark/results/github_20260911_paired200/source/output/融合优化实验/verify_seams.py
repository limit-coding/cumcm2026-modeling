"""Whole-policy minimum-radius boundary/seam fixtures, not performance samples."""
import bootstrap_fusion
from bootstrap_fusion import HERE
import json,math
import compare
from jammer_sim.scenario import Scenario,Target
from evaluate_fusion import execute,valid

def main():
    rows=[];original=compare.generate
    try:
        for k,rot in enumerate((0.,math.pi/12,math.pi/6,math.pi/3)):
            for error in ('constant_positive','hashed'):
                targets=[]
                for i in range(6):
                    angle=rot+(i+.5)*math.pi/3
                    targets.append(Target(i+1,1800*math.cos(angle),1800*math.sin(angle),1000.))
                for i in range(4):
                    angle=rot+i*math.pi/2
                    targets.append(Target(i+7,995*math.cos(angle),995*math.sin(angle),1000.))
                case=Scenario(100810+k,tuple(targets),error_model=error,layout='minimum_radius_seams')
                compare.generate=lambda **kwargs:case
                for variant in ('strong7','all'):
                    r=execute((case.seed,case.layout,error,variant,None,None))
                    rows.append(dict(seed=case.seed,error=error,variant=variant,valid=valid(r),stop=r['stop_reason'],cleared=r['cleared_count'],mean_s=r['average_time_s']))
    finally:compare.generate=original
    (HERE/'results/seam_checks.json').write_text(json.dumps(rows,indent=2),encoding='utf-8')
    assert all(r['valid'] for r in rows)
    print('Boundary/seam policy fixtures passed:',len(rows))

if __name__=='__main__':main()
