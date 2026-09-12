"""Cost-aware rolling planning built on the frozen guarded fusion controller."""
import bootstrap_research
import numpy as np
from guarded_policy import GuardedFusion
from geometry3 import circle, clear_point, next_measure, bearing_clip, route_order
from improvements import closest_clear
from geometry4 import route_multistart
from routing_fusion import plan, length

VARIANTS=('guarded_all','action','selective','action_selective','action_route','scan_low')

class Research3(GuardedFusion):
    def __init__(self,*args,research_variant='action',**kwargs):
        super().__init__(*args,variant='all',**kwargs)
        self.research_variant=research_variant
        self.action_proxy=research_variant.startswith('action')
        self.selective='selective' in research_variant
        self.skipped_shared=0
        self.scan_batch_position=None
        if research_variant=='scan_low':self.config.opportunistic_area=1200000.

    def scan_at(self,q,*args,**kwargs):
        self.scan_batch_position=np.asarray(q).copy()
        try:return super().scan_at(q,*args,**kwargs)
        finally:self.scan_batch_position=None

    def measure(self,ch,q):
        if self.selective and self.scan_batch_position is not None and ch in self.known:
            p=self.known[ch];c,r=circle(p)
            angle=np.degrees(np.arctan2(c[1]-q[1],c[0]-q[0]))
            predicted=circle(bearing_clip(p,q,angle))[1]
            # A value-of-information heuristic only; never used as absence evidence.
            if r-predicted<15 or predicted>.85*r:
                self.skipped_shared+=1
                return 'skipped'
        return super().measure(ch,q)

    def choose_plan(self,points,search_cells):
        if not self.action_proxy:return super().choose_plan(points,search_cells)
        proxy=np.asarray(points).copy()
        for i,ch in enumerate(sorted(self.known)):
            p=self.known[ch]
            q=closest_clear(p,self.position)
            if q is None:
                step=self.local_steps.get(ch,0)
                mode='center' if self.poor.get(ch,0) or step>=3 else self.config.local
                q=next_measure(p,self.position,mode,self.config.lateral)
            proxy[i]=q
        options=[plan(self.position,list(proxy),search_cells,region=True,route=True),
                 plan(self.position,list(proxy),search_cells,region=False,route=False)]
        known=set(range(len(points)))-set(search_cells)
        def score(result):
            order,coords,_=result
            travel=0.;arrivals=[]
            for k,i in enumerate(order):
                travel+=float(np.linalg.norm(coords[i]-(self.position if k==0 else coords[order[k-1]])))
                if i in known:arrivals.append(travel)
            return travel+(.25*np.mean(arrivals) if arrivals else 0.)
        if self.research_variant=='action_route':
            for _,coords,meta in list(options):
                order=route_multistart(self.position,list(coords),starts=8)
                options.append((order,coords,meta.copy()))
        return min(options,key=score)

    def localize(self,ch):
        if self.action_proxy and ch in self.known:
            q=closest_clear(self.known[ch],self.position)
            if q is not None:
                old=self.phase;self.phase='localize'
                try:self.clear(ch,q)
                finally:self.phase=old
                return
        return super().localize(ch)

    def run(self):
        r=super().run();r.update(research_variant=self.research_variant,skipped_shared=self.skipped_shared)
        return r
