from dataclasses import asdict
import json,numpy as np
from experiments4 import suite,ROOT,Config

if __name__=='__main__':
    base=dict(asdict(Config()),search='ring')
    variants={
      'ring_baseline':dict(base,policy='baseline',share=False,opportunistic=False,prune=False),
      'ring_interleave':dict(base,share=False,opportunistic=False,prune=False),
      'ring_share':dict(base,opportunistic=False,prune=False),
      'ring_prune':dict(base,opportunistic=False),
      'ring_full':base,
      'ring_center':dict(base,local='center'),
      'ring_pair40':dict(base,fraction=.4),
      'ring_pair60':dict(base,fraction=.6),
      'ring_opt20':dict(base,optical_threshold=19.8),
      'ring_opt50':dict(base,optical_threshold=50),
      'ring_7_14':dict(base,inner_n=7,outer_n=14,inner_radius=980,outer_radius=1850),
      'ring_9_12':dict(base,inner_n=9,outer_n=12,inner_radius=999,outer_radius=1870),
    }
    cases=[(seed,layout,error,beam) for seed in range(100,104)
           for layout in ('uniform','boundary','clustered','minimum_radius')
           for error,beam in [('smooth','mixed'),('constant_positive','outward'),('hashed','tangent')]]
    jobs=[(*case,cfg,None) for cfg in variants.values() for case in cases]
    rows=suite(jobs,'training_ring.json')
    ranking=[];n=len(cases)
    for i,(name,cfg) in enumerate(variants.items()):
        group=rows[i*n:(i+1)*n]
        ranking.append(dict(name=name,config=cfg,complete=sum(r['complete'] for r in group),
                            mean_s=float(np.mean([r['average_time_s'] for r in group])),cases=n))
    ranking.sort(key=lambda r:(-r['complete'],r['mean_s']))
    (ROOT/'results/ranking_ring.json').write_text(json.dumps(ranking,indent=2))
    (ROOT/'results/selected_config.json').write_text(json.dumps(ranking[0]['config'],indent=2))
    print(json.dumps(ranking,indent=2))
