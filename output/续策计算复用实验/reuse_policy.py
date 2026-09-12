"""Exact per-controller computation reuse; actual policy and geometry unchanged."""
import bootstrap_reuse
from collections import OrderedDict
import numpy as np
from continuation_policy import Continuation3, ContinuationSensing, continuation, feedback
from transfer_policy import Sensing
from reference_b import samples, overhead
from geometry3 import circle

VARIANTS=('original','lazy','memo','both','bounded')

class ReuseSensing(ContinuationSensing):
    def __init__(self,host,options,lazy,memo):
        super().__init__(host,options)
        self.lazy=lazy;self.memo=memo;self.bundle_scope=False
        self.memo_cache=OrderedDict()
        self.reuse_stats=dict(primary_skips=0,cache_hits=0,cache_misses=0,cache_evictions=0,peak_entries=0)

    def extra_bundle(self,*args,**kwargs):
        previous=self.bundle_scope;self.bundle_scope=True
        try:return super().extra_bundle(*args,**kwargs)
        finally:self.bundle_scope=previous

    def rollout(self,poly,start,next_point,latent,error,depth):
        if not self.memo:return continuation(poly,start,next_point,latent,error,depth)
        def arr(a):return None if a is None else (a.dtype.str,a.shape,a.tobytes())
        key=(arr(poly),arr(start),arr(next_point),arr(latent),float(error).hex(),depth)
        if key in self.memo_cache:
            self.reuse_stats['cache_hits']+=1
            self.memo_cache.move_to_end(key)
            return self.memo_cache[key]
        self.reuse_stats['cache_misses']+=1
        result=continuation(poly,start,next_point,latent,error,depth)
        self.memo_cache[key]=result
        if len(self.memo_cache)>2048:
            self.memo_cache.popitem(last=False);self.reuse_stats['cache_evictions']+=1
        self.reuse_stats['peak_entries']=max(self.reuse_stats['peak_entries'],len(self.memo_cache))
        return result

    def prediction(self,ch,q):
        if self.lazy and not self.bundle_scope:
            self.reuse_stats["primary_skips"]+=1
            return Sensing.prediction(self,ch,q)
        raw=Sensing.prediction(self,ch,q)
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
                    before=self.rollout(p,prev,nxt,g,error,self.host.depth)
                    child=feedback(p,q,g,error)
                    if child is None:
                        # The current optional measurement clears at q. Future
                        # source visit disappears, leaving only prev->next.
                        after=5.+(0. if nxt is None else float(np.linalg.norm(prev-nxt))/5.)
                        near+=1
                    else:after=self.rollout(child,prev,nxt,g,error,self.host.depth)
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

class Reuse3(Continuation3):
    def __init__(self,*args,research_variant='original',**kwargs):
        if research_variant not in VARIANTS:raise ValueError(research_variant)
        super().__init__(*args,research_variant='baseline' if research_variant=='bounded' else 'd2_50',**kwargs)
        self.reuse_variant=research_variant
        if research_variant in ('lazy','memo','both'):
            self.sense=ReuseSensing(self,self.sense.options,research_variant in ('lazy','both'),research_variant in ('memo','both'))
    def measure(self,ch,q):
        result=super().measure(ch,q)
        if isinstance(self.sense,ReuseSensing):self.sense.memo_cache.clear()
        return result
    def run(self):
        result=super().run()
        result['reuse_variant']=self.reuse_variant
        result['reuse_stats']=self.sense.reuse_stats.copy() if isinstance(self.sense,ReuseSensing) else {}
        return result
