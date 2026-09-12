from dataclasses import asdict
import itertools
import json
import numpy as np
from experiments3 import ROOT, suite
from controller import Config


def configs():
    out = {'baseline':Config(policy='baseline',local='center'),
           'adaptive_center':Config(local='center'),
           'adaptive_no_2opt':Config(improve_route=False)}
    for rho in (1125.,1250.,1400.):
        for area in (400000.,1200000.,2400000.):
            out[f'r{int(rho)}_a{int(area/1000)}'] = Config(rho=rho,opportunistic_area=area)
    return out


if __name__=='__main__':
    cfgs=configs()
    cases=[(s,layout,('smooth','hashed','constant_positive')[s%3])
           for s,layout in itertools.product(range(100,106),('uniform','boundary','clustered','minimum_radius'))]
    jobs=[(s,l,e,asdict(c),None) for name,c in cfgs.items() for s,l,e in cases]
    rows=suite(jobs,'training.json')
    ranking=[]
    for name,c in cfgs.items():
        subset=[r for r in rows if r['config']==asdict(c)]
        ranking.append(dict(name=name,config=asdict(c),cases=len(subset),
                            success_rate=np.mean([r['complete'] and r['cleared_fraction']==1 for r in subset]),
                            mean_s=np.mean([r['average_time_s'] or 1e9 for r in subset]),
                            p90_s=np.percentile([r['average_time_s'] or 1e9 for r in subset],90)))
    ranking.sort(key=lambda x:(-x['success_rate'],x['mean_s']))
    (ROOT/'results'/'ranking.json').write_text(json.dumps(ranking,indent=2))
    (ROOT/'results'/'selected_config.json').write_text(json.dumps(ranking[0]['config'],indent=2))
    print(json.dumps(ranking,indent=2))
