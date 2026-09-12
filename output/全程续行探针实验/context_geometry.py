"""Public, batched residual route proxy. No hypothetical feedback enters reality."""
import bootstrap_context
import math
import numpy as np
from geometry4 import circle,bearing_clip,clip,pair_probes
from probe_prediction import hypotheses,visibility,pair_score

def route_lengths(start,centers,others):
    """Each batch replaces the current target at index zero; compare a preserved
    open route with deterministic nearest-neighbor. Neither is an optimality bound.
    """
    m=len(centers);rest=np.asarray(others,float).reshape(-1,2)
    points=np.concatenate((centers[:,None,:],np.broadcast_to(rest,(m,len(rest),2))),axis=1)
    fixed=np.linalg.norm(points[:,0]-start,axis=1)+np.linalg.norm(np.diff(points,axis=1),axis=2).sum(axis=1)
    available=np.ones(points.shape[:2],bool);cost=np.zeros(m)
    current=np.broadcast_to(start,(m,2));rows=np.arange(m)
    for _ in range(points.shape[1]):
        next_distance=np.linalg.norm(points-current[:,None,:],axis=2)
        j=np.argmin(np.where(available,next_distance,np.inf),axis=1)
        cost+=next_distance[rows,j];current=points[rows,j];available[rows,j]=False
    return np.minimum(fixed,cost)

def route_pair_value(poly,position,anchor,probes,e,cut,hyp,others):
    g,u,w=hyp;q0,q1=probes
    v0=visibility(g,u,q0);v1=visibility(g,u,q1)
    p0=(w*v0).sum(axis=1);p1=(w*(~v0)*v1).sum(axis=1);pn=(w*(~v0)*(~v1)).sum(axis=1)
    score=0.;branches=0
    for q,prob in ((q0,p0),(q1,p1)):
        indexes=np.flatnonzero(prob>1e-14)
        if not len(indexes):continue
        centers=[]
        for i in indexes:
            a=math.degrees(math.atan2(g[i,1]-q[1],g[i,0]-q[0]))
            child=bearing_clip(poly,q,a)
            centers.append(circle(child)[0] if len(child)>=3 else g[i])
        score+=float(prob[indexes]@route_lengths(q,np.asarray(centers),others))/5
        branches+=len(indexes)
    if pn.sum()>1e-14:
        child=clip(poly,e,float(e@anchor+cut))
        if len(child)>=3:
            score+=float(pn.sum()*route_lengths(q1,np.array([circle(child)[0]]),others)[0])/5
            branches+=1
    return score,branches

def choose_context(poly,position,anchor,angle,fraction,positive,negative,others,blend):
    hyp=hypotheses(poly,positive,negative)
    if hyp is None:return None
    options=[]
    for f in (.25,.4,.55,.7):
        try:qs,e,cut,bound=pair_probes(poly,anchor,angle,f)
        except RuntimeError:continue
        for order in (qs,qs[::-1]):
            local,detail=pair_score(poly,position,order,e,cut,anchor,hyp,0.)
            tail,branches=route_pair_value(poly,position,anchor,order,e,cut,hyp,others)
            score=local+blend*(tail-detail['approach_s'])
            detail.update(route_proxy_s=tail,route_blend=blend,residual_nodes=len(others)+1,predicted_branches=branches)
            options.append((score,f,order,e,cut,bound,detail))
    return min(options,key=lambda x:x[0]) if options else None

def committed_order(order,points,search_count,goal):
    """Only substitute a still-pending search node when a search is chosen.
    Return a permutation, retaining every remaining task and all target choices.
    """
    if goal is None or not order or order[0]>=search_count:return list(order),False
    match=next((i for i in range(search_count) if np.linalg.norm(points[i]-goal)<1e-6),None)
    if match is None or match==order[0]:return list(order),False
    result=[match]+[i for i in order if i!=match]
    return result,True
