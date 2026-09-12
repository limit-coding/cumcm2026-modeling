"""Reuse exact Q4 actions with conservative public positive/negative projection."""
import bootstrap_orientation
import numpy as np
from shapely.geometry import Polygon
from geometry4 import circle
from q4_redesign import Redesign4
from orientation_geometry import project_outer

BASELINE='base'
VARIANTS=(BASELINE,)+tuple(f'{mode}_{bins}' for mode in ('delayed','eager') for bins in (32,64,128))

class Orientation4(Redesign4):
    def __init__(self,*args,research_variant=BASELINE,**kwargs):
        super().__init__(*args,research_variant='exact',**kwargs)
        if research_variant not in VARIANTS:raise ValueError(research_variant)
        self.orientation_variant=research_variant
        self.projection_mode,self.bins=('base',32) if research_variant==BASELINE else research_variant.split('_')
        self.bins=int(self.bins);self.positive_points={};self.negative_points={};self.projection_last={};self.projection_counts={}
        self.orientation_stats=dict(projection_calls=0,eligible_calls=0,contractions=0,removed_area_m2=0.,sectors_examined=0,nonempty_sectors=0)

    def refine_orientation(self,ch):
        if self.projection_mode=='base' or ch not in self.known or self.projection_counts.get(ch,0)>=24:return
        poly=self.known[ch]
        if circle(poly)[1]<=19.8:return
        positives=self.positive_points.get(ch,[]);negatives=self.negative_points.get(ch,[])
        if not positives or not negatives:return
        key=(poly.tobytes(),len(positives),len(negatives))
        if self.projection_last.get(ch)==key:return
        self.projection_counts[ch]=self.projection_counts.get(ch,0)+1
        self.orientation_stats['projection_calls']+=1
        refined,stats=project_outer(poly,positives,negatives,self.bins)
        before=Polygon(poly).area;after=Polygon(refined).area
        if stats['eligible_negatives']:
            self.orientation_stats['eligible_calls']+=1;self.orientation_stats['sectors_examined']+=self.bins
            self.orientation_stats['nonempty_sectors']+=stats['nonempty_sectors']
        if after<before-max(1e-6,1e-10*before):
            self.known[ch]=refined;self.orientation_stats['contractions']+=1
            self.orientation_stats['removed_area_m2']+=before-after
            self.log(dict(event='local',channel=ch,orientation_projection=True,bins=self.bins,area_before_m2=before,area_after_m2=after,**stats))
        self.projection_last[ch]=(self.known[ch].tobytes(),len(positives),len(negatives))

    def measure(self,ch,q):
        result=super().measure(ch,q)
        if result=='direction':self.positive_points.setdefault(ch,[]).append(np.array(q,float).copy())
        elif result=='no_signal':self.negative_points.setdefault(ch,[]).append(np.array(q,float).copy())
        if self.projection_mode=='eager':self.refine_orientation(ch)
        return result

    def localize(self,ch):
        self.refine_orientation(ch)
        super().localize(ch)
        self.refine_orientation(ch)

    def run(self):
        result=super().run();result.update(orientation_variant=self.orientation_variant,orientation_stats=self.orientation_stats)
        return result
