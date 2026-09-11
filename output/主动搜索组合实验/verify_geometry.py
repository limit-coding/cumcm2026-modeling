"""Independent exercise of every new fraction, using constructed true bearings."""
import bootstrap_active
from bootstrap_active import HERE
import json, math
import numpy as np
from shapely.geometry import Point,Polygon
from geometry4 import pair_probes,clip,observe,disk_outer,ring_plan,DOMAIN
from shapely.ops import unary_union

def main():
    rng=np.random.default_rng(991127);checks=0;cuts=0;skips=0;worst=0.;largest=0.
    for i in range(2000):
        target=rng.uniform(-900,900,2);angle=rng.uniform(-math.pi,math.pi);distance=rng.uniform(6,1499)
        anchor=target-distance*np.array([math.cos(angle),math.sin(angle)])
        error=float(rng.choice([-1.,0.,1.])) if i%3==0 else rng.uniform(-1,1)
        reading=round((math.degrees(angle)+error)%360,2)%360
        poly=observe(disk_outer([0,0],1800),anchor,reading)
        phi=angle+math.pi+rng.choice([-1,1])*(math.pi/2 if i%2 else rng.uniform(0,math.pi/2))
        normal=np.array([math.cos(phi),math.sin(phi)])
        for frac in (.25,.4,.55,.7):
            try:probes,e,cut,bound=pair_probes(poly,anchor,reading,frac)
            except RuntimeError:skips+=1;continue
            assert bound<=999.5 and cut>0
            largest=max(largest,float(bound));checks+=1
            if all(normal@(q-target)<-1e-10 for q in probes):
                child=clip(poly,e,float(e@anchor+cut));violation=Polygon(child).distance(Point(*target))
                cuts+=1;worst=max(worst,float(violation));assert violation<1e-5
    pts,ids,pieces=ring_plan();assert unary_union(pieces).covers(DOMAIN)
    result=dict(valid=True,constructed_scenes=2000,certified_pair_checks=checks,ineligible_pairs_skipped=skips,
        certified_silence_cuts=cuts,max_truth_violation_m=worst,largest_distance_bound_m=largest,
        continuous_ring_covered=True,stations=len(pts),fractions=[.25,.4,.55,.7])
    (HERE/'results/geometry_audit.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result,indent=2))

if __name__=='__main__':main()
