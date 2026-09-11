import bootstrap_fusion
from bootstrap_fusion import HERE
import json,itertools
import numpy as np
from shapely.ops import unary_union
from geometry3 import DOMAIN,cover_disk,sectors,stations,route_order
from routing_fusion import plan,length,improved_order,coverage_cells

def main():
    rng=np.random.default_rng(100801);rows=[]
    for i in range(40):
        rotation=float(rng.uniform(0,np.pi/3));cells=coverage_cells(rotation);remaining=DOMAIN.difference(cover_disk([0,0]))
        for _ in range(i%4):remaining=remaining.difference(cover_disk(rng.uniform(-1400,1400,2)))
        partition=unary_union(cells)
        assert remaining.difference(partition).is_empty
        pp=list(stations(1125,rotation));cc={j:remaining.intersection(c) for j,c in enumerate(cells) if not remaining.intersection(c).is_empty}
        position=rng.uniform(-1200,1200,2)
        order,coords,metrics=plan(position,pp,cc,region=True,route=True)
        assert all(c.difference(cover_disk(coords[j])).is_empty for j,c in cc.items())
        rows.append(dict(case=i,static_saving_m=metrics['static_saving_m']))
    gaps=[]
    for n in (3,4,5,6,7):
        pp=list(rng.uniform(-1800,1800,(n,2)));position=rng.uniform(-1800,1800,2)
        r=improved_order(position,pp);old=route_order(position,pp,True)
        assert sorted(r)==list(range(n))
        best=min(length(position,pp,order) for order in itertools.permutations(range(n)))
        actual=length(position,pp,r)
        assert actual<=length(position,pp,old)+1e-6 and actual>=best-1e-6
        gaps.append(dict(n=n,gap_m=actual-best))
    (HERE/'results').mkdir(exist_ok=True)
    result=dict(coverage_cases=rows,open_route_exact_comparisons=gaps,passed=True)
    (HERE/'results/geometry_checks.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(dict(passed=True,coverage_cases=len(rows),open_route_exact_comparisons=gaps),indent=2))

if __name__=='__main__':main()
