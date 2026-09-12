"""Learn route ordering and sensing options from public belief-state features.

The actor cannot access simulator truth, map seed, true count or beam direction.
Geometry certificates and termination remain in the frozen Combo35 controller.
"""
import math
import numpy as np
from shapely.geometry import Polygon
from .network import Actor
from combo35 import ComboCandidate
from geometry4 import circle, pair_probes
from improvements import closest_clear
import controller4


class RL4(ComboCandidate):
    def __init__(self,*args,actor=None,learn_route=True,learn_local=True,**kwargs):
        super().__init__(*args,refinement='fraction35',**kwargs)
        self.actor=actor or Actor()
        self.learn_route=learn_route;self.learn_local=learn_local
        self.transitions=[]
        self.decision_counts={'route':0,'local':0,'nondefault_route':0,'nondefault_local':0}

    def context(self,phase,ch=None):
        return [float(phase=='route'),float(phase=='local'),len(self.known)/20,len(self.unknown)/20,
                len(self.cleared)/16,len(self.scan_points)/25,self.cert.remaining.area/(math.pi*1800**2),
                self.position[0]/2000,self.position[1]/2000,self.virtual_time/10000,self.measure_count/500,
                self.failed_clears/20,self.directional_silences/100,self.config.fraction,
                self.local_steps.get(ch,0)/12 if ch else 0,self.channel/20]

    def feature(self,context,kind,q,*,ch=None,radius=0,area=0,rank=0,fraction=0,first=False):
        relative=(np.asarray(q)-self.position)/1500
        row=list(context)+[float(kind==k) for k in ('target','search','pair','optical','center')]
        row += [float(relative[0]),float(relative[1]),float(np.linalg.norm(relative)),radius/1500,
                math.log1p(max(0,area))/17,rank/20,float(first),float(ch==self.channel),
                len(self.history.get(ch,[]))/12,fraction/.6,float(ch in self.known)]
        assert len(row)==32
        return np.clip(np.asarray(row,np.float32),-5,5)

    def choose(self,phase,features,priors,labels):
        features=np.asarray(features,np.float32)
        index,logp,value=self.actor.select(features,priors)
        self.transitions.append(dict(features=features,priors=np.asarray(priors,np.float32),action=index,
                                     logp=logp,value=value,time=self.virtual_time,cleared=len(self.cleared),phase=phase))
        self.decision_counts[phase]+=1
        self.decision_counts['nondefault_'+phase]+=int(index!=0)
        self.log(dict(event='rl_decision',phase=phase,action=index,label=labels[index],candidates=labels,
                      log_probability=logp,value=value,virtual_time_s=self.virtual_time))
        return index

    def route(self,original,position,points,starts=6):
        order=original(position,points,starts)
        if not self.learn_route or len(order)<=1:return order
        channels=sorted(self.known);offset=len(points)-len(channels)
        context=self.context('route');features=[];labels=[]
        for rank,index in enumerate(order):
            ch=channels[index-offset] if index>=offset else None
            radius=area=0
            if ch is not None:
                _,radius=circle(self.known[ch]);area=Polygon(self.known[ch]).area
            features.append(self.feature(context,'target' if ch is not None else 'search',points[index],
                                         ch=ch,radius=radius,area=area,rank=rank,first=rank==0))
            labels.append(f'target:{ch}' if ch is not None else f'search:{index}')
        selected=self.choose('route',features,[-min(12,1.6*r) for r in range(len(order))],labels)
        return [order[selected],*order[:selected],*order[selected+1:]]

    def localize(self,ch):
        if not self.learn_local or ch not in self.known or self.local_steps.get(ch,0)>=12:
            return super().localize(ch)
        poly=self.known[ch];center,radius=circle(poly)
        if closest_clear(poly,self.position) is not None:return super().localize(ch)
        context=self.context('local',ch);area=Polygon(poly).area
        options=[('baseline',.35,center)]
        anchor,angle=self.anchors[ch]
        for fraction in (.25,.35,.4,.5,.6):
            try:
                probes,_,_,_=pair_probes(poly,anchor,angle,fraction)
                q=min(probes,key=lambda q:np.linalg.norm(q-self.position))
                options.append(('pair',fraction,q))
            except RuntimeError:
                pass
        if radius<=100 and not any(np.linalg.norm(center-q)<.01 for q in self.optical_attempts.get(ch,[])):
            options.append(('optical',0,center))
        if radius>20 and not any(np.linalg.norm(center-q)<5 for q in self.history.get(ch,[])):
            options.append(('center',0,center))
        features=[self.feature(context,'pair' if kind=='baseline' else kind,q,ch=ch,radius=radius,
                               area=area,fraction=fraction,first=i==0) for i,(kind,fraction,q) in enumerate(options)]
        choice=self.choose('local',features,[0]+[-2.2]*(len(options)-1),[f'{k}:{f}' for k,f,_ in options])
        kind,fraction,q=options[choice]
        if kind=='baseline':return super().localize(ch)
        if kind in ('center','optical'):
            self.local_steps[ch]=self.local_steps.get(ch,0)+1
            if kind=='center':self.measure(ch,q)
            else:self.clear(ch,q,False)
            # No geometric exclusion follows one directional silence or one failed optical action.
            self.log(dict(event='local',channel=ch,rl_option=kind))
            if self.config.share:self.share(self.position.copy(),exclude=ch)
            return
        old_fraction,old_threshold=self.config.fraction,self.config.optical_threshold
        self.config.fraction=fraction;self.config.optical_threshold=0
        try:return super().localize(ch)
        finally:self.config.fraction,self.config.optical_threshold=old_fraction,old_threshold

    def run(self):
        original=controller4.route_multistart
        controller4.route_multistart=lambda p,points,starts=6:self.route(original,p,points,starts)
        try:
            result=super().run()
        finally:
            controller4.route_multistart=original
        result['rl_decisions']=self.decision_counts.copy()
        return result
