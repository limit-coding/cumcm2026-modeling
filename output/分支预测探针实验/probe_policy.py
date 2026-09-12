"""Branch-aware certified pair selection, with unchanged public safe fallback."""
import bootstrap_probe
import numpy as np
from joint_policy import Joint4
from geometry4 import circle,clip,optical_grid,pair_probes
from improvements import closest_clear
from probe_prediction import choose

BASELINE='base'
CANDIDATES=('legacy','order','travel','task','joint_travel','joint_task')
VARIANTS=(BASELINE,'joint')+CANDIDATES

class Probe4(Joint4):
    def __init__(self,*args,research_variant=BASELINE,**kwargs):
        if research_variant not in VARIANTS:raise ValueError(research_variant)
        parent='joint2_256' if research_variant.startswith('joint') else 'base'
        super().__init__(*args,research_variant=parent,**kwargs)
        self.probe_variant=research_variant
        self.probe_stats=dict(choices=0,fallbacks=0,reordered=0,fraction_changed=0)

    def localize(self,ch):
        if self.probe_variant in ('base','joint'):return super().localize(ch)
        self.refine_joint(ch)
        if ch not in self.known:return
        step=self.local_steps.get(ch,0)
        poly=self.known[ch];c,r=circle(poly)
        q=closest_clear(poly,self.position)
        # Let the unchanged controller handle certified clearing and optical cases.
        if q is not None or step>=12 or (r<=self.config.optical_threshold and not any(np.linalg.norm(c-p)<.01 for p in self.optical_attempts.get(ch,[]))):
            return super().localize(ch)
        anchor,angle=self.anchors[ch]
        mode=self.probe_variant.removeprefix('joint_')
        chosen=choose(poly,self.position,anchor,angle,self.config.fraction,self.positive_points.get(ch,[]),self.negative_points.get(ch,[]),mode)
        if chosen is None:
            self.probe_stats['fallbacks']+=1;return super().localize(ch)
        self.local_steps[ch]=step+1
        score,fraction,probes,e,cut,bound,detail=chosen
        self.probe_stats['choices']+=1
        self.probe_stats['reordered']+=int(np.linalg.norm(probes[0]-self.position)>np.linalg.norm(probes[1]-self.position)+1e-8)
        self.probe_stats['fraction_changed']+=int(abs(fraction-self.config.fraction)>1e-9)
        kinds=[]
        for q in probes:
            kinds.append(self.measure(ch,q))
            if kinds[-1]!='no_signal':break
        if kinds==['no_signal','no_signal']:
            self.known[ch]=clip(poly,e,float(e@anchor+cut));self.pair_negative_cuts+=1
            if not len(self.known[ch]):raise RuntimeError('Empty paired-silence region')
        self.refine_joint(ch)
        self.log(dict(event='local',channel=ch,step=step,results=kinds,paired_cut=kinds==['no_signal','no_signal'],fraction=fraction,probe_radius_bound_m=float(bound),prediction=detail,predicted_score=float(score)))
        if self.config.share:self.share(self.position.copy(),exclude=ch)
        self.refine_joint(ch)

    def run(self):
        r=super().run();r.update(probe_variant=self.probe_variant,probe_stats=self.probe_stats);return r
