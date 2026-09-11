import bootstrap_groups
from bootstrap_groups import HERE
import json,math
from functools import lru_cache
import numpy as np
from scipy.optimize import minimize_scalar
from shapely.ops import unary_union
from geometry3 import DOMAIN,cover_disk
from density import safe_bounds

def points(m,rho,rotation=0.,offset=None):
    t=np.arange(m)*2*math.pi/m+rotation
    delta=math.pi/m if offset is None else offset
    return (rho*np.c_[np.cos(t),np.sin(t)],rho*np.c_[np.cos(t+delta),np.sin(t+delta)])

def stats(m,rho,offset=None):
    a,b=points(m,rho,offset=offset);c=cover_disk([0.,0.])
    aa=unary_union([cover_disk(q) for q in a]);bb=unary_union([cover_disk(q) for q in b])
    union=unary_union([c,aa,bb]);area=DOMAIN.area
    return dict(m=m,rho_m=float(rho),a_fraction=DOMAIN.intersection(aa).area/area,
                center_a_fraction=DOMAIN.intersection(unary_union([c,aa])).area/area,
                ab_fraction=DOMAIN.intersection(unary_union([aa,bb])).area/area,
                center_ab_fraction=DOMAIN.intersection(union).area/area,
                uncovered_m2=DOMAIN.difference(union).area,
                complete=DOMAIN.difference(union).is_empty)

@lru_cache(maxsize=2)
def selected_radius(m):
    # Geometry-only choice, no outcome or target information.
    lo,hi=safe_bounds(2*m+1)
    grid=np.linspace(lo,hi,61)
    objective=lambda r:-stats(m,float(r))['center_a_fraction']
    i=int(np.argmin([objective(r) for r in grid]))
    opt=minimize_scalar(objective,bounds=(grid[max(0,i-1)],grid[min(len(grid)-1,i+1)]),method='bounded',options={'xatol':.01})
    return float(min((lo,hi,opt.x,grid[i]),key=objective))

def main():
    out=HERE/'results';out.mkdir(exist_ok=True)
    rows=[]
    for m in (3,4):
        rho=selected_radius(m);row=stats(m,rho);assert row['complete']
        lo,hi=safe_bounds(2*m+1);row['allowed_radius_m']=[lo,hi]
        row['selected_rotation_deg']=180/m;rows.append(row)
        for r in (lo,rho,hi):
            for rot in (0.,.19,.73):
                a,b=points(m,r,rot)
                assert DOMAIN.difference(unary_union([cover_disk([0,0])]+[cover_disk(q) for q in np.vstack((a,b))])).is_empty
    wrong=stats(3,selected_radius(3),offset=math.pi/4)
    (out/'coverage.json').write_text(json.dumps(dict(selected=rows,triangle_rotate45=wrong),indent=2),encoding='utf-8')
    print(json.dumps(dict(selected=rows,triangle_rotate45=wrong),indent=2))

if __name__=='__main__':main()
