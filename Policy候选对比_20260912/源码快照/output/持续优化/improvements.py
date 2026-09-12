"""Incremental changes to the supplied locked controllers, no hidden inputs."""
import bootstrap
import math
import numpy as np
from geometry3 import circle,clear_point as original_clear,next_measure
from geometry4 import pair_probes,optical_grid,clip
from controller import Controller as Original3
from controller4 import Controller as Original4


def closest_clear(poly,position,radius=19.8):
    """Project position onto intersection of equal disks centred at vertices.

    A projection lies on one disk's radial projection or at a two-circle
    intersection. Each enumerated point is checked against EVERY constraint.
    Returns None when the original conservative certificate cannot clear.
    """
    if radius!=19.8:raise ValueError('This candidate uses the locked 19.8 m safety radius')
    fallback=original_clear(poly,position)
    if fallback is None:return None
    pts=np.unique(np.asarray(poly),axis=0);position=np.asarray(position)
    if np.max(np.linalg.norm(pts-position,axis=1))<=radius:return position.copy()
    candidates=[fallback]
    for a in pts:
        delta=position-a;d=np.linalg.norm(delta)
        if d>1e-12:candidates.append(a+radius*delta/d)
    for i,a in enumerate(pts):
        for b in pts[i+1:]:
            delta=b-a;d=np.linalg.norm(delta)
            if d<1e-10 or d>2*radius:continue
            midpoint=(a+b)/2
            normal=np.array([-delta[1],delta[0]])/d
            height=math.sqrt(max(0.,radius**2-d**2/4))
            candidates.extend((midpoint+height*normal,midpoint-height*normal))
    safe=[]
    for q in candidates:
        # Tiny inward interpolation protects float boundary evaluations.
        q=np.asarray(q)*(1-1e-8)+fallback*1e-8
        if np.max(np.linalg.norm(pts-q,axis=1))<=radius+1e-8:safe.append(q)
    result=min(safe,key=lambda q:np.linalg.norm(q-position)) if safe else fallback
    assert np.max(np.linalg.norm(pts-result,axis=1))<=19.800001
    assert np.linalg.norm(result-position)<=np.linalg.norm(fallback-position)+1e-6
    return result


class Improved3(Original3):
    def __init__(self,*args,exact_clear=True,center=False,**kwargs):
        super().__init__(*args,**kwargs);self.exact_clear=exact_clear;self.center=center
    def localize(self,ch):
        poor_steps=0
        for step in range(18):
            if ch not in self.known:return
            poly=self.known[ch];c,r=circle(poly)
            q=(closest_clear if self.exact_clear else original_clear)(poly,self.position)
            if q is not None:self.clear(ch,q);return
            mode='center' if self.center or poor_steps or step>=3 else self.config.local
            q=next_measure(poly,self.position,mode,self.config.lateral)
            self.log(dict(event='localize',channel=ch,radius_m=r,mode=mode,point=q.tolist()))
            result=self.measure(ch,q)
            if result=='no_signal':raise RuntimeError('Guaranteed reception failed')
            if ch in self.known:poor_steps+=circle(self.known[ch])[1]>.8*r
            if self.config.share_measurements:self.share(q,exclude=ch)
        raise RuntimeError('Localization safety limit exceeded')


class Improved4(Original4):
    def __init__(self,*args,exact_clear=True,padding=0.,**kwargs):
        super().__init__(*args,**kwargs);self.exact_clear=exact_clear;self.padding=padding
        if self.config.local!='pair':raise ValueError('Experimental Improved4 supports the locked pair configuration only')
        if padding<0:raise ValueError('padding must be nonnegative')
    def localize(self,ch):
        for step in range(12):
            if ch not in self.known:return
            poly=self.known[ch];c,r=circle(poly)
            q=(closest_clear if self.exact_clear else original_clear)(poly,self.position)
            if q is not None:self.clear(ch,q);return
            if r<=self.config.optical_threshold:
                if not any(np.linalg.norm(c-p)<.01 for p in self.optical_attempts.get(ch,[])):
                    if self.clear(ch,c,False):return
                if not self.config.optical_fail_pair:break
            anchor,angle=self.anchors[ch]
            # Original probes remain a ready fallback if padding is infeasible.
            probes,e,cut,bound=pair_probes(poly,anchor,angle,self.config.fraction)
            normal=np.array([-e[1],e[0]])
            pad=min(self.padding,.15*np.ptp((poly-anchor)@e))
            trial=[probes[0]+pad*normal,probes[1]-pad*normal]
            trial_bound=max(np.linalg.norm(poly-q,axis=1).max() for q in trial)
            if trial_bound<=999.5:probes=trial;bound=trial_bound
            probes.sort(key=lambda p:np.linalg.norm(p-self.position));kinds=[]
            for q in probes:
                result=self.measure(ch,q);kinds.append(result)
                if result!='no_signal':break
            if kinds==['no_signal','no_signal']:
                self.known[ch]=clip(poly,e,float(e@anchor+cut))
                if not len(self.known[ch]):raise RuntimeError('Empty set after paired silence')
                self.pair_negative_cuts+=1
            self.log(dict(event='local',channel=ch,step=step,radius_before_m=r,
                          probe_radius_bound_m=float(bound),results=kinds,
                          paired_cut=kinds==['no_signal','no_signal'],padding_m=float(pad)))
            if self.config.share:self.share(self.position.copy(),exclude=ch)
        if ch in self.known:
            self.optical_fallbacks+=1
            for q in optical_grid(self.known[ch],self.position,bearing=self.anchors[ch][1]):
                if self.clear(ch,q,False):return
            raise RuntimeError('Optical covering grid failed')
