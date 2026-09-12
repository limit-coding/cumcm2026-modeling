"""Q4 guaranteed reception proposals; all movement and sensing remain paid."""
import bootstrap_visibility
import math
import numpy as np
from q4_redesign import Redesign4
from geometry4 import circle,pair_probes,bearing_clip
from improvements import closest_clear
from reference_b import predict,overhead
from visibility_geometry import visible_kernel,candidates

VARIANTS=('base',)+tuple(f'{mode}_{history}' for mode in ('near','cost','short') for history in ('pair','all'))
BASELINE='base'

class Visibility4(Redesign4):
    def __init__(self,*args,research_variant='base',**kwargs):
        super().__init__(*args,research_variant='exact',**kwargs)
        self.visibility_variant=research_variant
        self.mode,self.anchor_mode=('base','all') if research_variant=='base' else research_variant.split('_')
        self.positive_sites={};self.safe_count={};self.cooldown={}
        self.visibility_stats=dict(kernel_calls=0,nonempty_kernels=0,safe_measures=0,safe_silences=0,poor_contractions=0)

    def measure(self,ch,q):
        kind=super().measure(ch,q)
        if kind=='direction':
            points=self.positive_sites.setdefault(ch,[])
            if not any(np.linalg.norm(q-p)<1e-8 for p in points):points.append(np.asarray(q).copy())
        return kind

    def localize(self,ch):
        if self.mode=='base' or ch not in self.known:return super().localize(ch)
        poly=self.known[ch];center,r=circle(poly);step=self.local_steps.get(ch,0)
        if closest_clear(poly,self.position) is not None or r<=self.config.optical_threshold or step>=12 or self.safe_count.get(ch,0)>=4:
            return super().localize(ch)
        if self.cooldown.get(ch,0):
            self.cooldown[ch]=0;return super().localize(ch)
        sites=self.positive_sites.get(ch,[])
        if len(sites)<2:return super().localize(ch)
        sites=sites[-2:] if self.anchor_mode=='pair' else sites
        self.visibility_stats['kernel_calls']+=1
        kernel=visible_kernel(poly,sites)
        if kernel.is_empty:return super().localize(ch)
        self.visibility_stats['nonempty_kernels']+=1
        possible=candidates(kernel,center,self.position)
        possible=[q for q in possible if not any(np.linalg.norm(q-p)<1. for p in self.history.get(ch,[]))]
        if not possible:return super().localize(ch)
        anchor,angle=self.anchors[ch];probes,_,_,_=pair_probes(poly,anchor,angle,self.config.fraction)
        probes.sort(key=lambda q:np.linalg.norm(q-self.position))
        if self.mode=='near':
            q=min(possible,key=lambda q:np.linalg.norm(q-center))
        elif self.mode=='short':
            allowed=[]
            for q in possible:
                if np.linalg.norm(q-self.position)>np.linalg.norm(probes[0]-self.position):continue
                a=math.degrees(math.atan2(center[1]-q[1],center[0]-q[0]))
                child=bearing_clip(poly,q,a)
                if len(child)>=3 and circle(child)[1]<=.75*r:allowed.append(q)
            if not allowed:return super().localize(ch)
            q=min(allowed,key=lambda q:np.linalg.norm(q-center))
        else:
            score=lambda q:float(np.linalg.norm(q-self.position))/5.+5.+float(ch!=self.channel)+predict(poly,q,.25)['future']
            ranked=[(score(q),q) for q in possible];value,q=min(ranked,key=lambda v:v[0])
            # Conservative common-cost proxy, not a calibrated silent probability.
            baseline=float(np.linalg.norm(probes[0]-self.position))/5.+5.+float(ch!=self.channel)
            baseline+=.5*(float(np.linalg.norm(probes[1]-probes[0]))/5.+5.)+.5*overhead(poly)+float(np.linalg.norm(probes[0]-center))/5.+5.
            if value+2.>=baseline:return super().localize(ch)
        kind=self.measure(ch,q)
        self.visibility_stats['safe_measures']+=1;self.safe_count[ch]=self.safe_count.get(ch,0)+1
        self.local_steps[ch]=step+1
        if kind=='no_signal':
            self.visibility_stats['safe_silences']+=1
            raise RuntimeError('Certified convex visibility failed')
        if ch in self.known and circle(self.known[ch])[1]>.8*r:
            self.cooldown[ch]=1;self.visibility_stats['poor_contractions']+=1
        self.log(dict(event='local',channel=ch,visibility_certified=True,point=q.tolist(),kernel_area_m2=kernel.area,
                      positive_anchors=[p.tolist() for p in sites],radius_before_m=r,results=[kind]))
        if self.config.share:self.share(self.position.copy(),exclude=ch)

    def run(self):
        result=super().run();result.update(visibility_variant=self.visibility_variant,visibility_stats=self.visibility_stats)
        return result
