"""Receding-horizon selection with an explicit known-target latency penalty."""
import bootstrap_fusion
import math
import numpy as np
from count_bound_policy import BoundFusion
from geometry3 import stations,circle,route_order,cover_disk
from routing_fusion import plan,length,coverage_cells

class GuardedFusion(BoundFusion):
    def choose_plan(self,points,search_cells):
        advanced=plan(self.position,points,search_cells,region=True,route=True)
        original=plan(self.position,points,search_cells,region=False,route=False)
        known=set(range(len(points)))-set(search_cells)
        def score(result):
            order,coords,_=result;travel=0.;arrivals=[]
            for k,i in enumerate(order):
                travel+=float(np.linalg.norm(coords[i]-(self.position if k==0 else coords[order[k-1]])))
                if i in known:arrivals.append(travel)
            # Prespecified 0.25: one metre of average known-target delay costs
            # 0.25 route metres. A planning surrogate, never a safety threshold.
            return travel+(.25*float(np.mean(arrivals)) if arrivals else 0.)
        if score(original)<score(advanced)-1e-6:
            self.latency_guard_used=getattr(self,'latency_guard_used',0)+1
            return original
        return advanced

    def shared_loop(self):
        rotation=self.config.rotation
        if self.config.auto_rotation:
            targets=[circle(p)[0] for p in self.known.values()];choices=[]
            for rot in np.arange(12)*math.pi/36:
                pp=targets+list(stations(self.config.rho,rot));order=route_order(self.position,pp,True)
                choices.append((length(self.position,pp,order),rot))
            rotation=min(choices)[1]
        nodes={i:q for i,q in enumerate(stations(self.config.rho,rotation))};cells=coverage_cells(rotation)
        for iteration in range(400):
            self.refresh()
            if len(self.cleared)==16:self.reason='count_upper_bound';return
            if not self.known and not self.unknown:self.reason='continuous_coverage_and_all_found_cleared';return
            targets=sorted(self.known)
            search=[(i,q,self.remaining.intersection(cells[i])) for i,q in nodes.items() if not self.remaining.intersection(cells[i]).is_empty] if self.unknown else []
            objects=[('target',ch,circle(self.known[ch])[0]) for ch in targets]+[('scan',i,q) for i,q,_ in search]
            if not objects:raise RuntimeError('Uncovered region without pending search')
            pp=[o[2] for o in objects];search_cells={len(targets)+k:cell for k,(_,_,cell) in enumerate(search)}
            order,coords,metrics=self.choose_plan(pp,search_cells)
            self.planning['plans']+=1
            for k,v in metrics.items():self.planning[k]+=v
            idx=order[0];kind,key,_=objects[idx];q=coords[idx]
            if kind=='scan':
                if not search_cells[idx].difference(cover_disk(q)).is_empty:raise RuntimeError('Coverage certificate rejected scan')
                self.certified_scans+=1
                self.log(dict(event='fusion_scan_plan',index=key,point=q.tolist(),region=True))
                self.scan_at(q);nodes.pop(key)
            else:
                self.localize(key)
                if self.config.share_measurements:self.share(self.position.copy())
                self.refresh()
                if self.unknown and self.remaining.intersection(cover_disk(self.position)).area>=self.config.opportunistic_area:self.scan_at(self.position.copy())
        raise RuntimeError('Global guarded iteration cap')

    def run(self):
        result=super().run();result.update(latency_weight=.25,latency_guard_used=getattr(self,'latency_guard_used',0),release_variant='guarded_all')
        return result
