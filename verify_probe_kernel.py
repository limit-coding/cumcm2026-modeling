"""Independent exact-form branch accounting and continuous pair counterexample search."""
from pathlib import Path
import sys,json,math
import numpy as np
from shapely.geometry import Polygon,Point
ROOT=Path(__file__).resolve().parent;HERE=ROOT/'output/分支预测探针实验'
sys.path.insert(0,str(HERE))
from probe_prediction import positions,hypotheses,visibility,pair_score,choose
from geometry4 import pair_probes

def main():
    out=HERE/'results';out.mkdir(exist_ok=True)
    if (out/'kernel.json').exists():raise FileExistsError('Do not overwrite evidence')
    rng=np.random.default_rng(220009122);t=math.tan(math.radians(1))
    poly=np.array([[100,-100*t],[850,-850*t],[850,850*t],[100,100*t]])
    anchor=np.zeros(2);checks=0;silent=0;predictions=0;max_error=0.
    for j in range(1000):
        x=rng.uniform(100,850);g=np.array([x,rng.uniform(-x*t,x*t)])
        ang=rng.uniform(-math.pi,math.pi);u=np.array([math.cos(ang),math.sin(ang)])
        if u@(-g)<0:u=-u
        for f in (.25,.4,.55,.7):
            qs,e,cut,bound=pair_probes(poly,anchor,0.,f)
            for order in (qs,qs[::-1]):
                assert max(np.linalg.norm(q-g) for q in order)<=999.5
                kinds=[u@(q-g)>=-1e-10 for q in order]
                if not any(kinds):
                    silent+=1;assert e@g<=e@anchor+cut+1e-8
                checks+=1
    for p in (poly,poly[::-1],poly+np.array([313.,-521.])):
        samples=positions(p)
        assert all(Polygon(p).distance(Point(g))<1e-9 for g in samples)
        a=anchor if np.min(p[:,0])<200 else np.array([313.,-521.])
        for negatives in ([],[a+np.array([350.,80.])],[a+np.array([1200.,-10.])]):
            hyp=hypotheses(p,[a],negatives)
            if hyp is None:continue
            g,u,w=hyp;assert abs(w.sum()-1)<1e-12
            for f in (.25,.4,.55,.7):
                qs,e,cut,bound=pair_probes(p,a,0.,f)
                for order in (qs,qs[::-1]):
                    score,d=pair_score(p,a,order,e,cut,a,hyp,0.)
                    brute=0.;prob=np.zeros(3)
                    for i,point in enumerate(g):
                        for k,direction in enumerate(u):
                            signal0=float(direction@(order[0]-point))>=-1e-9
                            signal1=float(direction@(order[1]-point))>=-1e-9
                            branch=0 if signal0 else 1 if signal1 else 2
                            terminal=order[0] if signal0 else order[1]
                            prob[branch]+=w[i,k]
                            cost=np.linalg.norm(order[0]-a)/5+5
                            if not signal0:cost+=np.linalg.norm(order[1]-order[0])/5+5
                            cost+=max(0,np.linalg.norm(terminal-point)-20)/5
                            brute+=w[i,k]*cost
                    err=abs(brute-score);max_error=max(max_error,err)
                    assert err<1e-9 and np.allclose(prob,[d['first_signal'],d['second_signal'],d['both_silent']],atol=1e-12)
                    predictions+=1
    assert hypotheses(poly,[[10000.,10000.]],[]) is None
    assert hypotheses(np.zeros((4,2)),[],[]) is None
    for mode in ('legacy','order','travel','task'):
        result=choose(poly,anchor,anchor,0.,.4,[anchor],[],mode)
        assert result is not None and math.isfinite(result[0]) and result[5]<=999.5
    result=dict(valid=True,continuous_pair_checks=checks,double_silence_cases=silent,branch_score_checks=predictions,max_score_error_s=max_error,fallback_checks=2,candidate_modes=4,note='Continuous random geometry is evidence, not a universal floating-point proof; no policy runs.')
    (out/'kernel.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(result)

if __name__=='__main__':main()
