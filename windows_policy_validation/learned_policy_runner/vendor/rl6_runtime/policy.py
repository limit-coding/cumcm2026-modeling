"""Six decision layers; geometry certificates remain hard constraints.

No simulator, seed, hidden count, true position or direction is available here.
"""
from dataclasses import asdict
import copy,math,time
import numpy as np
from shapely.geometry import Polygon
from shapely.errors import GEOSException
from .numerics import ConservativeCertificate
from combo35 import ComboCandidate
from geometry4 import (circle,pair_probes,clip,bearing_clip,ring_plan,mesh,route_multistart,route_order,optical_grid)
from improvements import closest_clear

PHASES=('plan','route','local','share','commit','scan')
FEATURES=('known','unknown','cleared','remaining','measurements','elapsed','position_radius','same_channel',
          'rank','default','move','endpoint_move','radius','area','extent','thinness','steps','history',
          'fraction','second_leg','bound','predicted_radius','predicted_area','clear_fraction','nearby_targets',
          'nearest_other','nearest_search','nearest_scan','path_cost','path_delta','coverage_gain','scan_cost',
          'action_cost','option_value','positive_count','silence_count','last_shrink','mean_radius','min_radius',
          'max_radius','known_spread','direction_cos','direction_sin','radial_cos','radial_sin','rotation',
          'target','search','pair','center','optical','single','skip','extra','finish','aggressive',
          *PHASES)
DIM=len(FEATURES)

class ZeroActor:
    def select(self,phase,features):return 0

class Expanded4(ComboCandidate):
    def __init__(self,*args,actor=None,**kwargs):
        super().__init__(*args,refinement='fraction35',**kwargs)
        self.actor=actor or ZeroActor();self.transitions=[];self.decision_counts={p:0 for p in PHASES}
        self.decision_counts.update({'changed_'+p:0 for p in PHASES})
        self.positive_count={};self.silence_count={};self.last_shrink={};self._pending=[];self._in_commit=False
        self.cert=ConservativeCertificate(general=self.config.search=='ring')
        self.geometry_fallbacks=dict(prospective=0,intersection=0)

    def measure(self,ch,q):
        before=circle(self.known[ch])[1] if ch in self.known else None
        result=super().measure(ch,q)
        if result=='direction':self.positive_count[ch]=self.positive_count.get(ch,0)+1
        if result=='no_signal':self.silence_count[ch]=self.silence_count.get(ch,0)+1
        if before and ch in self.known:self.last_shrink[ch]=1-circle(self.known[ch])[1]/before
        return result

    def context(self,phase):
        radii=[circle(p)[1] for p in self.known.values()]
        centers=np.array([circle(p)[0] for p in self.known.values()])
        return dict(known=len(self.known)/16,unknown=len(self.unknown)/20,cleared=len(self.cleared)/16,
                    remaining=self.cert.remaining.area/(math.pi*1800**2),measurements=self.measure_count/500,
                    elapsed=self.virtual_time/10000,position_radius=np.linalg.norm(self.position)/2000,
                    mean_radius=np.mean(radii)/1000 if radii else 0,min_radius=min(radii,default=0)/1000,
                    max_radius=max(radii,default=0)/1000,known_spread=np.mean(np.linalg.norm(centers-centers.mean(axis=0),axis=1))/2000 if len(centers)>1 else 0,
                    **{phase:1})

    def feature(self,context,kind,q=None,ch=None,**extra):
        d=dict(context);q=self.position if q is None else np.asarray(q)
        rel=q-self.position;distance=float(np.linalg.norm(rel));d.update(move=distance/2000,action_cost=distance/5/400,
                  same_channel=float(ch==self.channel),nearest_scan=min((np.linalg.norm(q-p) for p in self.scan_points),default=0)/2000,
                  nearest_search=min((np.linalg.norm(q-p) for p in self._pending),default=0)/2000)
        other=[circle(p)[0] for k,p in self.known.items() if k!=ch]
        d.update(nearest_other=min((np.linalg.norm(q-p) for p in other),default=0)/2000,
                 nearby_targets=sum(np.linalg.norm(q-p)<400 for p in other)/16)
        radial=math.atan2(q[1],q[0]);direction=math.atan2(rel[1],rel[0])
        d.update(radial_cos=math.cos(radial),radial_sin=math.sin(radial),direction_cos=math.cos(direction-radial),direction_sin=math.sin(direction-radial))
        if kind in FEATURES:d[kind]=1
        if ch in self.known:
            poly=self.known[ch];c,r=circle(poly);area=Polygon(poly).area
            d.update(radius=r/1000,area=area/1e6,extent=np.linalg.norm(np.ptp(poly,axis=0))/2000,
                     thinness=area/(math.pi*r*r+1e-6),steps=self.local_steps.get(ch,0)/12,history=len(self.history.get(ch,[]))/30,
                     positive_count=self.positive_count.get(ch,0)/15,silence_count=self.silence_count.get(ch,0)/15,
                     last_shrink=self.last_shrink.get(ch,0),clear_fraction=min(1,math.pi*400/max(area,1)),
                     endpoint_move=np.linalg.norm(q-c)/2000)
            if np.linalg.norm(q-c)>1:
                angle=math.degrees(math.atan2(c[1]-q[1],c[0]-q[0]));child=bearing_clip(poly,q,angle)
                if len(child)>=3:
                    d.update(predicted_radius=circle(child)[1]/max(r,1),predicted_area=Polygon(child).area/max(area,1))
        d.update(extra)
        vector=np.array([float(d.get(k,0)) for k in FEATURES],np.float32)
        assert np.isfinite(vector).all()
        return np.clip(vector,-20,20)

    def choose(self,phase,features,labels):
        xx=np.asarray(features,np.float32);index=int(self.actor.select(phase,xx));assert 0<=index<len(xx)
        self.transitions.append(dict(features=xx,action=index,phase=phase,time=self.virtual_time,cleared=len(self.cleared),labels=labels))
        self.decision_counts[phase]+=1;self.decision_counts['changed_'+phase]+=int(index!=0)
        self.log(dict(event='expanded_decision',phase=phase,action=index,label=labels[index],candidates=labels,virtual_time_s=self.virtual_time))
        return index

    def action_point(self,ch):
        poly=self.known[ch];c,r=circle(poly);q=closest_clear(poly,self.position)
        if q is not None:return q
        if self.local_steps.get(ch,0)>=12:return optical_grid(poly,self.position,bearing=self.anchors[ch][1])[0]
        if r<=self.config.optical_threshold and not any(np.linalg.norm(c-p)<.01 for p in self.optical_attempts.get(ch,[])):return c
        anchor,angle=self.anchors[ch]
        try:probes,*_=pair_probes(poly,anchor,angle,.35)
        except RuntimeError:probes,*_=pair_probes(poly,anchor,angle,.4)
        return min(probes,key=lambda q:np.linalg.norm(q-self.position))

    def select_plan(self):
        rotations=[0.,math.pi/12,-math.pi/12,math.pi/6,-math.pi/6,math.pi/4,math.pi/2]
        options=[];features=[];context=self.context('plan');basecost=None
        for i,rotation in enumerate(rotations):
            plan=ring_plan(self.config.inner_n,self.config.outer_n,self.config.inner_radius,self.config.outer_radius,rotation)
            pts=plan[0];path=route_multistart(self.position,list(pts[1:]),self.config.route_starts)
            route=[self.position]+[pts[1:][j] for j in path];cost=sum(np.linalg.norm(b-a) for a,b in zip(route,route[1:]))/5
            if basecost is None:basecost=cost
            centers=[circle(p)[0] for p in self.known.values()]
            near=sum(min(np.linalg.norm(pts-c,axis=1)) for c in centers)/max(1,len(centers))
            options.append(plan);features.append(self.feature(context,'search',pts[1:][path[0]],default=float(i==0),rank=i/7,
                                  rotation=rotation/math.pi,path_cost=cost/5000,path_delta=(cost-basecost)/500,option_value=near/1000))
        i=self.choose('plan',features,[f'rotation:{r:.9f}' for r in rotations]);self.config.rotation=rotations[i]
        return options[i]

    def select_route(self,objects):
        points=[o[2] for o in objects];order=route_multistart(self.position,points,self.config.route_starts)
        if len(order)<2:return order[0]
        proxies=[self.action_point(key) if kind=='target' else q for kind,key,q in objects]
        distances=[np.linalg.norm(q-self.position) for q in proxies]
        # Keep the original route first, but expose alternatives chosen by several public criteria.
        candidates=list(order[:4])+list(np.argsort(distances)[:4])
        for kind in ('target','search'):
            ids=[j for j,o in enumerate(objects) if o[0]==kind];candidates+=sorted(ids,key=lambda j:distances[j])[:2]
        candidates=list(dict.fromkeys(int(j) for j in candidates))
        context=self.context('route');features=[];basepath=[self.position]+[points[j] for j in order]
        basecost=sum(np.linalg.norm(a-b) for a,b in zip(basepath,basepath[1:]))/5
        for rank,j in enumerate(candidates):
            kind,key,q=objects[j];remaining=[k for k in order if k!=j];route=[self.position,proxies[j]]+[points[k] for k in remaining]
            cost=sum(np.linalg.norm(a-b) for a,b in zip(route,route[1:]))/5
            features.append(self.feature(context,kind,proxies[j],key if kind=='target' else None,default=float(rank==0),rank=order.index(j)/max(1,len(order)-1),
                                path_cost=cost/5000,path_delta=(cost-basecost)/500,scan_cost=(6*len(self.unknown)-int(self.channel in self.unknown))/120 if kind=='search' else 0))
        i=self.choose('route',features,[f'{objects[j][0]}:{objects[j][1]}' for j in candidates]);return candidates[i]

    def localize(self,ch):
        if ch not in self.known:return
        poly=self.known[ch];center,radius=circle(poly);step=self.local_steps.get(ch,0)
        if closest_clear(poly,self.position) is not None or step>=12:return super().localize(ch)
        anchor,angle=self.anchors[ch]
        options=[('baseline',.35,self.action_point(ch),False,None)]
        for fraction in (.15,.25,.35,.45,.55,.7):
            try:
                probes,e,cut,bound=pair_probes(poly,anchor,angle,fraction);probes.sort(key=lambda q:np.linalg.norm(q-self.position))
            except RuntimeError:continue
            if fraction!=.35 or radius<=self.config.optical_threshold:options.append(('pair',fraction,probes[0],False,(probes,e,cut,bound)))
            if fraction in (.35,.55):options.append(('pair',fraction,probes[1],True,(probes[::-1],e,cut,bound)))
            if fraction==.35:options.append(('single',fraction,probes[0],False,(probes,e,cut,bound)))
        if not any(np.linalg.norm(center-q)<5 for q in self.history.get(ch,[])):options.append(('center',0,center,False,None))
        if radius<=150 and not any(np.linalg.norm(center-q)<.01 for q in self.optical_attempts.get(ch,[])):options.append(('optical',0,center,False,None))
        context=self.context('local');features=[]
        for i,(kind,fraction,q,reverse,payload) in enumerate(options):
            basekind=('optical' if radius<=self.config.optical_threshold and not any(np.linalg.norm(center-p)<.01 for p in self.optical_attempts.get(ch,[])) else 'pair') if kind=='baseline' else kind
            second=bound=0
            if payload:second=np.linalg.norm(payload[0][1]-payload[0][0]);bound=payload[3]
            elif basekind=='pair':
                try:pp,_,_,bound=pair_probes(poly,anchor,angle,.35)
                except RuntimeError:pp,_,_,bound=pair_probes(poly,anchor,angle,.4)
                second=np.linalg.norm(pp[1]-pp[0])
            features.append(self.feature(context,basekind,q,ch,default=float(i==0),fraction=fraction,
                          second_leg=second/1000,bound=bound/1000,option_value=float(reverse),
                          action_cost=(np.linalg.norm(q-self.position)/5+5+(ch!=self.channel)+(second/5+5)/2*(basekind=='pair'))/400))
        choice=self.choose('local',features,[f'{k}:{f}:reverse{int(rev)}' for k,f,q,rev,payload in options])
        kind,fraction,q,reverse,payload=options[choice]
        if kind=='baseline':return super().localize(ch)
        self.local_steps[ch]=step+1
        if kind=='optical':self.clear(ch,q,False)
        elif kind in ('center','single'):self.measure(ch,q)
        else:
            probes,e,cut,bound=payload;kinds=[]
            for q in probes:
                observed=self.measure(ch,q);kinds.append(observed)
                if observed!='no_signal':break
            if kinds==['no_signal','no_signal']:
                self.known[ch]=clip(poly,e,float(e@anchor+cut));assert len(self.known[ch])
                self.pair_negative_cuts+=1
        self.log(dict(event='local',channel=ch,expanded_option=kind,step=step))
        if self.config.share:self.share(self.position.copy(),exclude=ch)

    def share(self,q,exclude=None):
        eligible=[];aggressive=[]
        for ch in sorted(self.known):
            if ch==exclude:continue
            poly=self.known[ch];c,r=circle(poly)
            if r<30 or np.linalg.norm(c-q)<30 or np.max(np.linalg.norm(poly-q,axis=1))>1499:continue
            if any(np.linalg.norm(q-p)<.01 for p in self.history.get(ch,[])):continue
            angle=math.degrees(math.atan2(c[1]-q[1],c[0]-q[0]));rr=circle(bearing_clip(poly,q,angle))[1]
            if rr<.5*r and r-rr>35:eligible.append(ch)
            if rr<.75*r and r-rr>20:aggressive.append((ch,r-rr))
        if not eligible and not aggressive:return
        ranked=[ch for ch,gain in sorted(aggressive,key=lambda x:-x[1])]
        options=[eligible,[],[self.channel] if self.channel in ranked else [],ranked[:1],ranked[:2],ranked]
        context=self.context('share');features=[]
        for i,channels in enumerate(options):
            gain=sum(circle(self.known[ch])[1] for ch in channels)
            features.append(self.feature(context,'skip' if not channels else ('aggressive' if i==5 else 'target'),q,
                         default=float(i==0),option_value=len(channels)/16,action_cost=(6*len(channels)-int(self.channel in channels))/100,
                         radius=gain/1000))
        choice=self.choose('share',features,['original','skip','current','best1','best2','expanded'])
        if choice==0:return super().share(q,exclude)
        for ch in options[choice]:
            if ch in self.known:self.measure(ch,q)

    def commit(self,ch):
        if ch not in self.known:return
        q=self.action_point(ch);context=self.context('commit')
        features=[self.feature(context,'skip' if n==0 else ('finish' if n==12 else 'extra'),q,ch,default=float(i==0),option_value=n/12)
                  for i,n in enumerate((0,1,3,12))]
        i=self.choose('commit',features,['yield','extra1','extra3','finish']);n=(0,1,3,12)[i]
        for _ in range(n):
            if ch not in self.known:break
            self.localize(ch)

    def optional_scan(self):
        if not self.unknown:return
        q=self.position.copy();distance=min((np.linalg.norm(q-p) for p in self.scan_points),default=0)
        if distance<100:return
        trial=copy.deepcopy(self.cert);trial.add(q)
        if trial.last_update_rejected:
            self.geometry_fallbacks['prospective']+=1
            self.log(dict(event='coverage_numerical_fallback',operation='prospective_scan',point=q.tolist(),error=trial.last_error))
            return
        gain=self.cert.remaining.area-trial.remaining.area
        context=self.context('scan');common=dict(coverage_gain=gain/(math.pi*1800**2),scan_cost=(6*len(self.unknown)-int(self.channel in self.unknown))/120)
        features=[self.feature(context,kind,q,default=float(i==0),**common) for i,kind in enumerate(('skip','search'))]
        if self.choose('scan',features,['skip','scan_here']):self.scan(q)

    def covered(self,part):
        try:return self.cert.remaining.intersection(part).is_empty
        except GEOSException as exc:
            self.geometry_fallbacks['intersection']+=1
            self.log(dict(event='coverage_numerical_fallback',operation='intersection',error=repr(exc)))
            return False

    def run(self):
        started=time.monotonic();pts=[];ent=self.call('/enter');self.deadline=time.monotonic()+max(0.,ent['remaining_real_duration_s']-5)
        try:
            # Origin scan is unchanged; the first learned decision can use its public observations.
            self.scan(self.position.copy());pts,tris,pieces=self.select_plan()
            nodes={i:q for i,q in enumerate(pts)};stars={i:[part for t,part in zip(tris,pieces) if i in t] for i in nodes}
            for it in range(300):
                if len(self.cleared)==16:self.reason='count_upper_bound';break
                visited={i for i,q in enumerate(pts) if any(np.linalg.norm(q-s)<1e-6 for s in self.scan_points)}
                structural=all(all(int(i) in visited for i in t) or self.covered(part) for t,part in zip(tris,pieces))
                if self.cert.remaining.is_empty or structural:self.unknown.clear()
                if not self.known and not self.unknown:self.reason='directional_triangle_certificate';break
                if self.config.prune:
                    for i in list(nodes):
                        if all(self.covered(tri) for tri in stars[i]):nodes.pop(i)
                for i in list(nodes):
                    if any(np.linalg.norm(nodes[i]-s)<1e-6 for s in self.scan_points):nodes.pop(i)
                objects=[('search',i,q) for i,q in nodes.items()] if self.unknown else []
                if self.config.policy!='baseline' or not objects:objects += [('target',ch,circle(p)[0]) for ch,p in sorted(self.known.items())]
                if not objects:raise RuntimeError('No nodes but coverage incomplete')
                self._pending=[q for kind,key,q in objects if kind=='search'];kind,key,q=objects[self.select_route(objects)]
                if kind=='search':self.scan(q);nodes.pop(key,None)
                else:
                    self.localize(key);self.commit(key)
                    if self.config.share:self.share(self.position.copy())
                    self.optional_scan()
            else:raise RuntimeError('Iteration cap')
        except Exception as exc:self.reason='incomplete: '+repr(exc)
        try:self.call('/exit')
        except Exception as exc:self.reason+='; exit_unconfirmed: '+str(exc)
        complete=self.reason in ('count_upper_bound','directional_triangle_certificate')
        return dict(source='policy_observations',config=asdict(self.config),complete=complete,stop_reason=self.reason,
              cleared_count=len(self.cleared),cleared_channels=sorted(self.cleared),virtual_time_s=self.virtual_time,
              average_time_s=self.virtual_time/max(1,len(self.cleared)),program_time_s=time.monotonic()-started,
              move_m=self.move_m,measure_count=self.measure_count,switch_count=self.switches,failed_clears=self.failed_clears,
              scan_count=len(self.scan_points),pair_negative_cuts=self.pair_negative_cuts,optical_fallbacks=self.optical_fallbacks,
              directional_silences=self.directional_silences,remaining_area_m2=self.cert.remaining.area,initial_mesh_nodes=len(pts),
              expanded_decisions=self.decision_counts,geometry_fallbacks=self.geometry_fallbacks|dict(actual_scan=self.cert.numerical_failures))
