"""Public-state quadrature for ranking only; never a feasibility contractor."""
import bootstrap_probe
import math
import numpy as np
from geometry4 import bearing_clip,clip,circle,pair_probes

def positions(poly,count=24):
    c=poly.mean(axis=0);a=poly-c;b=np.roll(poly,-1,axis=0)-c
    areas=np.abs(a[:,0]*b[:,1]-a[:,1]*b[:,0])/2
    if not np.isfinite(areas).all() or areas.sum()<=1e-12:return None
    cumulative=np.cumsum(areas)/areas.sum();j=np.arange(count)
    idx=np.searchsorted(cumulative,(j+.5)/count)
    s=np.sqrt(((j+.5)*.6180339887498949)%1)
    t=((j+.5)*.4142135623730951)%1
    return c+s[:,None]*((1-t[:,None])*a[idx]+t[:,None]*b[idx])

def hypotheses(poly,positive,negative):
    """24 area-stratified positions x (64 headings + omni); bounded radius nuisance.

    Weights are a design prior, not calibrated probabilities. No state is removed
    from the controller by this quadrature, including when no sample survives.
    """
    g=positions(poly)
    if g is None:return None
    angles=(np.arange(64)+.5)*2*np.pi/64
    u=np.vstack((np.column_stack((np.cos(angles),np.sin(angles))),[0.,0.]))
    allowed=np.ones((len(g),len(u)),bool);lo=np.full(len(g),1000.)
    hi=np.full(allowed.shape,1500.)
    for p in positive:
        d=np.asarray(p)-g;lo=np.maximum(lo,np.linalg.norm(d,axis=1))
        allowed &= d@u.T>=-1e-9
    for p in negative:
        d=np.asarray(p)-g;front=d@u.T>=-1e-9
        hi=np.where(front,np.minimum(hi,np.linalg.norm(d,axis=1)[:,None]),hi)
    allowed &= hi>=lo[:,None]
    prior=np.r_[np.full(64,.5/64),.5]
    w=allowed*np.maximum(1e-9,hi-lo[:,None])/500*prior[None,:]
    if not np.isfinite(w).all() or w.sum()<=0:return None
    w/=w.sum()
    return g,u,w

def visibility(g,u,q):
    return (np.asarray(q)-g)@u.T>=-1e-9

def pair_score(poly,position,probes,e,cut,anchor,hyp,weight):
    g,u,w=hyp;q0,q1=probes
    v0=visibility(g,u,q0);v1=visibility(g,u,q1)
    p0=(w*v0).sum(axis=1);p1=(w*(~v0)*v1).sum(axis=1)
    pn=(w*(~v0)*(~v1)).sum(axis=1)
    travel=float(np.linalg.norm(q0-position)/5+(p1.sum()+pn.sum())*(np.linalg.norm(q1-q0)/5+5)+5)
    residual=float(p0@np.maximum(0,np.linalg.norm(g-q0,axis=1)-20)+(p1+pn)@np.maximum(0,np.linalg.norm(g-q1,axis=1)-20))/5
    future=0.
    if weight:
        for q,prob in ((q0,p0),(q1,p1)):
            for x,p in zip(g,prob):
                if p<=1e-14:continue
                angle=math.degrees(math.atan2(x[1]-q[1],x[0]-q[0]))
                projected=bearing_clip(poly,q,angle)
                radius=.5*float(np.linalg.norm(np.ptp(projected,axis=0))) if len(projected) else 0.
                future+=p*max(0,radius-20)*2/5
        neg=clip(poly,e,float(e@anchor+cut))
        radius=.5*float(np.linalg.norm(np.ptp(neg,axis=0))) if len(neg) else 0.
        future+=pn.sum()*max(0,radius-20)*2/5
    return travel+residual+weight*future,dict(first_signal=float(p0.sum()),second_signal=float(p1.sum()),both_silent=float(pn.sum()),travel_s=travel,approach_s=residual,future_proxy_s=future)

def choose(poly,position,anchor,angle,fraction,positive,negative,mode):
    if mode=='legacy':
        c,_=circle(poly);options=[]
        for f in (.25,.4,.55,.7):
            try:qs,e,cut,bound=pair_probes(poly,anchor,angle,f)
            except RuntimeError:continue
            qs.sort(key=lambda q:np.linalg.norm(q-position))
            pos=[circle(bearing_clip(poly,q,math.degrees(math.atan2(c[1]-q[1],c[0]-q[0]))))[1] for q in qs]
            neg=clip(poly,e,float(e@anchor+cut));tail=circle(neg)[1] if len(neg)>=3 else 0.
            score=np.linalg.norm(qs[0]-position)+.35*np.linalg.norm(qs[1]-qs[0])+.7*max(max(pos),tail)
            options.append((score,f,qs,e,cut,bound,dict(legacy=True)))
    else:
        hyp=hypotheses(poly,positive,negative)
        if hyp is None:return None
        options=[]
        for f in ((fraction,) if mode=='order' else (.25,.4,.55,.7)):
            try:qs,e,cut,bound=pair_probes(poly,anchor,angle,f)
            except RuntimeError:continue
            for order in (qs,qs[::-1]):
                score,detail=pair_score(poly,position,order,e,cut,anchor,hyp,1. if mode=='task' else 0.)
                options.append((score,f,order,e,cut,bound,detail))
    return min(options,key=lambda o:o[0]) if options else None
