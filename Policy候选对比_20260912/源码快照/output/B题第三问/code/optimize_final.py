from dataclasses import asdict
import itertools
import json
import numpy as np
from experiments3 import ROOT,suite
from controller import Config

if __name__=='__main__':
    best=json.loads((ROOT/'results/selected_config.json').read_text())
    configs={'previous_best':Config(**best)}
    for local,lat in [('center',60.),('lookahead',30.),('lookahead',60.),('lookahead',100.),('lookahead',160.)]:
        c=best | dict(local=local,lateral=lat,use_negative_information=True)
        configs[f'negative_{local}_{int(lat)}']=Config(**c)
    cases=[(s,l,('smooth','hashed','constant_positive')[s%3])
           for s,l in itertools.product(range(100,112),('uniform','boundary','clustered','minimum_radius'))]
    rows=suite([(s,l,e,asdict(c),None) for c in configs.values() for s,l,e in cases],'training_final.json')
    ranking=[]
    for name,c in configs.items():
        rr=[r for r in rows if r['config']==asdict(c)]
        ranking.append(dict(name=name,config=asdict(c),cases=len(rr),
          success_rate=float(np.mean([r['complete'] and r['cleared_fraction']==1 for r in rr])),
          mean_s=float(np.mean([r['average_time_s'] or 1e9 for r in rr])),
          p90_s=float(np.percentile([r['average_time_s'] or 1e9 for r in rr],90))))
    ranking.sort(key=lambda x:(-x['success_rate'],x['mean_s']))
    (ROOT/'results/ranking_final.json').write_text(json.dumps(ranking,indent=2))
    (ROOT/'results/selected_config.json').write_text(json.dumps(ranking[0]['config'],indent=2))
    print(json.dumps(ranking,indent=2))
