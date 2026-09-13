"""Q4 migration retains directional certificates and certified paired probes."""
import bootstrap_research
import math
import numpy as np
import controller4
from controller4 import Controller
from geometry4 import circle,clear_point,pair_probes,clip,optical_grid
from improvements import closest_clear

VARIANTS=('q4_original','q4_count','q4_step','q4_prune','q4_combo','q4_action')

class Research4(Controller):
    def __init__(self,*args,research_variant='q4_combo',**kwargs):
        super().__init__(*args,**kwargs)
        self.research_variant=research_variant
        self.count_bound=research_variant in ('q4_count','q4_combo','q4_action')
        self.steps=research_variant in ('q4_step','q4_combo','q4_action')
        self.action_proxy=research_variant=='q4_action'
        self.local_steps={}
        if research_variant in ('q4_prune','q4_combo','q4_action'):self.config.prune=True

    def measure(self,ch,q):
        result=super().measure(ch,q)
        if self.count_bound and len(self.known)+len(self.cleared)==16:
            self.unknown.clear()
        return result

    def localize(self,ch):
        if not self.steps:return super().localize(ch)
        if ch not in self.known:return
        step=self.local_steps.get(ch,0);self.local_steps[ch]=step+1
        poly=self.known[ch];c,r=circle(poly)
        q=closest_clear(poly,self.position)
        if q is not None:self.clear(ch,q);return
        if step>=12:
            self.optical_fallbacks+=1
            for q in optical_grid(poly,self.position,bearing=self.anchors[ch][1]):
                if self.clear(ch,q,False):return
            raise RuntimeError('Finite optical coverage failed')
        if r<=self.config.optical_threshold and not any(np.linalg.norm(c-p)<.01 for p in self.optical_attempts.get(ch,[])):
            self.clear(ch,c,False)
            return
        anchor,angle=self.anchors[ch]
        probes,e,cut,bound=pair_probes(poly,anchor,angle,self.config.fraction)
        probes.sort(key=lambda p:np.linalg.norm(p-self.position))
        kinds=[]
        # Keep the pair atomic: a single directional silence cannot cut distance.
        for q in probes:
            kind=self.measure(ch,q);kinds.append(kind)
            if kind!='no_signal':break
        if kinds==['no_signal','no_signal']:
            self.known[ch]=clip(poly,e,float(e@anchor+cut))
            if not len(self.known[ch]):raise RuntimeError('Empty paired-silence set')
            self.pair_negative_cuts+=1
        self.log(dict(event='local',channel=ch,step=step,paired_cut=kinds==['no_signal','no_signal'],
                      radius_before_m=r,probe_radius_bound_m=float(bound),results=kinds))
        if self.config.share:self.share(self.position.copy(),exclude=ch)

    def run(self):
        original=controller4.route_multistart
        def action_route(position,points,starts=6):
            proxies=np.asarray(points).copy()
            # The original run appends known targets after pending search points.
            channels=sorted(self.known)
            offset=len(points)-len(channels)
            for j,ch in enumerate(channels):
                p=self.known[ch];q=closest_clear(p,position);c,r=circle(p)
                if q is None:
                    if r<=self.config.optical_threshold:q=c
                    else:
                        anchor,angle=self.anchors[ch]
                        probes,_,_,_=pair_probes(p,anchor,angle,self.config.fraction)
                        q=min(probes,key=lambda q:np.linalg.norm(q-position))
                proxies[offset+j]=q
            return original(position,list(proxies),starts)
        if self.action_proxy:controller4.route_multistart=action_route
        try:r=super().run()
        finally:controller4.route_multistart=original
        r.update(research_variant=self.research_variant,max_local_steps=max(self.local_steps.values(),default=0))
        return r
