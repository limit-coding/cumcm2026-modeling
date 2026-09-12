from dataclasses import asdict
import json,numpy as np
from experiments4 import suite,ROOT,Config

if __name__=='__main__':
    base=dict(asdict(Config()),**json.loads((ROOT/'results/selected_config.json').read_text()))
    variants={
      'selected_ring':base,
      'center_no_opp':dict(base,local='center'),
      'pair40_no_opp':dict(base,fraction=.4),
      'pair60_no_opp':dict(base,fraction=.6),
      'opt50_no_opp':dict(base,optical_threshold=50),
      'opt20_no_opp':dict(base,optical_threshold=19.8),
      'route3':dict(base,route_starts=3),
      'route6':dict(base,route_starts=6),
    }
    cases=[(seed,layout,error,beam) for seed in range(100,104)
           for layout in ('uniform','boundary','clustered','minimum_radius')
           for error,beam in [('smooth','mixed'),('constant_positive','outward'),('hashed','tangent')]]
    rows=suite([(*case,cfg,None) for cfg in variants.values() for case in cases],'training_final.json')
    ranking=[];n=len(cases)
    for i,(name,cfg) in enumerate(variants.items()):
        group=rows[i*n:(i+1)*n]
        ranking.append(dict(name=name,config=cfg,complete=sum(r['complete'] for r in group),
                            mean_s=float(np.mean([r['average_time_s'] for r in group])),cases=n))
    ranking.sort(key=lambda r:(-r['complete'],r['mean_s']))
    (ROOT/'results/ranking_final.json').write_text(json.dumps(ranking,indent=2))
    (ROOT/'results/selected_config.json').write_text(json.dumps(ranking[0]['config'],indent=2))
    print(json.dumps(ranking,indent=2))
