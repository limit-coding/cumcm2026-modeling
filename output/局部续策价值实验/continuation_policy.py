"""Truncated observation-feedback local continuation, never oracle control."""
import bootstrap_continuation
import math
import numpy as np
from routevalue_policy import RouteValue3
from transfer_policy import Sensing
from reference_b import samples,overhead
from geometry3 import circle,bearing_clip,clear_point

BASELINE='baseline'
VARIANTS=(BASELINE,)+tuple(f'd{depth}_{weight}' for depth in (1,2) for weight in (25,50,100))

def feedback(poly,point,latent,error):
    """Hypothetical response only. Latent is never passed to action selection."""
    delta=latent-point
    if np.linalg.norm(delta)<=5.:return None
    angle=round((math.degrees(math.atan2(delta[1],delta[0]))+error)%360,2)%360
    return bearing_clip(poly,point,angle)

def action(poly,position):
    target=clear_point(poly,position)
    return ('clear',target) if target is not None else ('measure',circle(poly)[0])

def continuation(poly,start,next_point,latent,error,depth):
    """Center-measure base policy, up to depth observations plus safe clearing.

    At cutoff, the existing center overhead estimates the unresolved tail; this
    is not a guarantee or full execution of the released multi-target policy.
    """
    cost=0.;position=start.copy();p=poly
    def tail(q):return 0. if next_point is None else float(np.linalg.norm(q-next_point))/5.
    for step in range(depth+1):
        if len(p)<3:return 1e5
        kind,q=action(p,position)
        if kind=='clear':return cost+float(np.linalg.norm(q-position))/5.+5.+tail(q)
        if step==depth:
            return cost+float(np.linalg.norm(q-position))/5.+5.+overhead(p)+tail(q)
        if np.max(np.linalg.norm(p-q,axis=1))>999.5:return 1e5
        cost+=float(np.linalg.norm(q-position))/5.+5.;position=q
        p=feedback(p,q,latent,error)
        if p is None:return cost+5.+tail(q)
    raise AssertionError('unreachable')

class ContinuationSensing(Sensing):
    def prediction(self,ch,q):
        raw=super().prediction(ch,q)
        route=[];index=None
        for target,point in self.host.route_context:
            if target is not None:
                if target not in self.known:continue
                point=circle(self.known[target])[0]
                if target==ch:index=len(route);continue
            route.append(point)
        if index is None:return raw
        prev=q if index==0 else route[index-1]
        nxt=route[index] if index<len(route) else None
        p=self.known[ch]
        key=(ch,id(p),tuple(q),tuple(prev),None if nxt is None else tuple(nxt))
        if key not in self.host.branch_cache:
            differences=[];near=0
            for g in samples(p):
                for error in (-1.,0.,1.):
                    before=continuation(p,prev,nxt,g,error,self.host.depth)
                    child=feedback(p,q,g,error)
                    if child is None:
                        # The current optional measurement clears at q. Future
                        # source visit disappears, leaving only prev->next.
                        after=5.+(0. if nxt is None else float(np.linalg.norm(prev-nxt))/5.)
                        near+=1
                    else:after=continuation(child,prev,nxt,g,error,self.host.depth)
                    differences.append(before-after)
            risk=self.options.risk_weight
            gain=(1-risk)*float(np.mean(differences))+risk*min(differences)
            self.host.branch_cache[key]=(gain,near)
            self.host.continuation_stats['branch_pairs']+=len(differences)
            self.host.continuation_stats['near_deleted']+=near
        gain,near=self.host.branch_cache[key]
        legacy=overhead(p)-raw['overhead']
        combined=(1-self.host.blend)*legacy+self.host.blend*gain
        self.host.continuation_stats['valuations']+=1
        return dict(raw,overhead=overhead(p)-combined,continuation_gain_s=gain,
                    legacy_gain_s=legacy,near_deleted_branches=near)

class Continuation3(RouteValue3):
    def __init__(self,*args,research_variant=BASELINE,**kwargs):
        if research_variant not in VARIANTS:raise ValueError(research_variant)
        super().__init__(*args,research_variant=BASELINE if research_variant==BASELINE else 'fixed_25',**kwargs)
        self.route_variant=research_variant
        self.continuation_stats=dict(valuations=0,branch_pairs=0,near_deleted=0)
        if research_variant!=BASELINE:
            depth,blend=research_variant.split('_');self.depth=int(depth[1:]);self.blend=int(blend)/100.
            self.sense=ContinuationSensing(self,self.sense.options)
    def run(self):
        result=super().run()
        result.update(continuation_stats=self.continuation_stats)
        return result
