"""Independent radius integration, expected endpoint cost and continuous probes."""
from pathlib import Path
import sys,json,math
import numpy as np
ROOT=Path(__file__).resolve().parent;HERE=ROOT/'output/跨频道探针实验'
sys.path.insert(0,str(HERE))
import bootstrap_cross
from cross_prediction import visibility_probability,endpoint_value,choose_cross
from probe_prediction import hypotheses,choose,pair_score
from geometry4 import circle,pair_probes

def scalar_probability(hyp,positive,negative,q):
    g,u,w=hyp;total=0.
    for i,point in enumerate(g):
        lower=max([1000.]+[math.dist(point,p) for p in positive])
        for k,direction in enumerate(u):
            if not w[i,k]:continue
            upper=min([1500.]+[math.dist(point,p) for p in negative if np.dot(direction,np.asarray(p)-point)>=-1e-9])
            if np.dot(direction,np.asarray(q)-point)<-1e-9:continue
            distance=math.dist(point,q)
            probability=(float(distance<=lower+1e-9) if upper-lower<=1e-9 else max(0.,upper-max(lower,distance))/(upper-lower))
            total+=w[i,k]*probability
    return total

def main():
    out=HERE/'results';out.mkdir(exist_ok=True)
    if (out/'kernel.json').exists():raise FileExistsError('Existing kernel evidence')
    rng=np.random.default_rng(240009122);t=math.tan(math.radians(1))
    poly=np.array([[100,-100*t],[850,-850*t],[850,850*t],[100,100*t]])
    a=np.zeros(2);probchecks=0;maxprob=0.;scorechecks=0;maxscore=0.;continuous=0;identities=0
    for neg in ([],[np.array([400.,120.])],[np.array([1100.,-100.])]):
        hyp=hypotheses(poly,[a],neg)
        assert hyp is not None
        for q in rng.uniform(-1800,1800,(40,2)):
            one=visibility_probability(hyp,[a],neg,q);two=scalar_probability(hyp,[a],neg,q)
            maxprob=max(maxprob,abs(one-two));assert abs(one-two)<1e-11;probchecks+=1
    # Hand-calculated radius survival, directional back side, and omni behavior.
    h=(np.array([[0.,0.]]),np.array([[1.,0.],[0.,0.]]),np.array([[.4,.6]]))
    assert abs(visibility_probability(h,[],[],[1250.,0.])-.5)<1e-12
    assert abs(visibility_probability(h,[],[],[-1250.,0.])-.3)<1e-12
    assert visibility_probability(None,[],[],a)==.5
    for j in range(24):
        position=rng.uniform(-200,200,2);hyp=hypotheses(poly,[a],[]);others=[]
        for ch,offset in enumerate((np.array([0.,80.]),np.array([0.,-120.]),np.array([350.,70.])),1):
            pp=poly+offset;c,r=circle(pp);pos=[offset];others.append((ch,pp,c,r,[],pos,[],hypotheses(pp,pos,[])))
        frozen=poly.copy();snapshot=[x[1].copy() for x in others]
        z=choose_cross(poly,position,a,0.,.4,[a],[],others,0.)
        old=choose(poly,position,a,0.,.4,[a],[],'travel')
        assert abs(z[0]-old[0])<1e-10 and all(np.array_equal(q,p) for q,p in zip(z[2],old[2]));identities+=1
        for weight in (.25,.5,1.):
            chosen=choose_cross(poly,position,a,0.,.4,[a],[],others,weight)
            qs,e,cut,bound=chosen[2:6];g,u,w=hyp
            v0=endpoint_value(qs[0],others)[0];v1=endpoint_value(qs[1],others)[0]
            brute=0.
            for i,point in enumerate(g):
                for k,direction in enumerate(u):
                    signal=float(direction@(qs[0]-point))>=-1e-9
                    end=qs[0] if signal else qs[1]
                    cost=math.dist(position,qs[0])/5+5
                    if not signal:cost+=math.dist(qs[0],qs[1])/5+5
                    cost+=max(0.,math.dist(point,end)-20)/5
                    brute+=w[i,k]*(cost-weight*(v0 if signal else v1))
            maxscore=max(maxscore,abs(chosen[0]-brute));assert abs(chosen[0]-brute)<1e-9;scorechecks+=1
            for k in range(50):
                x=rng.uniform(100,850);truth=np.array([x,rng.uniform(-x*t,x*t)])
                theta=rng.uniform(-math.pi,math.pi);u0=np.array([math.cos(theta),math.sin(theta)])
                if u0@(-truth)<0:u0=-u0
                assert all(math.dist(truth,q)<=999.5 for q in qs)
                if all(u0@(q-truth)<0 for q in qs):assert e@truth<=e@a+cut+1e-8
                continuous+=1
        assert np.array_equal(poly,frozen) and all(np.array_equal(o[1],p) for o,p in zip(others,snapshot))
    result=dict(valid=True,radius_probability_checks=probchecks,analytic_boundary_checks=3,max_probability_error=maxprob,
        zero_weight_identity_checks=identities,branch_cost_checks=scorechecks,max_score_error_s=maxscore,continuous_true_state_checks=continuous,
        inputs_unmutated=True,note='Finite model integration and public geometry only; not calibration or policy optimality.')
    (out/'kernel.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(result)

if __name__=='__main__':main()
