"""Costed opportunities at probe endpoints; finite hypotheses only rank actions."""
import math
import numpy as np
from geometry4 import circle,bearing_clip,pair_probes
from probe_prediction import hypotheses,pair_score


def visibility_probability(hyp,positive,negative,q):
    if hyp is None:return .5
    g,u,w=hyp
    lo=np.full(len(g),1000.);hi=np.full(w.shape,1500.)
    for p in positive:lo=np.maximum(lo,np.linalg.norm(np.asarray(p)-g,axis=1))
    for p in negative:
        d=np.asarray(p)-g;front=d@u.T>=-1e-9
        hi=np.where(front,np.minimum(hi,np.linalg.norm(d,axis=1)[:,None]),hi)
    d=np.asarray(q)-g;front=d@u.T>=-1e-9;distance=np.linalg.norm(d,axis=1)[:,None]
    width=hi-lo[:,None]
    tail=np.clip((hi-np.maximum(lo[:,None],distance))/np.maximum(width,1e-9),0.,1.)
    tail=np.where(width<=1e-9,distance<=lo[:,None]+1e-9,tail)
    return float(np.clip(np.sum(w*front*tail),0.,1.))


def endpoint_value(q,others):
    gain=0.;eligible=0;detail=[]
    for ch,poly,c,r,hist,pos,neg,hyp in others:
        if r<30 or np.linalg.norm(c-q)<30 or np.max(np.linalg.norm(poly-q,axis=1))>1499:continue
        if any(np.linalg.norm(q-p)<.01 for p in hist):continue
        angle=math.degrees(math.atan2(c[1]-q[1],c[0]-q[0]))
        rr=circle(bearing_clip(poly,q,angle))[1]
        if not (rr<.5*r and r-rr>35):continue
        p=visibility_probability(hyp,pos,neg,q)
        # Radius reduction is a seconds-valued heuristic, not actual travel saved.
        value=p*2*(r-rr)/5-6.
        gain+=value;eligible+=1
        detail.append(dict(channel=ch,signal_probability=p,radius_before_m=r,center_radius_after_m=rr,net_proxy_s=value))
    return float(gain),eligible,detail


def choose_cross(poly,position,anchor,angle,fraction,positive,negative,others,weight):
    hyp=hypotheses(poly,positive,negative)
    if hyp is None:return None
    options=[];cache={}
    original,_,_,_=pair_probes(poly,anchor,angle,fraction)
    original.sort(key=lambda q:np.linalg.norm(q-position))
    for f in (.25,.4,.55,.7):
        try:qs,e,cut,bound=pair_probes(poly,anchor,angle,f)
        except RuntimeError:continue
        for q in qs:
            key=tuple(q)
            if key not in cache:cache[key]=endpoint_value(q,others)
        for order in (qs,qs[::-1]):
            local,d=pair_score(poly,position,order,e,cut,anchor,hyp,0.)
            v0,n0,d0=cache[tuple(order[0])];v1,n1,d1=cache[tuple(order[1])]
            p=d['first_signal'];credit=p*v0+(1-p)*v1
            d.update(shared_proxy_s=credit,shared_first_s=v0,shared_second_s=v1,
                     shared_first_channels=n0,shared_second_channels=n1,shared_weight=weight,
                     shared_first_detail=d0,shared_second_detail=d1,
                     differs_default_endpoint=bool(np.linalg.norm(order[0]-original[0])>1e-6),
                     equal_distance_pair=bool(abs(np.linalg.norm(order[0]-position)-np.linalg.norm(order[1]-position))<1e-6))
            options.append((local-weight*credit,f,order,e,cut,bound,d))
    return min(options,key=lambda x:x[0]) if options else None
