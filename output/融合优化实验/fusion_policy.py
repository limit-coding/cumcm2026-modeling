"""Observation-only fusion controller; no evaluator or source-coordinate imports."""
import bootstrap_fusion
import math,time
import numpy as np
from group_policy import GroupPolicy
from geometry3 import stations,sectors,circle,route_order,cover_disk,clear_point,next_measure
from routing_fusion import plan,length,coverage_cells

OPTIONS={
 'hybrid':dict(region=False,route=False,step=False),
 'region':dict(region=True,route=False,step=False),
 'route':dict(region=False,route=True,step=False),
 'step':dict(region=False,route=False,step=True),
 'region_route':dict(region=True,route=True,step=False),
 'region_step':dict(region=True,route=False,step=True),
 'route_step':dict(region=False,route=True,step=True),
 'all':dict(region=True,route=True,step=True)}

class FusionPolicy(GroupPolicy):
    def __init__(self,*args,variant='hybrid',**kwargs):
        super().__init__(*args,m=3,mode='pool',**kwargs)
        self.variant=variant;self.options=OPTIONS[variant];self.local_steps={};self.poor={};self.planning=dict(region_accepts=0,region_rejects=0,static_saving_m=0.,plans=0)
        self.certified_scans=0

    def localize(self,ch):
        if not self.options['step']:return super().localize(ch)
        if ch not in self.known:return
        step=self.local_steps.get(ch,0)
        if step>=18:raise RuntimeError('Per-channel localization step cap')
        p=self.known[ch];c,r=circle(p);q=clear_point(p,self.position)
        old=self.phase;self.phase='localize'
        try:
            if q is not None:self.clear(ch,q);return
            mode='center' if self.poor.get(ch,0) or step>=3 else self.config.local
            q=next_measure(p,self.position,mode,self.config.lateral)
            self.log(dict(event='single_local_step',channel=ch,point=q.tolist(),radius_m=r))
            kind=self.measure(ch,q);self.local_steps[ch]=step+1
            if kind=='no_signal':raise RuntimeError('Guaranteed reception failed')
            if ch in self.known:self.poor[ch]=self.poor.get(ch,0)+int(circle(self.known[ch])[1]>.8*r)
            if self.config.share_measurements:self.share(q,exclude=ch)
        finally:self.phase=old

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
            order,coords,metrics=plan(self.position,pp,search_cells,region=self.options['region'],route=self.options['route'])
            self.planning['plans']+=1
            for k,v in metrics.items():self.planning[k]+=v
            idx=order[0];kind,key,_=objects[idx];q=coords[idx]
            if kind=='scan':
                if not search_cells[idx].difference(cover_disk(q)).is_empty:raise RuntimeError('Coverage certificate rejected scan')
                self.certified_scans+=1
                self.log(dict(event='fusion_scan_plan',index=key,point=q.tolist(),region=self.options['region']))
                self.scan_at(q);nodes.pop(key)
            else:
                self.localize(key)
                if self.config.share_measurements:self.share(self.position.copy())
                self.refresh()
                if self.unknown and self.remaining.intersection(cover_disk(self.position)).area>=self.config.opportunistic_area:
                    self.scan_at(self.position.copy())
        raise RuntimeError('Global fusion iteration cap')

    def run(self):
        result=super().run()
        result.update(fusion_variant=self.variant,fusion_options=self.options,planning=self.planning,certified_scans=self.certified_scans,max_local_steps=max(self.local_steps.values(),default=0))
        return result
