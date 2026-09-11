"""Risk-controlled sensing candidates; only public observations are available."""
import bootstrap_risk
import math
import numpy as np
from research_policy4 import Research4
from policies import Active4,shared_measurements
from geometry3 import DOMAIN,bearing_clip,circle
from geometry4 import pair_probes,clip,optical_grid
from improvements import closest_clear

OPTIONS={f'{gate}_{share}':dict(gate=gate,share=share=='share')
         for gate in ('end','late','trust50','trust150','penalty','robust')
         for share in ('base','share')}
VARIANTS=['q4_combo','s4_probe_share',*OPTIONS]

class Risk4(Research4):
    def __init__(self,*args,research_variant='trust50_share',**kwargs):
        super().__init__(*args,research_variant='q4_combo',**kwargs)
        self.risk_variant=research_variant
        self.opt=OPTIONS.get(research_variant,{})
        self.risk_stats=dict(active=0,gated=0,trust_rejected=0,baseline_choices=0)
        self.probe_choices=[]

    def share(self,q,exclude=None):
        if self.opt.get('share') or self.risk_variant=='s4_probe_share':
            return shared_measurements(self,q,.7,1499,exclude)
        return super().share(q,exclude)

    def localize(self,ch):
        if self.risk_variant=='q4_combo':return super().localize(ch)
        if self.risk_variant=='s4_probe_share':return Active4.probe_step(self,ch)
        gate=self.opt['gate']
        enabled=(not self.unknown if gate=='end' else self.cert.remaining.area<=.25*DOMAIN.area if gate=='late' else True)
        if not enabled:
            self.risk_stats['gated']+=1
            return super().localize(ch)
        return self.probe_step(ch)

    def positive_score(self,poly,q):
        center=circle(poly)[0]
        if self.opt['gate']=='robust':
            inds=np.linspace(0,len(poly)-1,min(6,len(poly)),dtype=int)
            locations=[center,*poly[inds]];errors=(-1.,0.,1.)
        else:locations=[center];errors=(0.,)
        values=[]
        for point in locations:
            if np.linalg.norm(point-q)<=1e-9:continue
            angle=math.degrees(math.atan2(point[1]-q[1],point[0]-q[0]))
            for error in errors:
                child=bearing_clip(poly,q,angle+error)
                if len(child)>=3:values.append(circle(child)[1])
        return max(values,default=circle(poly)[1])

    def probe_step(self,ch):
        poly=self.known[ch];c,r=circle(poly)
        q=closest_clear(poly,self.position)
        if q is not None:self.clear(ch,q);return
        step=self.local_steps.get(ch,0);self.local_steps[ch]=step+1
        if step>=12:
            self.optical_fallbacks+=1
            for q in optical_grid(poly,self.position,bearing=self.anchors[ch][1]):
                if self.clear(ch,q,False):return
            raise RuntimeError('Finite optical cover failed')
        if r<=self.config.optical_threshold and not any(np.linalg.norm(c-p)<.01 for p in self.optical_attempts.get(ch,[])):
            self.clear(ch,c,False);return
        anchor,angle=self.anchors[ch]
        base,_,_,_=pair_probes(poly,anchor,angle,self.config.fraction)
        base.sort(key=lambda q:np.linalg.norm(q-self.position))
        gate=self.opt['gate'];options=[]
        limit=50. if gate=='trust50' else 150. if gate in ('trust150','robust') else math.inf
        for fraction in (.25,.4,.55,.7):
            try:probes,e,cut,bound=pair_probes(poly,anchor,angle,fraction)
            except RuntimeError:continue
            probes.sort(key=lambda q:np.linalg.norm(q-self.position))
            deviation=float(np.linalg.norm(probes[0]-base[0]))
            if deviation>limit:
                self.risk_stats['trust_rejected']+=1;continue
            positive=max(self.positive_score(poly,q) for q in probes)
            child=clip(poly,e,float(e@anchor+cut));negative=circle(child)[1] if len(child)>=3 else 0.
            score=float(np.linalg.norm(probes[0]-self.position)+.35*np.linalg.norm(probes[1]-probes[0])+.7*max(positive,negative))
            if gate=='penalty':score+=.5*deviation
            options.append((score,fraction,probes,e,cut,bound,deviation))
        if not options:raise RuntimeError('No certified candidate including baseline')
        _,fraction,probes,e,cut,bound,deviation=min(options,key=lambda a:a[0])
        self.risk_stats['active']+=1;self.risk_stats['baseline_choices']+=int(fraction==self.config.fraction)
        self.probe_choices.append(fraction)
        kinds=[]
        for q in probes:
            kinds.append(self.measure(ch,q))
            if kinds[-1]!='no_signal':break
        if kinds==['no_signal','no_signal']:
            self.known[ch]=clip(poly,e,float(e@anchor+cut));self.pair_negative_cuts+=1
            if not len(self.known[ch]):raise RuntimeError('Empty paired-silence region')
        self.log(dict(event='local',channel=ch,step=step,results=kinds,
            paired_cut=kinds==['no_signal','no_signal'],fraction=fraction,
            probe_radius_bound_m=float(bound),baseline_deviation_m=deviation,risk_gate=gate))
        if self.config.share:self.share(self.position.copy(),exclude=ch)

    def run(self):
        r=super().run();r.update(risk_variant=self.risk_variant,risk_options=self.opt,risk_stats=self.risk_stats,probe_choices=self.probe_choices)
        return r
