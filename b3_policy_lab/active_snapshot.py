"""Observation-only active sensing challenger. No evaluator, scene, or file access.

References and departures are documented in reference/reading.md. Fisher geometry
only proposes waypoints. Full polygons govern reception, every actual update, clear,
continuous coverage and bounded center fallback. Sampling ranks, never certifies.
"""
from dataclasses import dataclass, asdict
import math
import time
import numpy as np
from scipy.optimize import minimize_scalar
from controller import Controller
from geometry3 import (circle, bearing_clip, clear_point, next_measure, stations,
                       sectors, cover_disk, route_order, flexible_route, EPS)


@dataclass(frozen=True)
class Options:
    lambda_info: float = 2.0  # seconds per natural-log MEC radius gain, capped at clear threshold
    future_weight: float = 1.0
    information_waypoints: bool = True
    dynamic_placement: bool = True
    voi: bool = True
    max_detour_m: float = 120.0
    min_saving_s: float = 2.0
    max_insertions: int = 2
    risk_weight: float = 0.25
    shortlist: int = 12


def samples(poly):
    """Deterministic area quadrature plus centroid; not a learned truth prior."""
    origin=poly.mean(axis=0)
    nxt=np.roll(poly,-1,axis=0)
    a=poly-origin;b=nxt-origin
    weights=np.abs(a[:,0]*b[:,1]-a[:,1]*b[:,0])
    if weights.sum()<1e-10:return np.vstack((origin,poly[::max(1,len(poly)//4)]))
    cumulative=np.cumsum(weights)/weights.sum()
    idx=np.searchsorted(cumulative,(np.arange(4)+.5)/4)
    return np.vstack((origin,(origin+poly[idx]+nxt[idx])/3))


def overhead(poly):
    """Residual center-localization overhead beyond visiting its current MEC center.

    A seconds proxy: one detection, logarithmic contraction detections and expected
    displacement of the eventual target from the center. This is not a cost bound.
    """
    c,r=circle(poly)
    if r<=19.8:return 0.
    return 5.+5.*math.log2(r/19.8)+float(np.mean(np.linalg.norm(samples(poly)-c,axis=1)))/5.


def predict(poly,q,risk=.25):
    """Finite quadrature of legal ±1° responses, with original quantization and MEC.
    Returns expected residual cost from q, expected overhead after visiting child
    center, capped radius-information gain, predicted ready frequency and mean r.
    """
    c,r=circle(poly);future=[];remaining=[];gains=[];radii=[];ready=[]
    for g in samples(poly):
        delta=g-q
        for err in (-1.,0.,1.):
            if np.linalg.norm(delta)<=5.:
                future.append(5.);remaining.append(0.);gains.append(math.log(max(r,19.8)/19.8));radii.append(5.);ready.append(1.);continue
            angle=round((math.degrees(math.atan2(delta[1],delta[0]))+err)%360,2)%360
            child=bearing_clip(poly,q,angle)
            if len(child)<3: # degenerate numerical branch: do not claim free information
                future.append(1e5);remaining.append(1e5);gains.append(0.);radii.append(r);ready.append(0.);continue
            cc,rr=circle(child);extra=overhead(child)
            future.append(max(0.,np.linalg.norm(cc-q)-max(0.,19.8-rr))/5.+5.+extra)
            remaining.append(extra);gains.append(max(0.,math.log(max(r,19.8)/max(rr,19.8))));radii.append(rr);ready.append(float(rr<=19.8))
    mix=lambda a:float((1-risk)*np.mean(a)+risk*max(a))
    return dict(future=mix(future),overhead=mix(remaining),gain=float(np.mean(gains)),ready=float(np.mean(ready)),radius=float(np.mean(radii)))


def fisher_radius(poly,q):
    """Local linearized shape proxy only; never used as a posterior or certificate."""
    ss=samples(poly);c=ss.mean(axis=0);delta=ss-c
    covariance=delta.T@delta/max(1,len(ss)) + np.eye(2)*.01
    v=c-q;d2=max(25.,float(v@v));h=np.array([-v[1],v[0]])/d2
    ph=covariance@h
    posterior=covariance-np.outer(ph,ph)/(EPS*EPS/3.+float(h@ph))
    return math.sqrt(max(0.,float(np.linalg.eigvalsh(posterior)[-1])))*math.sqrt(3.)


def sensor_candidates(poly,x,goal=None):
    """Continuously optimize stand-off along geometry-dependent angular rays.

    Both range and angle depend on the polygon and current path. No fixed A
    65%/100% advances or ±30/±60 m lateral list appears in this generator.
    """
    c,r=circle(poly);v=poly-c
    eig=np.linalg.eigh(v.T@v)[1][:,-1]
    alpha=math.atan2(x[1]-c[1],x[0]-c[0]);weak=math.atan2(eig[1],eig[0])
    angles=[alpha+t for t in (0.,math.pi/6,-math.pi/6,math.pi/3,-math.pi/3,math.pi/2,-math.pi/2)]+[weak+math.pi/2,weak-math.pi/2]
    out=[c]
    if np.max(np.linalg.norm(poly-x,axis=1))<=999.5:out.append(x.copy())
    if goal is not None:
        leg=goal-x;t=np.clip(float((c-x)@leg)/max(1e-9,float(leg@leg)),0,1)
        out.append(x+t*leg)
    for angle in angles:
        u=np.array([math.cos(angle),math.sin(angle)])
        dot=v@u
        limit=float(np.min(dot+np.sqrt(np.maximum(0.,dot*dot+999.4**2-np.sum(v*v,axis=1)))))
        if limit<=1:continue
        def score(t):
            q=c+t*u;rr=fisher_radius(poly,q)
            movement=np.linalg.norm(x-q)+np.linalg.norm(q-(c if goal is None else goal))
            return movement/5.+5.*math.log2(max(rr,19.8)/19.8)+.08*rr
        opt=minimize_scalar(score,bounds=(1.,limit),method='bounded',options={'xatol':1.,'maxiter':18})
        out.append(c+opt.x*u)
        # Radius from the bounded-angle clear scale supplies a second continuous scale.
        t=min(limit,max(10.,min(r,19.8/math.tan(EPS))));out.append(c+t*u)
    unique={tuple(np.round(q,5)):q for q in out if np.isfinite(q).all() and np.max(np.linalg.norm(poly-q,axis=1))<=999.5}
    return list(unique.values())


class PolicyB(Controller):
    def __init__(self,transport,config,decision_log,options=None):
        super().__init__(transport,config,decision_log)
        self.options=options or Options();self._cache={};self._visited={};self._poor={}
        self.stats=dict(information_waypoints=0,joint_measurements=0,extra_measurements=0,dynamic_actions=0,center_fallbacks=0,candidates=0)

    def eligible(self,ch,q):
        if ch not in self.known or self._poor.get(ch,0):return False
        p=self.known[ch]
        return circle(p)[1]>19.8 and np.max(np.linalg.norm(p-q,axis=1))<=999.5 and all(np.linalg.norm(q-v)>1. for v in self._visited.get(ch,[]))

    def prediction(self,ch,q):
        p=self.known[ch];key=(ch,id(p),float(q[0]),float(q[1]))
        if key not in self._cache:self._cache[key]=predict(p,q,self.options.risk_weight)
        return self._cache[key]

    def extra_bundle(self,q,exclude=None):
        """Choose channels before choosing q: movement is shared, sensing is not free."""
        channels=[];net=0.;detail=[]
        for ch,p in sorted(self.known.items()):
            if ch==exclude or not self.eligible(ch,q):continue
            c,r=circle(p)
            # Cheap central full-polygon clip is a shortlist screen, not a guarantee.
            if np.linalg.norm(c-q)>5:
                a=math.degrees(math.atan2(c[1]-q[1],c[0]-q[0]))
                if circle(bearing_clip(p,q,a))[1]>.85*r:continue
            prediction=self.prediction(ch,q)
            gain=self.options.future_weight*(overhead(p)-prediction['overhead'])+self.options.lambda_info*prediction['gain']
            # A mandatory primary is executed first, so it changes the channel
            # before the extra bundle. With no primary, put the current channel
            # first below; every subsequent distinct channel incurs one switch.
            bundle_start=self.channel if exclude is None else exclude
            fee=5.+float(ch!=bundle_start)
            worth=gain-fee
            if (self.options.voi and worth>self.options.min_saving_s) or (not self.options.voi and prediction['gain']>math.log(2) and r-prediction['radius']>35):
                channels.append(ch);net+=fee-gain
                detail.append(dict(channel=ch,benefit_s=gain,fee_s=fee,**prediction))
        bundle_start=self.channel if exclude is None else exclude
        if bundle_start in channels:channels.remove(bundle_start);channels.insert(0,bundle_start)
        return channels,net,detail

    def measured(self,ch,q):
        old=circle(self.known[ch])[1] if ch in self.known else None
        result=self.measure(ch,q);self._visited.setdefault(ch,[]).append(q.copy())
        if old is not None and result=='no_signal':raise RuntimeError('Guaranteed reception failed')
        if old is not None and ch in self.known and circle(self.known[ch])[1]>.8*old:self._poor[ch]=self._poor.get(ch,0)+1
        self._cache.clear()
        return result

    def execute_bundle(self,q,channels,primary=None):
        channels=[ch for ch in channels if ch in self.known]
        # Measure primary first; shared measurement costs were included in its score.
        if primary is not None:channels=[primary]+[ch for ch in channels if ch!=primary]
        if len(channels)>1:self.stats['joint_measurements']+=1
        for ch in channels:
            if ch not in self.known:continue
            if np.max(np.linalg.norm(self.known[ch]-q,axis=1))>999.5:raise RuntimeError('Unsafe measurement candidate')
            self.measured(ch,q)
            if ch!=primary:self.stats['extra_measurements']+=1

    def scan(self,q):
        known_before=set(self.known);channels=sorted(self.unknown)
        if self.channel in channels:channels.remove(self.channel);channels.insert(0,self.channel)
        for ch in channels:self.measured(ch,q)
        if channels:self.remaining=self.remaining.difference(cover_disk(q));self.scan_points.append(q.copy())
        # Free position, but paid detections: score only previously known channels.
        extras,net,detail=self.extra_bundle(q)
        extras=[ch for ch in extras if ch in known_before]
        self.log({'event':'scan','point':q.tolist(),'remaining_area_m2':self.remaining.area,'unknown':sorted(self.unknown),'planned_extras':extras})
        self.execute_bundle(q,extras)

    def information_step(self,goal):
        if not self.options.information_waypoints:return False
        x=self.position.copy();leg=goal-x;length=float(np.linalg.norm(leg))
        if length<10:return False
        relevant=[]
        for ch,p in self.known.items():
            if circle(p)[1]<=19.8 or self._poor.get(ch,0):continue
            c,r=circle(p);t=np.clip(float((c-x)@leg)/max(1e-9,length*length),0,1)
            relevant.append((float(np.linalg.norm(c-(x+t*leg))),ch))
        relevant=sorted(relevant)[:3];candidates=[]
        for _,ch in relevant:
            if self.options.dynamic_placement:candidates+=sensor_candidates(self.known[ch],x,goal)
            else:candidates+=[circle(self.known[ch])[0],next_measure(self.known[ch],x,'lookahead',self.config.lateral)]
        centers=[circle(self.known[ch])[0] for _,ch in relevant]
        for i in range(len(centers)):
            for j in range(i):candidates.append((centers[i]+centers[j])/2.)
        best=None
        for q in candidates:
            detour=float(np.linalg.norm(q-x)+np.linalg.norm(goal-q)-length)
            if detour>self.options.max_detour_m or np.linalg.norm(q-x)<2 or np.linalg.norm(q-goal)<2:continue
            channels,net,detail=self.extra_bundle(q)
            score=detour/5.+net
            if channels and score < -self.options.min_saving_s and (best is None or score<best[0]):best=(score,q,channels,detail,detour)
        if best is None:return False
        score,q,channels,detail,detour=best
        self.log(dict(event='information_waypoint',point=q.tolist(),from_point=x.tolist(),goal=goal.tolist(),channels=channels,estimated_delta_s=score,detour_m=detour,predictions=detail))
        self.stats['information_waypoints']+=1;self.execute_bundle(q,channels)
        return True

    def localize(self,ch):
        poor=0
        for step in range(18):
            if ch not in self.known:return
            p=self.known[ch];c,r=circle(p);q=clear_point(p,self.position)
            if q is not None:self.clear(ch,q);return
            if poor or self._poor.get(ch,0) or step>=3:
                q=c;channels=[];detail=[];self.stats['center_fallbacks']+=1;mode='center_fallback'
            else:
                if self.options.dynamic_placement:
                    candidates=sensor_candidates(p,self.position)
                    # Include other-target geometry: genuinely joint sensing position choices.
                    others=sorted((np.linalg.norm(circle(pp)[0]-c),j) for j,pp in self.known.items() if j!=ch)[:2]
                    for _,j in others:
                        cj=circle(self.known[j])[0];candidates.append((c+cj)/2.)
                else:candidates=[c,next_measure(p,self.position,'lookahead',self.config.lateral)]
                candidates=[q for q in candidates if np.max(np.linalg.norm(p-q,axis=1))<=999.5 and all(np.linalg.norm(q-v)>1. for v in self._visited.get(ch,[]))]
                # All these scores already include benefits for other channels.
                ranked=[]
                for q in candidates:
                    prediction=self.prediction(ch,q)
                    channels,net,details=self.extra_bundle(q,exclude=ch)
                    move=float(np.linalg.norm(q-self.position))/5.
                    detection=5.+float(ch!=self.channel)
                    score=move+detection+self.options.future_weight*prediction['future']-self.options.lambda_info*prediction['gain']+net
                    ranked.append((score,q,channels,details,dict(move_s=move,detection_s=detection,future_s=prediction['future'],information_gain=prediction['gain'],extras_net_s=net)))
                self.stats['candidates']+=len(ranked)
                if not ranked:q=c;channels=[];detail=[];mode='center_fallback';self.stats['center_fallbacks']+=1
                else:
                    ranked.sort(key=lambda z:z[0]);score,q,channels,detail,components=ranked[0];mode='joint_active'
                    self.stats['dynamic_actions']+=int(self.options.dynamic_placement)
                    self.log(dict(event='joint_action',channel=ch,point=q.tolist(),channels=[ch]+channels,score_s=score,components=components,candidate_count=len(ranked),radius_m=r,predictions=detail))
            self.log(dict(event='localize',channel=ch,point=q.tolist(),radius_m=r,mode=mode))
            self.execute_bundle(q,channels,primary=ch)
            if ch in self.known:poor+=circle(self.known[ch])[1]>.8*r
        raise RuntimeError('Localization safety limit exceeded')

    def run(self):
        """Independent decision loop. Coverage/stop/fallback contracts match champion.

        Nominal open route supplies a continuation cost, not a compulsory next
        sensing location: information actions may precede either anchor type.
        """
        started=time.monotonic();ent=self.call('/enter');self.deadline=time.monotonic()+max(0.,ent['remaining_real_duration_s']-5.)
        rotation=self.config.rotation;nodes={i:q for i,q in enumerate(stations(self.config.rho,rotation))};cells=sectors(rotation)
        try:
            self.scan(self.position.copy())
            if self.config.auto_rotation:
                points0=[circle(p)[0] for p in self.known.values()];choices=[]
                for rot in np.arange(12)*math.pi/36:
                    points=points0+list(stations(self.config.rho,rot));order=route_order(self.position,points,True)
                    length=sum(np.linalg.norm(points[j]-(self.position if k==0 else points[order[k-1]])) for k,j in enumerate(order));choices.append((length,rot))
                rotation=min(choices)[1];nodes={i:q for i,q in enumerate(stations(self.config.rho,rotation))};cells=sectors(rotation)
            for iteration in range(150):
                if len(self.cleared)==16:self.reason='count_upper_bound';break
                if self.remaining.is_empty:self.unknown.clear()
                if not self.known and not self.unknown:self.reason='continuous_coverage_and_all_found_cleared';break
                search=[(i,q) for i,q in nodes.items() if not self.remaining.intersection(cells[i] if self.config.sector_pruning else cover_disk(q)).is_empty] if self.unknown else []
                targets=sorted(self.known)
                objects=[('target',ch,circle(self.known[ch])[0]) for ch in targets]+[('search',i,q) for i,q in search]
                if not objects:raise RuntimeError('Coverage incomplete but no planned search point')
                points=[o[2] for o in objects]
                if self.config.flexible_stations:
                    order,coords=flexible_route(self.position,points,set(range(len(targets),len(objects))),self.config.improve_route)
                    objects=[(kind,key,coords[i]) for i,(kind,key,_) in enumerate(objects)]
                else:order=route_order(self.position,points,self.config.improve_route)
                kind,key,q=objects[order[0]]
                # Bounded insertions: cannot starve coverage or target completion.
                for _ in range(self.options.max_insertions):
                    if not self.information_step(q):break
                if kind=='search':self.scan(q);nodes.pop(key)
                else:
                    self.localize(key)
                    if self.config.policy=='adaptive' and self.unknown and self.remaining.intersection(cover_disk(self.position)).area>=self.config.opportunistic_area:self.scan(self.position.copy())
            else:raise RuntimeError('Global safety limit exceeded')
        except Exception as exc:self.reason='incomplete: '+type(exc).__name__+': '+str(exc)
        try:self.call('/exit')
        except Exception as exc:self.reason+='; exit_unconfirmed: '+str(exc)
        complete=self.reason in ('count_upper_bound','continuous_coverage_and_all_found_cleared')
        return dict(source='policy_observations',policy='B',config=asdict(self.config),options=asdict(self.options),complete=complete,stop_reason=self.reason,
                    cleared_count=len(self.cleared),cleared_channels=sorted(self.cleared),virtual_time_s=self.virtual_time,average_time_s=self.virtual_time/len(self.cleared) if self.cleared else None,
                    program_time_s=time.monotonic()-started,move_m=self.move_m,measure_count=self.measure_count,switch_count=self.switches,clear_count=self.clear_count,failed_clears=self.failed_clears,
                    remaining_area_m2=self.remaining.area,actions=self.actions,scan_count=len(self.scan_points),mechanisms=self.stats)
