"""Q4 local probe choices value the existing same-site channel-sharing policy."""
import bootstrap_cross
import probe_policy
from probe_policy import Probe4
from probe_prediction import hypotheses
from geometry4 import circle
from cross_prediction import choose_cross

BASELINE='base'
CANDIDATES=tuple(f'j{joint}_w{weight}' for joint in (0,1) for weight in (25,50,100))
VARIANTS=(BASELINE,'prior')+CANDIDATES

class Cross4(Probe4):
    def __init__(self,*args,research_variant=BASELINE,**kwargs):
        if research_variant not in VARIANTS:raise ValueError(research_variant)
        parent='base' if research_variant=='base' else ('travel' if research_variant.startswith('j0_') else 'joint_travel')
        super().__init__(*args,research_variant=parent,**kwargs)
        self.cross_variant=research_variant
        self.cross_stats=dict(scored_choices=0,context_targets=0,nonzero_credits=0,endpoint_changes=0,equidistant_changes=0,fallbacks=0)
        if research_variant in CANDIDATES:self.cross_weight=int(research_variant.split('_w')[1])/100.

    def localize(self,ch):
        if self.cross_variant not in CANDIDATES:return super().localize(ch)
        original=probe_policy.choose
        def shared(poly,position,anchor,angle,fraction,positive,negative,mode):
            others=[]
            if self.config.share:
                for key,p in sorted(self.known.items()):
                    if key==ch:continue
                    c,r=circle(p)
                    if r<30:continue
                    pos=self.positive_points.get(key,[]);neg=self.negative_points.get(key,[])
                    others.append((key,p,c,r,self.history.get(key,[]),pos,neg,hypotheses(p,pos,neg)))
            chosen=choose_cross(poly,position,anchor,angle,fraction,positive,negative,others,self.cross_weight)
            if chosen is None:
                self.cross_stats['fallbacks']+=1
                return original(poly,position,anchor,angle,fraction,positive,negative,mode)
            d=chosen[-1];self.cross_stats['scored_choices']+=1;self.cross_stats['context_targets']+=len(others)
            self.cross_stats['nonzero_credits']+=int(abs(d['shared_proxy_s'])>1e-9)
            self.cross_stats['endpoint_changes']+=int(d['differs_default_endpoint'])
            self.cross_stats['equidistant_changes']+=int(d['differs_default_endpoint'] and d['equal_distance_pair'])
            return chosen
        probe_policy.choose=shared
        try:return super().localize(ch)
        finally:probe_policy.choose=original

    def run(self):
        result=super().run();result.update(cross_variant=self.cross_variant,cross_stats=self.cross_stats);return result
