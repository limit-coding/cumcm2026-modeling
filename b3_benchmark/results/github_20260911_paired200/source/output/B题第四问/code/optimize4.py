from dataclasses import asdict
import json,math
import numpy as np
from shapely.geometry import Polygon
from shapely.ops import unary_union
from geometry4 import mesh,DOMAIN,route_order
from experiments4 import suite,ROOT,Config


def mesh_search():
    rows=[]
    for sx in np.linspace(0,1,7,endpoint=False):
        for sy in np.linspace(0,math.sqrt(3)/2,7,endpoint=False):
            pts,tris=mesh(offset=(sx*999,sy*999))
            order=route_order(np.zeros(2),list(pts));walk=np.vstack((np.zeros(2),pts[order]))
            length=np.linalg.norm(np.diff(walk,axis=0),axis=1).sum()
            union=unary_union([Polygon(pts[t]) for t in tris])
            assert DOMAIN.difference(union).area<1e-8
            rows.append(dict(offset_x=sx*999,offset_y=sy*999,n=len(pts),route_m=length))
    rows.sort(key=lambda r:120*r['n']+r['route_m']/5)
    (ROOT/'results/mesh_search.json').write_text(json.dumps(rows,indent=2))
    return rows[0]


if __name__=='__main__':
    best=mesh_search();print('Mesh',best,flush=True)
    base=asdict(Config());base.update({k:best[k] for k in ('offset_x','offset_y')})
    variants={
        'base_pair':dict(base,policy='baseline',share=False,opportunistic=False,prune=False),
        'interleave':dict(base,share=False,opportunistic=False,prune=False),
        'sharing':dict(base,opportunistic=False,prune=False),
        'full_pair':base,
        'full_center':dict(base,local='center'),
        'pair_40':dict(base,fraction=.4),
        'pair_60':dict(base,fraction=.6),
        'optical_20':dict(base,optical_threshold=19.8),
        'optical_50':dict(base,optical_threshold=50.),
    }
    jobs=[(seed,layout,error,beam,cfg,None) for cfg in variants.values()
          for seed in range(100,104) for layout in ('uniform','boundary','clustered')
          for error,beam in [('smooth','mixed'),('constant_positive','outward')]]
    rows=suite(jobs,'training.json')
    ranking=[];n=len(jobs)//len(variants)
    for i,(name,cfg) in enumerate(variants.items()):
        group=rows[i*n:(i+1)*n]
        ranking.append(dict(name=name,config=cfg,complete=sum(r['complete'] for r in group),
                            mean_s=float(np.mean([r['average_time_s'] for r in group])),cases=n))
    ranking.sort(key=lambda r:(-r['complete'],r['mean_s']))
    (ROOT/'results/ranking.json').write_text(json.dumps(ranking,indent=2))
    (ROOT/'results/selected_config.json').write_text(json.dumps(ranking[0]['config'],indent=2))
    print(json.dumps(ranking,indent=2))
