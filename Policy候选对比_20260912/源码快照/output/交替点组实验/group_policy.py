"""Channel-specific negative evidence and alternating partial-coverage groups."""
import bootstrap_groups
import math,time
from collections import deque
from dataclasses import asdict
import numpy as np
from shapely.geometry import Polygon
from shapely.ops import unary_union
from geometry3 import DOMAIN,disk_outer,observe,circle,cover_disk,route_order
from controller import Controller as Original
from geometry_groups import points,selected_radius

class GroupPolicy(Original):
    def __init__(self,*args,m=4,mode='stage',**kwargs):
        super().__init__(*args,**kwargs)
        self.m=m;self.mode=mode;self.rho=selected_radius(m)
        a,b=points(m,self.rho);self.nodes={i:q for i,q in enumerate(np.vstack((a,b)))}
        self.disks={i:cover_disk(q) for i,q in self.nodes.items()}
        self.rem_by_channel={ch:DOMAIN for ch in range(1,21)}
        self.empty=set();self.fallbacks=0;self.group_scans=[0,0];self.group_measures=[0,0]
        self.first_group_detected=set();self.active_group=None;self.discovery_group={}
        self.group_switches=0;self.last_group=None;self.phase='scan'
        self.phase_moves={p:0. for p in ('scan','localize','share')}
        self.visits=[];self.rr_history={};self.remaining_cache={}
        self.measured_nodes={ch:set() for ch in range(1,21)}
    def call(self,path,p=None,ch=None):
        d=0. if p is None else float(np.linalg.norm(self.position-p))
        response=super().call(path,p,ch)
        self.phase_moves[self.phase]+=d
        return response
    def refresh(self):
        # Identical remaining sets are common in shared scanning; avoid union duplicates.
        shapes={self.rem_by_channel[ch].wkb:self.rem_by_channel[ch] for ch in self.unknown}
        self.remaining=unary_union(list(shapes.values())) if shapes else Polygon()
    def measure(self,ch,q):
        was_unknown=ch in self.unknown
        response=self.call('/measure',q,ch);kind=response['measure_result']
        if was_unknown and kind!='no_signal':
            self.discovery_group[ch]=self.active_group
            if self.active_group==0:self.first_group_detected.add(ch)
        if kind=='near':self.clear(ch,q)
        elif kind=='direction':
            prior=self.known.get(ch,disk_outer([0,0],1800.))
            updated=observe(prior,np.asarray(q),response['svd_deg'])
            if was_unknown:
                feasible=Polygon(updated).intersection(self.rem_by_channel[ch]).convex_hull
                if feasible.is_empty or feasible.geom_type!='Polygon':
                    self.fallbacks+=1;self.log(dict(event='negative_overlay_fallback',channel=ch))
                else:updated=np.array(feasible.exterior.coords)[:-1]
            self.known[ch]=updated;self.unknown.discard(ch)
        elif kind=='no_signal':
            if was_unknown:
                # Only this channel gains this observation, even if another channel was seen here.
                cache_key=(self.rem_by_channel[ch].wkb,tuple(map(float,q)))
                if cache_key not in self.remaining_cache:
                    self.remaining_cache[cache_key]=self.rem_by_channel[ch].difference(cover_disk(q))
                self.rem_by_channel[ch]=self.remaining_cache[cache_key]
                if self.rem_by_channel[ch].is_empty:self.empty.add(ch);self.unknown.discard(ch)
        else:raise RuntimeError('Unknown measure result')
        return kind
    def localize(self,ch):
        old=self.phase;self.phase='localize'
        try:return super().localize(ch)
        finally:self.phase=old
    def share(self,q,exclude=None):
        old=self.phase;self.phase='share'
        try:return super().share(q,exclude)
        finally:self.phase=old
    def useful(self,i,channels=None):
        channels=self.unknown if channels is None else channels
        disk=self.disks[i]
        return [ch for ch in channels if ch in self.unknown and i not in self.measured_nodes[ch] and not self.rem_by_channel[ch].intersection(disk).is_empty]
    def scan_at(self,q,channels=None,index=None):
        previously_known=sorted(self.known)
        group=None if index is None else index//self.m
        self.active_group=group
        selected=sorted(self.unknown if channels is None else (ch for ch in channels if ch in self.unknown))
        if index is not None:selected=self.useful(index,selected)
        if self.channel in selected:selected.remove(self.channel);selected.insert(0,self.channel)
        before=self.measure_count
        for ch in selected:
            self.measure(ch,q)
            if index is not None:self.measured_nodes[ch].add(index)
        if selected:
            self.scan_points.append(np.array(q));self.visits.append(dict(index=index,group=group,channels=selected,point=np.asarray(q).tolist()))
            if group is not None:
                self.group_scans[group]+=1;self.group_measures[group]+=self.measure_count-before
                self.group_switches+=int(self.last_group is not None and self.last_group!=group);self.last_group=group
        for ch in previously_known:
            if ch not in self.known:continue
            p=self.known[ch];c,r=circle(p)
            if r>19.8 and np.linalg.norm(c-q)>30 and np.linalg.norm(p-q,axis=1).max()<999.5:self.measure(ch,q)
        self.refresh();self.active_group=None
        self.log(dict(event='group_scan',group=group,index=index,unknown=sorted(self.unknown),remaining_area_m2=self.remaining.area))
    def group_candidates(self,group,channels=None):
        return [i for i in self.nodes if i//self.m==group and self.useful(i,channels)]
    def route_cost(self,indices,channels=None):
        if not indices:return 0.,0.
        pp=[self.nodes[i] for i in indices];order=route_order(self.position,pp,True)
        length=sum(np.linalg.norm(pp[j]-(self.position if k==0 else pp[order[k-1]])) for k,j in enumerate(order))
        channels=self.unknown if channels is None else channels
        tests=sum(len(self.useful(i,channels)) for i in indices)
        # Conservative switch estimate; exact serial cost is logged by the engine.
        switches=max(0,tests-1)
        coverage=unary_union([self.disks[i] for i in indices])
        # Compute area once for identical regions, then weight by the number of channels.
        sets={}
        for ch in channels:
            if ch in self.unknown:
                blob=self.rem_by_channel[ch].wkb
                if blob not in sets:sets[blob]=[self.rem_by_channel[ch],0]
                sets[blob][1]+=1
        gain=sum(shape.intersection(coverage).area*count for shape,count in sets.values())
        return float(length/5+5*tests+switches),float(gain)
    def shared_loop(self):
        for iteration in range(200):
            if len(self.cleared)==16:self.reason='count_upper_bound';return
            self.refresh()
            if not self.known and not self.unknown:self.reason='continuous_coverage_and_all_found_cleared';return
            available=[i for i in self.nodes if self.useful(i)] if self.unknown else []
            if self.mode=='pool':chosen=available
            elif self.mode=='stage':
                a=[i for i in available if i<self.m];chosen=a or [i for i in available if i>=self.m]
            else:
                options=[]
                for group in (0,1):
                    ids=[i for i in available if i//self.m==group]
                    if ids:
                        cost,gain=self.route_cost(ids);options.append((-gain/max(cost,1e-12),group,ids))
                chosen=min(options)[2] if options else []
            objects=[('target',ch,circle(p)[0]) for ch,p in sorted(self.known.items())]
            objects += [('scan',i,self.nodes[i]) for i in chosen]
            if not objects:raise RuntimeError('Unresolved channels without a covering candidate')
            order=route_order(self.position,[o[2] for o in objects],self.config.improve_route)
            kind,key,q=objects[order[0]]
            if kind=='scan':self.scan_at(q,index=key)
            else:
                self.localize(key)
                if self.config.share_measurements:self.share(self.position.copy())
        raise RuntimeError('Group scheduling limit exceeded')
    def roundrobin_loop(self):
        # Finish center-detected targets before suspending unresolved channels.
        for ch in sorted(list(self.known)):
            if ch in self.known:self.localize(ch)
        queue=deque(sorted(self.unknown))
        while queue:
            if len(self.cleared)==16:self.reason='count_upper_bound';return
            ch=queue.popleft()
            if ch not in self.unknown:continue
            if ch in self.rr_history:group=1-self.rr_history[ch][-1]
            else:
                options=[]
                for g in (0,1):
                    ids=self.group_candidates(g,[ch])
                    if ids:options.append((self.route_cost(ids,[ch])[0],g))
                if not options:raise RuntimeError('No group available for unresolved channel')
                group=min(options)[1]
            self.rr_history.setdefault(ch,[]).append(group)
            ids=self.group_candidates(group,[ch]);order=route_order(self.position,[self.nodes[i] for i in ids],True)
            for k in order:
                i=ids[k];self.scan_at(self.nodes[i],channels=[ch],index=i)
                if ch in self.known:
                    self.localize(ch)
                    if self.config.share_measurements:self.share(self.position.copy())
                    break
                if ch not in self.unknown:break
            if ch in self.unknown:
                if len(self.rr_history[ch])>=2:raise RuntimeError('Both groups exhausted but channel not empty')
                queue.append(ch)
        self.refresh()
        if self.known or self.unknown:raise RuntimeError('Round-robin ended with unresolved state')
        self.reason='continuous_coverage_and_all_found_cleared'
    def run(self):
        start=time.monotonic();self.reason='incomplete'
        try:
            ent=self.call('/enter');self.deadline=time.monotonic()+max(0.,ent['remaining_real_duration_s']-5)
            self.scan_at(self.position.copy())
            if self.mode=='rr':self.roundrobin_loop()
            else:self.shared_loop()
        except Exception as exc:self.reason='incomplete: '+type(exc).__name__+': '+str(exc)
        try:self.call('/exit')
        except Exception as exc:self.reason+='; exit_unconfirmed: '+str(exc)
        assert abs(sum(self.phase_moves.values())-self.move_m)<1e-6
        return dict(source='local synthetic grouped partial-coverage strategy',config=asdict(self.config),
           complete=self.reason in ('count_upper_bound','continuous_coverage_and_all_found_cleared'),stop_reason=self.reason,
           cleared_count=len(self.cleared),cleared_channels=sorted(self.cleared),virtual_time_s=self.virtual_time,
           average_time_s=self.virtual_time/len(self.cleared) if self.cleared else None,program_time_s=time.monotonic()-start,
           move_m=self.move_m,measure_count=self.measure_count,switch_count=self.switches,clear_count=self.clear_count,
           failed_clears=self.failed_clears,remaining_area_m2=self.remaining.area,actions=self.actions,scan_count=len(self.scan_points),
           group_mode=self.mode,points_per_group=self.m,rho_m=self.rho,group_scans=self.group_scans,
           group_measures=self.group_measures,group_switches=self.group_switches,phase_move_m=self.phase_moves,
           a_discovered_count=len(self.first_group_detected),discovery_group=self.discovery_group,
           empty_channels=sorted(self.empty),negative_overlay_fallbacks=self.fallbacks,visits=self.visits,rr_history=self.rr_history)
