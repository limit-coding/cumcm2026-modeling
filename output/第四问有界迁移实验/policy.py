"""Bounded Q3 mechanisms adapted to directional Q4; observations only.

Orientation quadrature ranks actions; it NEVER certifies reception, negative
distance cuts, clearing or coverage. Only the inherited exact rules do that.
"""
import bootstrap_q4transfer
import math
import numpy as np
from research_policy4 import Research4
from geometry4 import circle,pair_probes,clip,optical_grid,bearing_clip
from improvements import closest_clear
from reference_b import samples,predict,overhead

VARIANTS=tuple(f'd{d}j{j}i{i}' for d in range(2) for j in range(2) for i in range(2))
BASELINE='d0j0i0'

class Transfer4(Research4):
    def __init__(self,*args,research_variant=BASELINE,**kwargs):
        super().__init__(*args,research_variant='q4_combo',**kwargs)
        if research_variant not in VARIANTS:raise ValueError(research_variant)
        self.transfer_variant=research_variant
        self.dynamic,self.joint,self.info=(int(research_variant[k]) for k in (1,3,5))
        self.observations={};self.cache={}
        self.transfer_stats=dict(dynamic_pairs=0,shared_measurements=0,information_points=0,
                                 information_detour_m=0.,candidates=0)

    def measure(self,ch,q):
        kind=super().measure(ch,q)
        self.observations.setdefault(ch,[]).append((np.asarray(q).copy(),kind))
        self.cache.clear()
        return kind

    def hypotheses(self,ch):
        """Finite plausible (position, orientation) grid, plus omni hypothesis.

        Equal quadrature weights are a ranking convention, NOT an inferred
        frequency of directional sources. History includes silent observations.
        Discrete-grid emptiness falls back to no claimed information benefit.
        """
        key=('hypotheses',ch)
        if key in self.cache:return self.cache[key]
        points=samples(self.known[ch]);angles=np.arange(48)*2*math.pi/48
        normals=np.column_stack((np.cos(angles),np.sin(angles)))
        rows=[]
        for p in points:
            ok=np.ones(49,dtype=bool)
            for q,kind in self.observations.get(ch,[]):
                delta=q-p;within=np.linalg.norm(delta)<=1000.
                receive=np.r_[normals@delta>=-1e-10,True]&within
                ok &= receive if kind!='no_signal' else ~receive
            for k in np.flatnonzero(ok):rows.append((p,None if k==48 else normals[k]))
        self.cache[key]=rows
        return rows

    def branch_weights(self,ch,points):
        hypotheses=self.hypotheses(ch);out=np.zeros(len(points)+1)
        if not hypotheses:out[-1]=1.;return out
        for p,normal in hypotheses:
            for k,q in enumerate(points):
                delta=q-p
                if np.linalg.norm(delta)<=1000. and (normal is None or normal@delta>=-1e-10):
                    out[k]+=1.;break
            else:out[-1]+=1.
        return out/len(hypotheses)

    def prediction(self,ch,q):
        key=('prediction',ch,*map(float,q))
        if key not in self.cache:self.cache[key]=predict(self.known[ch],q,.25)
        return self.cache[key]

    def bundle(self,q,exclude=None):
        chosen=[];details=[]
        for ch,poly in sorted(self.known.items()):
            if ch==exclude:continue
            c,r=circle(poly)
            if r<=19.8 or np.max(np.linalg.norm(poly-q,axis=1))>999.5:continue
            if any(np.linalg.norm(q-p)<1. for p in self.history.get(ch,[])):continue
            delta=c-q
            if np.linalg.norm(delta)>5:
                central=bearing_clip(poly,q,math.degrees(math.atan2(delta[1],delta[0])))
                if len(central)<3 or circle(central)[1]>.85*r:continue
            received=float(self.branch_weights(ch,[q])[0])
            if received<=0:continue
            pred=self.prediction(ch,q)
            benefit=received*max(0.,overhead(poly)-pred['overhead'])
            fee=5.+float(ch!=self.channel)
            if benefit-fee>2.:
                chosen.append(ch);details.append(dict(channel=ch,benefit_s=benefit,fee_s=fee,visibility_proxy=received))
        if self.channel in chosen:chosen.remove(self.channel);chosen.insert(0,self.channel)
        return chosen,sum(d['fee_s']-d['benefit_s'] for d in details),details

    def share(self,q,exclude=None):
        if not self.joint:return super().share(q,exclude)
        channels,net,details=self.bundle(q,exclude)
        self.log(dict(event='directional_cost_share',point=q.tolist(),channels=channels,estimated_net_s=net,details=details))
        for ch in channels:
            if ch in self.known:
                self.measure(ch,q);self.transfer_stats['shared_measurements']+=1

    def information_step(self,goal):
        if not self.info or not self.known:return
        x=self.position.copy();goal=np.asarray(goal);leg=goal-x
        distance=float(np.linalg.norm(leg))
        if distance<2:return
        near=sorted(self.known,key=lambda ch:np.linalg.norm(circle(self.known[ch])[0]-x))[:3]
        candidates=[x.copy()]
        for ch in near:
            c,_=circle(self.known[ch]);t=np.clip(float((c-x)@leg)/max(1e-9,float(leg@leg)),0.,1.)
            candidates.append(x+t*leg)
            anchor,angle=self.anchors[ch]
            probes,_,_,_=pair_probes(self.known[ch],anchor,angle,self.config.fraction)
            candidates.extend(probes)
        ranked=[]
        for q in candidates:
            detour=max(0.,float(np.linalg.norm(q-x)+np.linalg.norm(goal-q)-distance))
            if detour>30.+1e-8 or np.linalg.norm(q-goal)<1.:continue
            channels,net,details=self.bundle(q)
            if channels and detour/5.+net < -2.:
                ranked.append((detour/5.+net,q,channels,detour,details))
        if ranked:
            score,q,channels,detour,details=min(ranked,key=lambda z:z[0])
            self.log(dict(event='bounded_information',point=q.tolist(),goal=goal.tolist(),detour_m=detour,estimated_net_s=score,details=details))
            for ch in channels:
                if ch in self.known:self.measure(ch,q)
            self.transfer_stats['information_points']+=1
            self.transfer_stats['information_detour_m']+=detour

    def scan(self,q):
        self.information_step(q)
        return super().scan(q)

    def select_pair(self,ch,poly):
        anchor,angle=self.anchors[ch]
        base=pair_probes(poly,anchor,angle,self.config.fraction)
        base[0].sort(key=lambda q:np.linalg.norm(q-self.position))
        if not self.dynamic:return base
        span=float(np.ptp((poly-anchor)@base[1]));delta=min(.15,30./max(1e-8,span))
        fractions=[self.config.fraction,self.config.fraction-delta,self.config.fraction+delta]
        ranked=[]
        for fraction in fractions:
            try:pair,e,cut,bound=pair_probes(poly,anchor,angle,fraction)
            except RuntimeError:continue
            pair.sort(key=lambda q:np.linalg.norm(q-self.position))
            # Bound displacement of corresponding signed endpoints, not order.
            if max(min(np.linalg.norm(q-b) for b in base[0]) for q in pair)>30.+1e-7:continue
            weights=self.branch_weights(ch,pair)
            negative=clip(poly,e,float(e@anchor+cut))
            if len(negative)<3:continue
            nc,_=circle(negative)
            future=[self.prediction(ch,q)['future'] for q in pair]
            future.append(float(np.linalg.norm(pair[1]-nc))/5.+5.+overhead(negative))
            second=float(np.linalg.norm(pair[1]-pair[0]))/5.+5.
            branches=np.array([future[0],second+future[1],second+future[2]])
            score=float(np.linalg.norm(pair[0]-self.position))/5.+5.+float(ch!=self.channel)
            score+=.75*float(weights@branches)+.25*float(max(branches))
            ranked.append((score,(pair,e,cut,bound),fraction))
        self.transfer_stats['candidates']+=len(ranked)
        if not ranked:return base
        _,selected,fraction=min(ranked,key=lambda a:a[0])
        self.transfer_stats['dynamic_pairs']+=int(abs(fraction-self.config.fraction)>1e-10)
        return selected

    def localize(self,ch):
        if not (self.dynamic or self.info):return super().localize(ch)
        if ch not in self.known:return
        # One insertion before this macro-action; changes require fresh geometry.
        self.information_step(circle(self.known[ch])[0])
        if ch not in self.known:return
        if not self.dynamic:return super().localize(ch)
        step=self.local_steps.get(ch,0);self.local_steps[ch]=step+1
        poly=self.known[ch];c,r=circle(poly);q=closest_clear(poly,self.position)
        if q is not None:self.clear(ch,q);return
        if step>=12:
            self.optical_fallbacks+=1
            for q in optical_grid(poly,self.position,bearing=self.anchors[ch][1]):
                if self.clear(ch,q,False):return
            raise RuntimeError('Finite optical coverage failed')
        if r<=self.config.optical_threshold and not any(np.linalg.norm(c-p)<.01 for p in self.optical_attempts.get(ch,[])):
            self.clear(ch,c,False);return
        anchor,_=self.anchors[ch]
        probes,e,cut,bound=self.select_pair(ch,poly);kinds=[]
        for q in probes:
            kind=self.measure(ch,q);kinds.append(kind)
            if kind!='no_signal':break
        if kinds==['no_signal','no_signal']:
            self.known[ch]=clip(poly,e,float(e@anchor+cut))
            if not len(self.known[ch]):raise RuntimeError('Empty paired-silence set')
            self.pair_negative_cuts+=1;self.cache.clear()
        self.log(dict(event='local',channel=ch,step=step,paired_cut=kinds==['no_signal','no_signal'],
                      radius_before_m=r,probe_radius_bound_m=float(bound),results=kinds))
        if self.config.share:self.share(self.position.copy(),exclude=ch)

    def run(self):
        result=super().run();result.update(transfer_variant=self.transfer_variant,mechanisms=self.transfer_stats)
        return result
