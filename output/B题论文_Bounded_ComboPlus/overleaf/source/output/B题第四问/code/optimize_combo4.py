from dataclasses import asdict
import json,numpy as np
from experiments4 import suite,ROOT,Config

if __name__=='__main__':
    base=dict(asdict(Config()),**json.loads((ROOT/'results/selected_config.json').read_text()))
    variants={'previous_best':base}
    for frac in [.4,.5]:
        for radius in [36,50,75]:
            name=f'pair_{frac}_opt_{radius}'
            variants[name]=dict(base,fraction=frac,optical_threshold=radius,optical_fail_pair=True)
    cases=[(seed,layout,error,beam) for seed in range(100,104)
           for layout in ('uniform','boundary','clustered','minimum_radius')
           for error,beam in [('smooth','mixed'),('constant_positive','outward'),('hashed','tangent')]]
    rows=suite([(*case,cfg,None) for cfg in variants.values() for case in cases],'training_combo.json')
    ranking=[];n=len(cases)
    for i,(name,cfg) in enumerate(variants.items()):
        group=rows[i*n:(i+1)*n]
        ranking.append(dict(name=name,config=cfg,complete=sum(r['complete'] for r in group),
                            mean_s=float(np.mean([r['average_time_s'] for r in group])),cases=n))
    ranking.sort(key=lambda r:(-r['complete'],r['mean_s']))
    (ROOT/'results/ranking_combo.json').write_text(json.dumps(ranking,indent=2))
    (ROOT/'results/selected_config.json').write_text(json.dumps(ranking[0]['config'],indent=2))
    print(json.dumps(ranking,indent=2))
