from dataclasses import asdict
import itertools
import json
import numpy as np
from experiments3 import ROOT, suite
from controller import Config

def configs():
    base=dict(opportunistic_area=2400000.)
    choices={'fixed_selected':Config(**base),
             'sector_only':Config(**base,sector_pruning=True),
             'flexible':Config(**base,sector_pruning=True,flexible_stations=True),
             'share_only':Config(**base,share_measurements=True),
             'rotation_only':Config(**base,auto_rotation=True)}
    for area in (800000.,1600000.,2400000.,4000000.):
        choices[f'full_a{int(area/1000)}']=Config(opportunistic_area=area,sector_pruning=True,
                               flexible_stations=True,auto_rotation=True,share_measurements=True)
    choices['full_center']=Config(opportunistic_area=2400000.,sector_pruning=True,
                  flexible_stations=True,auto_rotation=True,share_measurements=True,local='center')
    choices['baseline']=Config(policy='baseline',local='center')
    return choices

if __name__=='__main__':
    cfgs=configs()
    cases=[(s,l,('smooth','hashed','constant_positive')[s%3])
           for s,l in itertools.product(range(100,112),('uniform','boundary','clustered','minimum_radius'))]
    rows=suite([(s,l,e,asdict(c),None) for c in cfgs.values() for s,l,e in cases],'training_advanced.json')
    ranking=[]
    for name,c in cfgs.items():
        subset=[r for r in rows if r['config']==asdict(c)]
        ranking.append(dict(name=name,config=asdict(c),cases=len(subset),
                            success_rate=float(np.mean([r['complete'] and r['cleared_fraction']==1 for r in subset])),
                            mean_s=float(np.mean([r['average_time_s'] or 1e9 for r in subset])),
                            p90_s=float(np.percentile([r['average_time_s'] or 1e9 for r in subset],90))))
    ranking.sort(key=lambda x:(-x['success_rate'],x['mean_s']))
    (ROOT/'results'/'ranking_advanced.json').write_text(json.dumps(ranking,indent=2))
    (ROOT/'results'/'selected_config.json').write_text(json.dumps(ranking[0]['config'],indent=2))
    print(json.dumps(ranking,indent=2))
