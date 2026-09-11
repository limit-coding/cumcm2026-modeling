"""Transplant observation-only sensing into the local guarded coverage scheduler."""
import bootstrap_transfer
from dataclasses import replace
import numpy as np
from controller import Controller
from guarded_policy import GuardedFusion
from group_policy import GroupPolicy
from geometry3 import circle,clear_point,next_measure
from reference_b import PolicyB,Options,sensor_candidates

VARIANTS=tuple(f'h{d}{j}{i}' for d in range(2) for j in range(2) for i in range(2))+('finish01','bounded','ref01','ref41')

class Ref01(Controller):
    def __init__(self,*args,research_variant=None,**kwargs):super().__init__(*args,**kwargs)

class Ref41(PolicyB):
    def __init__(self,*args,research_variant=None,**kwargs):
        super().__init__(*args,options=Options(lambda_info=0.),**kwargs)

class Sensing(PolicyB):
    """Borrow B's scoring/bundles; all physical actions use the host controller.

    This adapter owns only prediction cache, observations' visit metadata and
    counters. Position/polygons/channel come from its observation-only host.
    It never runs PolicyB.run/localize, or maintains a second robot state.
    """
    def __init__(self,host,options):
        self.host=host;self.options=options;self._cache={};self._visited={};self._poor={}
        self.stats=dict(information_waypoints=0,joint_measurements=0,extra_measurements=0,dynamic_actions=0,center_fallbacks=0,candidates=0)
    def __getattr__(self,name):return getattr(self.host,name)
    def measure(self,ch,q):return self.host.measure(ch,q)

class Hybrid(GuardedFusion):
    def __init__(self,*args,research_variant='h000',**kwargs):
        super().__init__(*args,variant='all',**kwargs)
        self.transfer_variant=research_variant
        if research_variant.startswith('h'):self.dynamic,self.joint,self.info=map(int,research_variant[1:])
        else:self.dynamic=self.joint=self.info=int(research_variant=='bounded')
        options=Options(lambda_info=0.,dynamic_placement=bool(self.dynamic),information_waypoints=bool(self.info))
        if research_variant=='bounded':options=replace(options,max_detour_m=30.,max_insertions=1)
        self.sense=Sensing(self,options)
    def measure(self,ch,q):
        result=super().measure(ch,q)
        # Also invalidate after host-originated scan and shared measurements.
        self.sense._cache.clear()
        return result
    def share(self,q,exclude=None):
        if not self.joint:return super().share(q,exclude)
        # Primary has already executed; price from the actual current channel.
        channels,net,details=self.sense.extra_bundle(q)
        channels=[ch for ch in channels if ch!=exclude]
        self.log(dict(event='transferred_share',point=q.tolist(),channels=channels,estimated_net_s=net))
        self.sense.execute_bundle(q,channels)
    def choose_plan(self,points,search_cells):
        result=super().choose_plan(points,search_cells)
        if self.info:
            order,coords,_=result;goal=coords[order[0]]
            # Complete the selected macro-action after bounded sensing insertions.
            # Only known sources are measured; the scan coverage certificate holds.
            for _ in range(self.sense.options.max_insertions):
                if not self.sense.information_step(goal):break
        return result
    def localize(self,ch):
        if self.transfer_variant=='finish01':return GroupPolicy.localize(self,ch)
        if not (self.dynamic or self.joint):return super().localize(ch)
        if ch not in self.known:return
        step=self.local_steps.get(ch,0)
        if step>=18:raise RuntimeError('Per-channel localization step cap')
        p=self.known[ch];c,r=circle(p);q=clear_point(p,self.position)
        old=self.phase;self.phase='localize'
        try:
            if q is not None:self.clear(ch,q);return
            fallback=self.poor.get(ch,0) or self.sense._poor.get(ch,0) or step>=3
            legacy=next_measure(p,self.position,'center' if fallback else self.config.local,self.config.lateral)
            q=legacy;channels=[]
            if not fallback:
                candidates=[legacy]
                if self.dynamic:candidates+=sensor_candidates(p,self.position)
                ranked=[]
                for point in candidates:
                    if np.max(np.linalg.norm(p-point,axis=1))>999.5:continue
                    extras,net,_=self.sense.extra_bundle(point,exclude=ch) if self.joint else ([],0.,[])
                    prediction=self.sense.prediction(ch,point) if self.dynamic else dict(future=0.)
                    score=float(np.linalg.norm(point-self.position))/5.+5.+float(ch!=self.channel)+prediction['future']+net
                    ranked.append((score,point,extras))
                self.sense.stats['candidates']+=len(ranked)
                if ranked:
                    _,q,channels=min(ranked,key=lambda x:x[0])
                    self.sense.stats['dynamic_actions']+=int(self.dynamic)
            else:self.sense.stats['center_fallbacks']+=1
            self.log(dict(event='transferred_local_step',channel=ch,point=q.tolist(),radius_m=r,channels=[ch]+channels,fallback=bool(fallback)))
            self.sense.execute_bundle(q,channels,primary=ch)
            self.local_steps[ch]=step+1
            if ch in self.known:self.poor[ch]=self.poor.get(ch,0)+int(circle(self.known[ch])[1]>.8*r)
            if self.config.share_measurements:self.share(q,exclude=ch)
        finally:self.phase=old
    def run(self):
        r=super().run();r.update(transfer_variant=self.transfer_variant,mechanisms=self.sense.stats)
        return r

def policy_class(variant):
    if variant=='ref01':return Ref01
    if variant=='ref41':return Ref41
    if variant in VARIANTS:return Hybrid
    raise ValueError(variant)
