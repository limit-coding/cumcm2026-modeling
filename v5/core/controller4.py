"""B4 policy receives only accepted public action responses."""
from dataclasses import dataclass,asdict
import math,time
import numpy as np
from shapely.geometry import Polygon
from geometry4 import *
from controller import Controller as Base


@dataclass
class Config:
    policy:str='adaptive'
    local:str='pair'
    fraction:float=.5
    share:bool=True
    opportunistic:bool=True
    prune:bool=True
    spacing:float=999.
    offset_x:float=0.
    offset_y:float=0.
    rotation:float=0.
    optical_threshold:float=36.
    improve_route:bool=True
    search:str='mesh'
    inner_n:int=8
    outer_n:int=12
    inner_radius:float=995.
    outer_radius:float=1866.
    route_starts:int=1
    optical_fail_pair:bool=False


class Controller(Base):
    def __init__(self,transport,config=None,decision_log=None):
        super().__init__(transport,config or Config(),decision_log)
        self.anchors={};self.cert=Certificate(general=self.config.search=='ring');self.history={}
        self.pair_negative_cuts=0;self.optical_fallbacks=0;self.directional_silences=0
        self.optical_attempts={}

    def clear(self,ch,q,guaranteed=True):
        self.optical_attempts.setdefault(ch,[]).append(np.asarray(q).copy())
        resp=self.call('/clear',q,ch)
        if resp['clear_result']=='success':
            self.cleared.add(ch);self.known.pop(ch,None);self.unknown.discard(ch)
            return True
        self.failed_clears+=1
        if guaranteed: raise RuntimeError('Certified optical clear failed')
        return False

    def measure(self,ch,q):
        resp=self.call('/measure',q,ch);kind=resp['measure_result']
        self.history.setdefault(ch,[]).append(np.asarray(q).copy())
        if kind=='near': self.clear(ch,q)
        elif kind=='direction':
            self.known[ch]=observe(self.known.get(ch,disk_outer([0,0],1800.)),np.asarray(q),resp['svd_deg'])
            self.anchors[ch]=(np.asarray(q).copy(),resp['svd_deg'])
            self.unknown.discard(ch)
        elif kind=='no_signal': self.directional_silences+=ch in self.known
        else: raise RuntimeError('Unrecognized measurement')
        return kind

    def scan(self,q):
        channels=sorted(self.unknown)
        if self.channel in channels:
            channels.remove(self.channel);channels.insert(0,self.channel)
        for ch in channels: self.measure(ch,q)
        if channels: self.cert.add(q);self.scan_points.append(np.asarray(q).copy())
        if self.config.share: self.share(q)
        self.log(dict(event='scan',point=list(map(float,q)),remaining_area_m2=self.cert.remaining.area))

    def share(self,q,exclude=None):
        for ch in sorted(list(self.known)):
            if ch==exclude:continue
            poly=self.known[ch];c,r=circle(poly)
            if r<30 or np.linalg.norm(c-q)<30 or np.max(np.linalg.norm(poly-q,axis=1))>1499:continue
            if any(np.linalg.norm(q-p)<.01 for p in self.history.get(ch,[])):continue
            ang=math.degrees(math.atan2(c[1]-q[1],c[0]-q[0]))
            rr=circle(bearing_clip(poly,q,ang))[1]
            if rr<.5*r and r-rr>35:self.measure(ch,q)

    def localize(self,ch):
        for step in range(12):
            if ch not in self.known:return
            poly=self.known[ch];c,r=circle(poly)
            q=clear_point(poly,self.position)
            if q is not None:self.clear(ch,q);return
            if r<=self.config.optical_threshold:
                if not any(np.linalg.norm(c-p)<.01 for p in self.optical_attempts.get(ch,[])):
                    if self.clear(ch,c,False):return
                if not self.config.optical_fail_pair:break
            if self.config.local=='center' and step%2==0:
                # Silence here is not used as a distance exclusion.
                if not any(np.linalg.norm(c-p)<.01 for p in self.history.get(ch,[])):
                    self.measure(ch,c)
                    continue
            anchor,angle=self.anchors[ch]
            probes,e,cut,bound=pair_probes(poly,anchor,angle,self.config.fraction)
            probes.sort(key=lambda p:np.linalg.norm(p-self.position))
            kinds=[]
            for q in probes:
                result=self.measure(ch,q);kinds.append(result)
                if result!='no_signal':break
            if kinds==['no_signal','no_signal']:
                self.known[ch]=clip(poly,e,float(np.dot(e,anchor)+cut))
                if not len(self.known[ch]):raise RuntimeError('Empty set after certified paired silence')
                self.pair_negative_cuts+=1
            self.log(dict(event='local',channel=ch,step=step,radius_before_m=r,
                          probe_radius_bound_m=float(bound),results=kinds,
                          paired_cut=kinds==['no_signal','no_signal']))
            if self.config.share:self.share(self.position.copy(),exclude=ch)
        if ch in self.known:
            self.optical_fallbacks+=1
            for q in optical_grid(self.known[ch],self.position,bearing=self.anchors[ch][1]):
                if self.clear(ch,q,False):return
            raise RuntimeError('Optical covering grid failed')

    def run(self):
        started=time.monotonic();ent=self.call('/enter')
        self.deadline=time.monotonic()+max(0.,ent['remaining_real_duration_s']-5)
        if self.config.search=='ring':
            pts,tris,pieces=ring_plan(self.config.inner_n,self.config.outer_n,self.config.inner_radius,self.config.outer_radius,self.config.rotation)
        else:
            pts,tris=mesh(self.config.spacing,(self.config.offset_x,self.config.offset_y),self.config.rotation)
            pieces=[Polygon(pts[t]) for t in tris]
        nodes={i:q for i,q in enumerate(pts)}
        stars={i:[part for t,part in zip(tris,pieces) if i in t] for i in nodes}
        try:
            self.scan(self.position.copy())
            for it in range(300):
                if len(self.cleared)==16:self.reason='count_upper_bound';break
                visited={i for i,q in enumerate(pts) if any(np.linalg.norm(q-s)<1e-6 for s in self.scan_points)}
                structural=all(all(int(i) in visited for i in t) or self.cert.remaining.intersection(part).is_empty for t,part in zip(tris,pieces))
                if self.cert.remaining.is_empty or structural:self.unknown.clear()
                if not self.known and not self.unknown:
                    self.reason='directional_triangle_certificate';break
                if self.config.prune:
                    for i in list(nodes):
                        if all(self.cert.remaining.intersection(tri).is_empty for tri in stars[i]):nodes.pop(i)
                for i in list(nodes):
                    if any(np.linalg.norm(nodes[i]-s)<1e-6 for s in self.scan_points):nodes.pop(i)
                objects=[('search',i,q) for i,q in nodes.items()] if self.unknown else []
                if self.config.policy!='baseline' or not objects:
                    objects += [('target',ch,circle(p)[0]) for ch,p in sorted(self.known.items())]
                if not objects:raise RuntimeError('No nodes but coverage incomplete')
                if self.config.route_starts>1:
                    order=route_multistart(self.position,[o[2] for o in objects],self.config.route_starts)
                else:order=route_order(self.position,[o[2] for o in objects],self.config.improve_route)
                kind,key,q=objects[order[0]]
                if kind=='search':self.scan(q);nodes.pop(key,None)
                else:
                    self.localize(key)
                    if self.config.share:self.share(self.position.copy())
                    if self.config.opportunistic and self.unknown:
                        # Cheap stopping-site scan; 350 m separation controls redundancy.
                        if min(np.linalg.norm(self.position-p) for p in self.scan_points)>350:
                            self.scan(self.position.copy())
            else:raise RuntimeError('Iteration cap')
        except Exception as exc:self.reason='incomplete: '+repr(exc)
        try:self.call('/exit')
        except Exception as exc:self.reason+='; exit_unconfirmed: '+str(exc)
        complete=self.reason in ('count_upper_bound','directional_triangle_certificate')
        return dict(source='policy_observations',config=asdict(self.config),complete=complete,
                    stop_reason=self.reason,cleared_count=len(self.cleared),cleared_channels=sorted(self.cleared),
                    virtual_time_s=self.virtual_time,average_time_s=self.virtual_time/max(1,len(self.cleared)),
                    program_time_s=time.monotonic()-started,move_m=self.move_m,measure_count=self.measure_count,
                    switch_count=self.switches,failed_clears=self.failed_clears,scan_count=len(self.scan_points),
                    pair_negative_cuts=self.pair_negative_cuts,optical_fallbacks=self.optical_fallbacks,
                    directional_silences=self.directional_silences,remaining_area_m2=self.cert.remaining.area,
                    initial_mesh_nodes=len(pts))
