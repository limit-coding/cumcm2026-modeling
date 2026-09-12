"""Public-bearing residual hypotheses affect ranking, never safe region updates."""
import bootstrap_history
import math
import numpy as np
from transfer_policy import Hybrid,Sensing
from reference_b import samples,overhead
from geometry3 import circle,bearing_clip

BASELINE='baseline'
VARIANTS=(BASELINE,)+tuple(f'{kind}_{weight}' for kind in ('constant','local') for weight in (25,50,100))

def error_nodes(history,g,q,kind):
    residuals=[];positions=[]
    for p,angle in history[-8:]:
        delta=g-p
        if np.linalg.norm(delta)<=5.:continue
        residual=(angle-math.degrees(math.atan2(delta[1],delta[0]))+180.)%360.-180.
        residuals.append(float(np.clip(residual,-1.,1.)));positions.append(p)
    if not residuals:return (-1.,0.,1.)
    if kind=='constant':bias=float(np.median(residuals))
    elif kind=='local':
        weights=1./np.maximum(50.,np.linalg.norm(np.asarray(positions)-q,axis=1))**2
        bias=float(np.dot(weights,residuals)/weights.sum())
    else:raise ValueError(kind)
    return tuple(float(np.clip(bias+e,-1.,1.)) for e in (-.5,0.,.5))

def conditional_predict(poly,q,history,kind,risk=.25):
    """Finite quadrature of legal ±1° responses, with original quantization and MEC.
    Returns expected residual cost from q, expected overhead after visiting child
    center, capped radius-information gain, predicted ready frequency and mean r.
    """
    c,r=circle(poly);future=[];remaining=[];gains=[];radii=[];ready=[]
    for g in samples(poly):
        delta=g-q
        for err in error_nodes(history,g,q,kind):
            if np.linalg.norm(delta)<=5.:
                future.append(5.);remaining.append(0.);gains.append(math.log(max(r,19.8)/19.8));radii.append(5.);ready.append(1.);continue
            angle=round((math.degrees(math.atan2(delta[1],delta[0]))+err)%360,2)%360
            child=bearing_clip(poly,q,angle)
            if len(child)<3: # degenerate numerical branch: do not claim free information
                future.append(1e5);remaining.append(1e5);gains.append(0.);radii.append(r);ready.append(0.);continue
            cc,rr=circle(child);extra=overhead(child)
            future.append(max(0.,np.linalg.norm(cc-q)-max(0.,19.8-rr))/5.+5.+extra)
            remaining.append(extra);gains.append(max(0.,math.log(max(r,19.8)/max(rr,19.8))));radii.append(rr);ready.append(float(rr<=19.8))
    mix=lambda a:float((1-risk)*np.mean(a)+risk*max(a))
    return dict(future=mix(future),overhead=mix(remaining),gain=float(np.mean(gains)),ready=float(np.mean(ready)),radius=float(np.mean(radii)))


class HistorySensing(Sensing):
    def prediction(self,ch,q):
        raw=super().prediction(ch,q);history=self.host.histories.get(ch,[])
        if not history:return raw
        p=self.known[ch];key=(ch,id(p),tuple(q),len(history))
        if key not in self.host.history_cache:
            pred=conditional_predict(p,q,history,self.host.history_kind,self.options.risk_weight)
            self.host.history_cache[key]=pred
            self.host.history_stats['conditional_predictions']+=1
        pred=self.host.history_cache[key];w=self.host.history_weight
        result={k:(1-w)*raw[k]+w*pred[k] for k in raw}
        self.host.history_stats['valuations']+=1
        self.host.history_stats['abs_future_change_s']+=abs(result['future']-raw['future'])
        return result

class History3(Hybrid):
    def __init__(self,*args,research_variant=BASELINE,**kwargs):
        if research_variant not in VARIANTS:raise ValueError(research_variant)
        self.histories={};self.history_cache={};self.history_variant=research_variant
        self.history_stats=dict(public_bearings=0,conditional_predictions=0,valuations=0,abs_future_change_s=0.)
        super().__init__(*args,research_variant='bounded',**kwargs)
        if research_variant!=BASELINE:
            self.history_kind,weight=research_variant.split('_');self.history_weight=int(weight)/100.
            self.sense=HistorySensing(self,self.sense.options)
    def call(self,path,p=None,ch=None):
        result=super().call(path,p,ch)
        if path=='/measure' and result.get('measure_result')=='direction':
            self.histories.setdefault(ch,[]).append((np.array(p,float).copy(),float(result['svd_deg'])))
            self.history_stats['public_bearings']+=1
        return result
    def measure(self,ch,q):
        result=super().measure(ch,q);self.history_cache.clear();return result
    def run(self):
        r=super().run();r.update(history_variant=self.history_variant,history_stats=self.history_stats)
        return r
