"""Independent batch/path, continuous probe certificate and commitment invariants."""
from pathlib import Path
import sys,json,itertools,math
import numpy as np
ROOT=Path(__file__).resolve().parent;HERE=ROOT/'output/全程续行探针实验'
sys.path.insert(0,str(HERE))
from context_geometry import route_lengths,committed_order,choose_context

def reference(start,points):
    def length(order):
        route=[start]+[points[i] for i in order]
        return sum(math.dist(a,b) for a,b in zip(route[:-1],route[1:]))
    nn=[];unused=set(range(len(points)));now=start
    while unused:
        j=min(unused,key=lambda i:(math.dist(now,points[i]),i));nn.append(j);unused.remove(j);now=points[j]
    return min(length(range(len(points))),length(nn)),length

def main():
    out=HERE/'results';out.mkdir(exist_ok=True)
    if (out/'kernel.json').exists():raise FileExistsError('No evidence overwrite')
    rng=np.random.default_rng(230009122);checks=0;optimal=0;max_error=0.
    for n in range(1,21):
        for _ in range(6):
            start=rng.uniform(-1800,1800,2);centers=rng.uniform(-1800,1800,(12,2));others=rng.uniform(-1800,1800,(n-1,2))
            values=route_lengths(start,centers,others)
            for c,value in zip(centers,values):
                points=np.vstack((c,others));expected,length=reference(start,points)
                err=abs(expected-value);max_error=max(max_error,err);assert err<1e-8
                if n<=5:
                    best=min(length(order) for order in itertools.permutations(range(n)))
                    assert value>=best-1e-8;optimal+=1
                checks+=1
    commit_checks=0
    for n in range(1,25):
        pts=rng.normal(size=(n,2));order=list(rng.permutation(n))
        for ns in range(n+1):
            for goal in (None,pts[0],np.array([99999.,99999.])):
                result,changed=committed_order(order,pts,ns,goal)
                assert sorted(result)==list(range(n))
                if ns==0 or order[0]>=ns or goal is None or np.linalg.norm(goal-pts[0])>1e-6:assert result==order and not changed
                elif ns>0:assert result[0]==0
                commit_checks+=1
    t=math.tan(math.radians(1));poly=np.array([[100,-100*t],[850,-850*t],[850,850*t],[100,100*t]])
    anchor=np.zeros(2);fixtures=0
    for j in range(12):
        others=rng.uniform(-1800,1800,(j,2));before=poly.copy();before_other=others.copy()
        for blend in (.25,.5,1.):
            selected=choose_context(poly,anchor,anchor,0.,.4,[anchor],[],others,blend)
            assert selected is not None and np.isfinite(selected[0]) and selected[5]<=999.5
            assert np.array_equal(poly,before) and np.array_equal(others,before_other)
            qs,e,cut=selected[2:5]
            for _ in range(50):
                x=rng.uniform(100,850);g=np.array([x,rng.uniform(-x*t,x*t)]);theta=rng.uniform(-np.pi,np.pi);u=np.array([math.cos(theta),math.sin(theta)])
                if u@(-g)<0:u=-u
                if all(u@(q-g)<-1e-10 for q in qs):assert e@g<=cut+1e-8
            fixtures+=1
    result=dict(valid=True,path_comparisons=checks,brute_optimal_checks=optimal,max_path_error_m=max_error,commitment_checks=commit_checks,candidate_fixtures=fixtures,continuous_true_state_checks=fixtures*50,inputs_unmutated=True,note='Route heuristic independently checked; no optimality or full-task no-regression theorem claimed.')
    (out/'kernel.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(result)

if __name__=='__main__':main()
