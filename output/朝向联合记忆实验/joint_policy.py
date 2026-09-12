"""Exact Q4 controller plus persistent public orientation branches."""
import bootstrap_joint
import numpy as np
from shapely.geometry import Polygon
from geometry4 import circle
from orientation_policy import Orientation4
from joint_geometry import SectorBank

BASELINE='base'
CANDIDATES=tuple(f'joint{rounds}_{bins}' for rounds in (1,2) for bins in (64,128,256))
VARIANTS=(BASELINE,'fresh')+CANDIDATES

class Joint4(Orientation4):
    def __init__(self,*args,research_variant=BASELINE,**kwargs):
        if research_variant not in VARIANTS:raise ValueError(research_variant)
        super().__init__(*args,research_variant='eager_128' if research_variant=='fresh' else 'base',**kwargs)
        self.joint_variant=research_variant;self.banks={};self.joint_last={};self.joint_counts={}
        self.joint_stats=dict(projection_calls=0,active_calls=0,contractions=0,removed_area_m2=0.,sectors_examined=0,qualified_negative_uses=0,surviving_sector_sum=0)
        if research_variant in CANDIDATES:
            rounds,bins=research_variant.split('_');self.joint_rounds=int(rounds[-1]);self.joint_bins=int(bins)

    def refine_joint(self,ch):
        if self.joint_variant not in CANDIDATES or ch not in self.known or self.joint_counts.get(ch,0)>=48:return
        poly=self.known[ch]
        if circle(poly)[1]<=19.8:return
        positive=self.positive_points.get(ch,[]);negative=self.negative_points.get(ch,[])
        if not positive or not negative:return
        key=(poly.tobytes(),len(positive),len(negative))
        if self.joint_last.get(ch)==key:return
        bank=self.banks.setdefault(ch,SectorBank(self.joint_bins,self.joint_rounds))
        refined,stats=bank.update(poly,positive,negative)
        self.joint_stats['projection_calls']+=1
        if stats['active']:
            self.joint_counts[ch]=self.joint_counts.get(ch,0)+1
            self.joint_stats['active_calls']+=1
            self.joint_stats['sectors_examined']+=stats['sectors_examined']
            self.joint_stats['qualified_negative_uses']+=stats['qualified_negative_uses']
            self.joint_stats['surviving_sector_sum']+=stats['surviving_sectors']
        before=Polygon(poly).area;after=Polygon(refined).area
        if after<before-max(1e-6,1e-10*before):
            self.known[ch]=refined;self.joint_stats['contractions']+=1
            self.joint_stats['removed_area_m2']+=before-after
            self.log(dict(event='local',channel=ch,joint_projection=True,area_before_m2=before,area_after_m2=after,**stats))
        self.joint_last[ch]=(self.known[ch].tobytes(),len(positive),len(negative))

    def measure(self,ch,q):
        result=super().measure(ch,q);self.refine_joint(ch);return result

    def localize(self,ch):
        self.refine_joint(ch);super().localize(ch);self.refine_joint(ch)

    def run(self):
        r=super().run();r.update(joint_variant=self.joint_variant,joint_stats=self.joint_stats);return r
