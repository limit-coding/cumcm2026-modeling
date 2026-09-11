"""Observation-only implementation of the two supplied sequential-channel policies."""
import bootstrap_policy
import math,time
from dataclasses import asdict
import numpy as np
from shapely.ops import unary_union
from shapely.geometry import Polygon
from geometry3 import DOMAIN,circle,cover_disk,disk_outer,observe
from controller import Controller as Original,Config

R=1800.000001/math.cos(math.pi/128)+.001
D=999.6

def radius_for(n):
    angle=math.pi/n
    disc=D*D-(R*math.sin(angle))**2
    if disc<0:return None
    lo=R*math.cos(angle)-math.sqrt(disc)+.001
    return lo if lo<=D-.001 else None

def ring_plan(position,dynamic=True):
    r0=float(np.linalg.norm(position));angle=math.atan2(position[1],position[0])
    choices=[]
    for n in (range(7,61) if dynamic else (7,)):
        rho=radius_for(n)
        if rho is None:continue
        length=abs(r0-rho)+2*(n-1)*rho*math.sin(math.pi/n)
        choices.append((length/5+5*n,n,rho,length))
    cost,n,rho,length=min(choices)
    tail=(max(0.,r0-D)+2*60*(R-D)*math.sin(math.pi/61))/5+5*61
    if dynamic:assert tail>cost,'Expand enumeration before claiming optimal pure-ring empty sweep'
    t=angle+np.arange(n)*2*math.pi/n
    points=rho*np.c_[np.cos(t),np.sin(t)]
    return points,dict(n=n,rho_m=rho,start_radius_m=r0,planned_empty_time_s=cost,
                       planned_empty_move_m=length,tail_lower_bound_s=tail)

def open_tsp(start,points):
    points=np.asarray(points,dtype=float);n=len(points)
    if n==0:return [],0.
    if n>16:raise ValueError('Exact batch solver limited to the task upper bound of 16 targets')
    size=1<<n;dist=np.linalg.norm(points[:,None,:]-points[None,:,:],axis=2)
    dp=np.full((size,n),np.inf);parent=np.full((size,n),-1,dtype=np.int8)
    for j in range(n):dp[1<<j,j]=np.linalg.norm(points[j]-start)
    masks=np.arange(size);pop=np.array([i.bit_count() for i in range(size)],dtype=np.int8)
    for count in range(2,n+1):
        layer=masks[pop==count]
        for j in range(n):
            ms=layer[(layer&(1<<j))!=0];prev=ms^(1<<j)
            values=dp[prev]+dist[:,j]
            arg=np.argmin(values,axis=1)
            dp[ms,j]=values[np.arange(len(ms)),arg];parent[ms,j]=arg
    mask=size-1;j=int(np.argmin(dp[mask]));length=float(dp[mask,j]);route=[]
    while mask:
        route.append(j);prev=int(parent[mask,j]);mask^=1<<j;j=prev
    return route[::-1],length

class SequentialPolicy(Original):
    def __init__(self,*args,deferred=False,dynamic=True,**kwargs):
        super().__init__(*args,**kwargs)
        self.deferred=deferred;self.dynamic=dynamic;self.ready={};self.empty=set()
        self.certificates={};self.sweep_plans=[];self.phase='search';self.batch_order=[]
        self.phase_start=0.;self.tsp_time_s=0.
        self.last_measure_kind=None
        self.negative_overlay_fallbacks=0
        self.phase_cost={p:dict(move_m=0.,measure=0,switch=0,clear_success=0,clear_fail=0)
                         for p in ('search','localize','immediate_clear','batch_clear')}
    def call(self,path,p=None,ch=None):
        distance=0. if p is None else float(np.linalg.norm(self.position-p));previous=self.channel
        response=super().call(path,p,ch)
        if path=='/measure':self.last_measure_kind=response['measure_result']
        if p is not None:
            row=self.phase_cost[self.phase];row['move_m']+=distance
            if path=='/measure':row['measure']+=1;row['switch']+=int(previous!=ch)
            if path=='/clear':row['clear_success' if response['clear_result']=='success' else 'clear_fail']+=1
        return response
    def measure(self,ch,q):
        response=self.call('/measure',q,ch);kind=response['measure_result']
        if kind=='near':self.clear(ch,q)
        elif kind=='direction':
            prior=self.known.get(ch,disk_outer([0,0],1800.))
            updated=observe(prior,np.asarray(q),response['svd_deg'])
            if ch in self.unknown and self.config.use_negative_information:
                feasible=Polygon(updated).intersection(self.remaining).convex_hull
                if feasible.is_empty or feasible.geom_type!='Polygon':
                    # Retain the positive-bearing superset when overlay degenerates.
                    # This loses optional negative refinement, never removes sources.
                    self.negative_overlay_fallbacks+=1
                    self.log(dict(event='negative_overlay_fallback',channel=ch,geometry_type=feasible.geom_type))
                else:updated=np.array(feasible.exterior.coords)[:-1]
            self.known[ch]=updated;self.unknown.discard(ch)
        elif kind!='no_signal':raise RuntimeError('Unknown measure result')
        if kind=='no_signal' and ch in self.unknown:
            self.remaining=self.remaining.difference(cover_disk(q))
        return kind
    def clear(self,ch,q):
        # Called by the shared original localizer or by a near observation.
        if self.phase=='batch_clear':return super().clear(ch,q)
        if ch in self.known and self.last_measure_kind!='near':
            c,r=circle(self.known[ch]);assert r<=19.8
            point=c.copy();certificate=dict(type='mec',radius_m=float(r),vertices=self.known[ch].tolist())
        else:
            point=np.asarray(q).copy();certificate=dict(type='near',radius_m=5.)
        self.certificates[ch]=dict(point=point.tolist(),**certificate)
        if self.deferred:
            self.ready[ch]=point;self.known.pop(ch,None);self.unknown.discard(ch)
            self.log(dict(event='ready',channel=ch,point=point.tolist(),certificate=certificate))
            return True
        old=self.phase;self.phase='immediate_clear'
        try:return super().clear(ch,point)
        finally:self.phase=old
    def run(self):
        started=time.monotonic();self.reason='incomplete';self.search_complete_time=None
        try:
            ent=self.call('/enter');self.deadline=time.monotonic()+max(0.,ent['remaining_real_duration_s']-5)
            for ch in range(1,21):
                if len(self.cleared)+len(self.ready)==16:
                    self.empty.update(self.unknown);self.unknown.clear();break
                if ch not in self.unknown:continue
                self.remaining=DOMAIN;self.phase='search'
                points,meta=ring_plan(self.position,self.dynamic)
                meta.update(channel=ch,actual_sweep_measures=0);self.sweep_plans.append(meta)
                for q in points:
                    meta['actual_sweep_measures']+=1
                    kind=self.measure(ch,q)
                    if kind=='direction':
                        self.phase='localize';self.localize(ch);break
                    if kind=='near':break
                else:
                    if not self.remaining.is_empty:raise RuntimeError('Empty-channel coverage certificate incomplete')
                    self.empty.add(ch);self.unknown.discard(ch)
                if ch in self.unknown or ch in self.known:raise RuntimeError('Channel processing incomplete')
            if self.unknown or self.known:raise RuntimeError('Search incomplete')
            self.search_complete_time=self.virtual_time
            if self.deferred:
                channels=sorted(self.ready);points=[self.ready[ch] for ch in channels]
                start_tsp=time.monotonic();order,length=open_tsp(self.position,points);self.tsp_time_s=time.monotonic()-start_tsp
                self.log(dict(event='batch_start',count=len(channels),virtual_time_s=self.virtual_time,exact_open_route_m=length))
                self.phase='batch_clear'
                for i in order:
                    ch=channels[i];self.clear(ch,self.ready[ch]);self.batch_order.append(ch);self.ready.pop(ch)
            if self.ready or len(self.cleared)+len(self.empty)!=20:raise RuntimeError('Final state not fully resolved')
            self.reason='continuous_coverage_and_all_found_cleared'
        except Exception as exc:self.reason='incomplete: '+type(exc).__name__+': '+str(exc)
        try:self.call('/exit')
        except Exception as exc:self.reason+='; exit_unconfirmed: '+str(exc)
        return dict(source='local synthetic sequential policy',config=asdict(self.config),
           complete=self.reason=='continuous_coverage_and_all_found_cleared',stop_reason=self.reason,
           cleared_count=len(self.cleared),cleared_channels=sorted(self.cleared),virtual_time_s=self.virtual_time,
           average_time_s=self.virtual_time/len(self.cleared) if self.cleared else None,
           program_time_s=time.monotonic()-started,move_m=self.move_m,measure_count=self.measure_count,
           switch_count=self.switches,clear_count=self.clear_count,failed_clears=self.failed_clears,
           remaining_area_m2=self.remaining.area,actions=self.actions,scan_count=len(self.sweep_plans),
           ready_certificates=self.certificates,phase_cost=self.phase_cost,sweep_plans=self.sweep_plans,
           negative_overlay_fallbacks=self.negative_overlay_fallbacks,
           batch_order=self.batch_order,search_complete_time_s=self.search_complete_time,tsp_program_time_s=self.tsp_time_s)
