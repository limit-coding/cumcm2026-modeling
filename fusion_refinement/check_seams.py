"""Minimum reception radius fixtures on coverage seams and the outer boundary."""
import json
import math
from pathlib import Path
from evaluate import run
import b3_benchmark
from jammer_sim.scenario import Scenario, Target


def main():
    suite = Path(__file__).resolve().parent/'seams'
    (suite/'cases').mkdir(parents=True,exist_ok=True)
    rows=[]
    for k,rotation in enumerate((0.,math.pi/12,math.pi/6,math.pi/3)):
        for error in ('constant_positive','constant_negative','hashed'):
            targets=[]
            for i in range(6):
                theta=rotation+(i+.5)*math.pi/3
                targets.append(Target(i+1,1800*math.cos(theta),1800*math.sin(theta),1000.))
            for i in range(4):
                theta=rotation+i*math.pi/2
                targets.append(Target(i+7,995*math.cos(theta),995*math.sin(theta),1000.))
            case=f'seam_{k}_{error}'
            Scenario(963000+k,tuple(targets),error_model=error,layout='minimum_radius_seams').save(suite/'cases'/(case+'.json'))
            for v in ('guarded_all','near'):
                row=run((str(suite),case,v));rows.append(row)
                assert row['passed'] and row['failed_clear_count']==0, row
    (suite/'rows.json').write_text(json.dumps(rows))
    print(f'{len(rows)} boundary/seam runs passed')


if __name__=='__main__':
    main()
