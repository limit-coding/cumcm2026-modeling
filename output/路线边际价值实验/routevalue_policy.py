"""Route-context marginal sensing proxy; no scene or evaluator access."""
import bootstrap_routevalue
import math
import numpy as np
from transfer_policy import Hybrid,Sensing
from guarded_policy import GuardedFusion
from reference_b import samples
from geometry3 import circle,bearing_clip

BASELINE='baseline'
VARIANTS=(BASELINE,)+tuple(f'{kind}_{weight}' for kind in ('fixed','insert') for weight in ('25','50','100'))

def marginal_cost(start,others,index,center,kind):
    """Metres added by center to an open path. Fixed index or cheapest insertion.

    Both before/after costs use the identical allowed insertion slots; thus no
    gain can be manufactured merely by granting the after-state more freedom.
    """
    nodes=[np.asarray(start)]+list(others)
    def slot(i):
        prev=nodes[i]
        value=float(np.linalg.norm(center-prev))
        if i<len(others):
            nxt=nodes[i+1]
            value+=float(np.linalg.norm(center-nxt)-np.linalg.norm(prev-nxt))
        return value
    return slot(index) if kind=='fixed' else min(slot(i) for i in range(len(nodes)))

class RouteSensing(Sensing):
    def prediction(self,ch,q):
        result=super().prediction(ch,q)
        if not self.host.route_context:return result
        points=[];index=None
        # Route was selected before this macro-action. Refresh target centers
        # from observations; omit any cleared targets, preserve scan anchors.
        for target,point in self.host.route_context:
            if target is not None:
                if target not in self.known:continue
                point=circle(self.known[target])[0]
                if target==ch:index=len(points);continue
            points.append(point)
        if index is None:return result
        poly=self.known[ch];center,_=circle(poly)
        key=(ch,id(poly),float(q[0]),float(q[1]))
        if key not in self.host.branch_cache:
            children=[]
            for g in samples(poly):
                delta=g-q
                for err in (-1.,0.,1.):
                    if np.linalg.norm(delta)<=5.:
                        children.append(q.copy());continue
                    angle=round((math.degrees(math.atan2(delta[1],delta[0]))+err)%360,2)%360
                    child=bearing_clip(poly,q,angle)
                    children.append(circle(child)[0] if len(child)>=3 else center.copy())
            self.host.branch_cache[key]=children
        before=marginal_cost(q,points,index,center,self.host.route_kind)
        after=[marginal_cost(q,points,index,c,self.host.route_kind) for c in self.host.branch_cache[key]]
        risk=self.options.risk_weight
        delta=((1-risk)*float(np.mean(after))+risk*max(after)-before)/5.
        self.host.route_stats['valuations']+=1
        self.host.route_stats['sum_abs_adjustment_s']+=abs(delta)
        # Only optional-bundle overhead uses this proxy; primary future-cost
        # ranking and every actual polygon/reception/clear certificate stay intact.
        return dict(result,overhead=result['overhead']+self.host.route_weight*delta,
                    route_delta_s=delta,route_before_m=before,route_context_size=len(points)+1)

class RouteValue3(Hybrid):
    def __init__(self,*args,research_variant=BASELINE,**kwargs):
        super().__init__(*args,research_variant='bounded',**kwargs)
        if research_variant not in VARIANTS:raise ValueError(research_variant)
        self.route_variant=research_variant;self.route_context=[];self.branch_cache={}
        self.route_stats=dict(valuations=0,sum_abs_adjustment_s=0.,contexts=0)
        if research_variant!=BASELINE:
            self.route_kind,weight=research_variant.split('_');self.route_weight=int(weight)/100.
            self.sense=RouteSensing(self,self.sense.options)

    def measure(self,ch,q):
        result=super().measure(ch,q)
        self.branch_cache.clear()
        return result

    def choose_plan(self,points,search_cells):
        if self.route_variant==BASELINE:return super().choose_plan(points,search_cells)
        result=GuardedFusion.choose_plan(self,points,search_cells)
        order,coords,_=result;targets=sorted(self.known)
        assert set(search_cells)==set(range(len(targets),len(points)))
        self.route_context=[(targets[i] if i<len(targets) else None,coords[i].copy()) for i in order]
        self.route_stats['contexts']+=1
        for _ in range(self.sense.options.max_insertions):
            if not self.sense.information_step(coords[order[0]]):break
        return result

    def scan_at(self,*args,**kwargs):
        # The impending scan consumes the selected macro-action. Its newly
        # discovered channels have no route yet; avoid stale-tail assumptions.
        self.route_context=[]
        return super().scan_at(*args,**kwargs)

    def localize(self,ch):
        try:return super().localize(ch)
        finally:self.route_context=[]

    def run(self):
        result=super().run()
        result.update(route_variant=self.route_variant,route_stats=self.route_stats)
        return result
