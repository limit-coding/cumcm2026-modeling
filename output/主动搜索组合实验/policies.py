"""Observation-only candidates. No simulator state, source count or directions."""
import bootstrap_active
import math
import numpy as np
from shapely.geometry import Polygon, Point
from guarded_policy import GuardedFusion
from research_policy4 import Research4
from geometry3 import circle, bearing_clip, cover_disk, DOMAIN
from geometry4 import pair_probes, clip, optical_grid
from improvements import closest_clear

# Fixed before the development runs. Ablations and combinations are explicit.
Q3 = {
 'guarded_all': {},
 's3_share': {'share': .7},
 's3_commit': {'commit': 2},
 's3_finish': {'finish': 100},
 's3_scan': {'scan': 1600000},
 's3_share_commit': {'share': .7, 'commit': 2},
 's3_share_finish': {'share': .7, 'finish': 100},
 's3_share_scan': {'share': .7, 'scan': 1600000},
 's3_commit_scan': {'commit': 2, 'scan': 1600000},
 's3_all': {'share': .7, 'commit': 2, 'scan': 1600000},
 's3_conservative': {'share': .35, 'finish': 60},
 's3_exact': {'exact': True},
 's3_share_exact': {'share': .7, 'exact': True},
}
Q4 = {
 'q4_combo': {},
 's4_commit': {'commit': 2},
 's4_finish': {'finish': 100},
 's4_full': {'commit': 13},
 's4_scan': {'scan': 'novel'},
 's4_scan_cert': {'scan': 'certificate'},
 's4_share': {'share': .7},
 's4_negative': {'negative': True},
 's4_probe': {'probe': True},
 's4_optical': {'optical': 35},
 's4_scan_commit': {'scan': 'novel', 'commit': 2},
 's4_scan_finish': {'scan': 'novel', 'finish': 100},
 's4_share_commit': {'share': .7, 'commit': 2},
 's4_share_scan': {'share': .7, 'scan': 'novel'},
 's4_negative_scan': {'negative': True, 'scan': 'novel'},
 's4_probe_commit': {'probe': True, 'commit': 2},
 's4_probe_share': {'probe': True, 'share': .7},
 's4_three_transfer': {'share': .7, 'scan': 'novel', 'commit': 2, 'negative': True},
 's4_all': {'share': .7, 'scan': 'novel', 'commit': 2, 'negative': True, 'probe': True},
 's4_guard': {'finish': 60, 'negative': True, 'optical': 35},
}

def shared_measurements(ctl, q, ratio, limit, exclude=None):
    """Expected radius reduction ranks measurements; never certifies absence."""
    for ch in sorted(list(ctl.known)):
        if ch == exclude or ch not in ctl.known: continue
        p = ctl.known[ch]; c, r = circle(p)
        if r < 30 or np.linalg.norm(c-q) < 30 or np.max(np.linalg.norm(p-q,axis=1)) > limit: continue
        if hasattr(ctl, 'history') and any(np.linalg.norm(q-v)<.01 for v in ctl.history.get(ch,[])): continue
        angle = math.degrees(math.atan2(c[1]-q[1],c[0]-q[0]))
        predicted = circle(bearing_clip(p,q,angle))[1]
        if predicted < ratio*r and r-predicted > 20: ctl.measure(ch,q)

class Active3(GuardedFusion):
    def __init__(self,*args,research_variant='s3_share',**kwargs):
        super().__init__(*args,variant='all',**kwargs)
        self.active_variant=research_variant; self.opt=Q3[research_variant]
        if 'scan' in self.opt: self.config.opportunistic_area=self.opt['scan']

    def share(self,q,exclude=None):
        if 'share' not in self.opt: return super().share(q,exclude)
        return shared_measurements(self,q,self.opt['share'],999.5,exclude)

    def localize(self,ch):
        repeats=self.opt.get('commit',1)
        for j in range(max(repeats,2 if 'finish' in self.opt else 1)):
            if ch not in self.known: break
            if j>=repeats and circle(self.known[ch])[1]>self.opt.get('finish',0): break
            if self.opt.get('exact'):
                q=closest_clear(self.known[ch],self.position)
                if q is not None: self.clear(ch,q); break
            super().localize(ch)

    def run(self):
        r=super().run();r.update(active_variant=self.active_variant,active_options=self.opt);return r

class Active4(Research4):
    def __init__(self,*args,research_variant='s4_three_transfer',**kwargs):
        super().__init__(*args,research_variant='q4_combo',**kwargs)
        self.active_variant=research_variant;self.opt=Q4[research_variant]
        self.novel=DOMAIN;self.extra_scans=0;self.negative_updates=0
        self.probe_choices=[]
        if 'optical' in self.opt:self.config.optical_threshold=self.opt['optical']

    def measure(self,ch,q):
        first=ch in self.unknown
        result=super().measure(ch,q)
        if self.opt.get('negative') and first and ch in self.known:
            # Certificate excludes locations for ALL still-unknown channels.
            shape=Polygon(self.known[ch]).intersection(self.cert.remaining).convex_hull
            if shape.is_empty or shape.geom_type!='Polygon':raise RuntimeError('Inconsistent certified negative information')
            self.known[ch]=np.asarray(shape.exterior.coords)[:-1]
            self.negative_updates+=1
        return result

    def scan(self,q):
        super().scan(q)
        # Novel disk area is a scheduling heuristic ONLY in the directional task.
        self.novel=self.novel.difference(cover_disk(q))

    def share(self,q,exclude=None):
        if 'share' not in self.opt:return super().share(q,exclude)
        return shared_measurements(self,q,self.opt['share'],1499,exclude)

    def localize(self,ch):
        repeats=self.opt.get('commit',1)
        for j in range(max(repeats,2 if 'finish' in self.opt else 1)):
            if ch not in self.known:break
            if j>=repeats and circle(self.known[ch])[1]>self.opt.get('finish',0):break
            if self.opt.get('probe'):self.probe_step(ch)
            else:super().localize(ch)
        if self.unknown and 'scan' in self.opt:
            q=self.position.copy()
            separation=min((np.linalg.norm(q-p) for p in self.scan_points),default=math.inf)
            novel=self.novel.intersection(cover_disk(q)).area
            # Current-site scan has zero extra travel, but each channel costs ~6s.
            if self.opt['scan']=='certificate':
                import copy
                trial=copy.deepcopy(self.cert);trial.add(q)
                gain=self.cert.remaining.area-trial.remaining.area
                accept=gain>=300000
            else:accept=novel>=800000
            if separation>350 and accept:
                self.scan(q);self.extra_scans+=1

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
        anchor,angle=self.anchors[ch];options=[]
        for frac in (.25,.4,.55,.7):
            try: probes,e,cut,bound=pair_probes(poly,anchor,angle,frac)
            except RuntimeError:continue
            probes.sort(key=lambda q:np.linalg.norm(q-self.position))
            positive=[]
            for q in probes:
                a=math.degrees(math.atan2(c[1]-q[1],c[0]-q[0]))
                positive.append(circle(bearing_clip(poly,q,a))[1])
            negative=clip(poly,e,float(e@anchor+cut))
            tail=circle(negative)[1] if len(negative)>=3 else 0.
            # Positive branch is a centre prediction, silence branch a bound.
            score=np.linalg.norm(probes[0]-self.position)+.35*np.linalg.norm(probes[1]-probes[0])+.7*max(max(positive),tail)
            options.append((score,frac,probes,e,cut,bound))
        if not options:raise RuntimeError('No certified pair candidate')
        _,frac,probes,e,cut,bound=min(options,key=lambda x:x[0]);self.probe_choices.append(frac)
        kinds=[]
        for q in probes:
            kinds.append(self.measure(ch,q))
            if kinds[-1]!='no_signal':break
        if kinds==['no_signal','no_signal']:
            self.known[ch]=clip(poly,e,float(e@anchor+cut));self.pair_negative_cuts+=1
            if not len(self.known[ch]):raise RuntimeError('Empty paired-silence region')
        self.log(dict(event='local',channel=ch,step=step,results=kinds,paired_cut=kinds==['no_signal','no_signal'],fraction=frac,probe_radius_bound_m=float(bound)))
        if self.config.share:self.share(self.position.copy(),exclude=ch)

    def run(self):
        r=super().run();r.update(active_variant=self.active_variant,active_options=self.opt,extra_scans=self.extra_scans,negative_updates=self.negative_updates,probe_choices=self.probe_choices);return r
