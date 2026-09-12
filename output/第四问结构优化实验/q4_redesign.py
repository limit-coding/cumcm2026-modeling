"""Q4-specific observation memory, exact fee reduction and coverage economics."""
import bootstrap_redesign
import copy,math
import numpy as np
from shapely.geometry import Point,Polygon
from research_policy4 import Research4
from geometry4 import circle,bearing_clip,ring_plan,route_multistart
from improvements import closest_clear

OPTIONS={
 'base':{},
 'exact':{'exact':True},
 'memory':{'memory':True},
 'ready40':{'ready':40.},
 'ready100':{'ready':100.},
 'cover15':{'cover':15.},
 'cover60':{'cover':60.},
 'exact_memory':{'exact':True,'memory':True},
 'exact_ready40':{'exact':True,'ready':40.},
 'exact_ready100':{'exact':True,'ready':100.},
 'exact_cover15':{'exact':True,'cover':15.},
 'memory_ready40':{'memory':True,'ready':40.},
 'all':{'exact':True,'memory':True,'ready':40.,'cover':15.},
}
VARIANTS=tuple(OPTIONS)
BASELINE='base'

class Redesign4(Research4):
    def __init__(self,*args,research_variant='base',**kwargs):
        super().__init__(*args,research_variant='q4_combo',**kwargs)
        self.redesign_variant=research_variant;self.opt=OPTIONS[research_variant]
        self.excluded_disks={};self.extra_scan_sites=set()
        self.redesign_stats=dict(skipped_absent=0,reordered_batches=0,optical_memory_updates=0,
                                 optical_removed_area_m2=0.,ready_completions=0,extra_scans=0,coverage_evaluations=0)

    def refine_optical(self,ch):
        if not self.opt.get('memory') or ch not in self.known or ch not in self.excluded_disks:return
        old=Polygon(self.known[ch]);shape=old
        for disk in self.excluded_disks[ch]:shape=shape.difference(disk)
        hull=shape.convex_hull
        if hull.is_empty or hull.geom_type!='Polygon':raise RuntimeError('Optical evidence inconsistent with bounded feasible set')
        if hull.area<old.area-1e-8:
            self.known[ch]=np.asarray(hull.exterior.coords)[:-1]
            self.redesign_stats['optical_memory_updates']+=1
            self.redesign_stats['optical_removed_area_m2']+=old.area-hull.area
            # Existing evaluator checks all event=local polygon updates.
            self.log(dict(event='local',channel=ch,optical_negative_update=True,removed_area_m2=old.area-hull.area))

    def measure(self,ch,q):
        result=super().measure(ch,q);self.refine_optical(ch);return result

    def clear(self,ch,q,guaranteed=True):
        success=super().clear(ch,q,guaranteed)
        if not success and self.opt.get('memory'):
            # Inscribed disk strictly within the true <=20 m success disk.
            self.excluded_disks.setdefault(ch,[]).append(Point(*q).buffer(19.999,quad_segs=64))
            self.refine_optical(ch)
        return success

    def scan(self,q):
        if not self.opt.get('exact'):return super().scan(q)
        channels=sorted(self.unknown)
        if self.channel in channels:channels.remove(self.channel);channels.insert(0,self.channel)
        done=[]
        for i,ch in enumerate(channels):
            observed=set(self.known)|self.cleared
            if len(observed)==16:
                assert not observed.intersection(channels[i:])
                assert np.array_equal(q,self.position),'Cannot skip any physical travel'
                self.redesign_stats['skipped_absent']+=len(channels)-i
                self.log(dict(event='certified_snapshot_stop',observed=sorted(observed),skipped=channels[i:],point=q.tolist()))
                break
            self.measure(ch,q);done.append(ch)
        if done:self.cert.add(q);self.scan_points.append(np.asarray(q).copy())
        if self.config.share:self.share(q)
        self.log(dict(event='scan',point=q.tolist(),remaining_area_m2=self.cert.remaining.area))

    def share(self,q,exclude=None):
        if not self.opt.get('exact'):return super().share(q,exclude)
        # Exactly the original geometric eligibility; no change to which channels
        # are sensed. Move current first only when the old LAST channel survives.
        channels=[]
        for ch in sorted(self.known):
            if ch==exclude:continue
            poly=self.known[ch];c,r=circle(poly)
            if r<30 or np.linalg.norm(c-q)<30 or np.max(np.linalg.norm(poly-q,axis=1))>1499:continue
            if any(np.linalg.norm(q-p)<.01 for p in self.history.get(ch,[])):continue
            ang=math.degrees(math.atan2(c[1]-q[1],c[0]-q[0]))
            rr=circle(bearing_clip(poly,q,ang))[1]
            if rr<.5*r and r-rr>35:channels.append(ch)
        original=channels.copy()
        if self.channel in channels[1:-1]:
            channels.remove(self.channel);channels.insert(0,self.channel)
            self.redesign_stats['reordered_batches']+=1
            self.log(dict(event='same_endpoint_channel_order',before=original,after=channels,point=q.tolist(),initial_channel=self.channel))
        for ch in channels:self.measure(ch,q)

    def pending_coverage(self,cert):
        pts,tris,pieces=ring_plan(self.config.inner_n,self.config.outer_n,self.config.inner_radius,self.config.outer_radius,self.config.rotation)
        visited={i for i,p in enumerate(pts) if any(np.linalg.norm(p-q)<1e-6 for q in self.scan_points)}
        return {i:p for i,p in enumerate(pts) if i not in visited and
                not all(cert.remaining.intersection(part).is_empty for ids,part in zip(tris,pieces) if i in ids)}

    def coverage_scan(self):
        if 'cover' not in self.opt or not self.unknown:return
        q=self.position.copy();key=tuple(map(float,q))
        if key in self.extra_scan_sites or any(np.linalg.norm(q-p)<1. for p in self.scan_points):return
        self.extra_scan_sites.add(key);self.redesign_stats['coverage_evaluations']+=1
        before=self.pending_coverage(self.cert)
        if not before:return
        trial=copy.deepcopy(self.cert);trial.add(q);after=self.pending_coverage(trial)
        removed=set(before)-set(after)
        if not removed:return
        ids=list(before);order=route_multistart(q,list(before.values()),self.config.route_starts)
        full=[ids[i] for i in order];reduced=[i for i in full if i not in removed]
        def distance(path):
            points=[q]+[before[i] for i in path]
            return sum(np.linalg.norm(b-a) for a,b in zip(points[:-1],points[1:]))
        saved=float(distance(full)-distance(reduced))/5.
        fee=6.*len(self.unknown)-float(self.channel in self.unknown)
        if saved-fee>self.opt['cover']:
            self.log(dict(event='coverage_route_value',point=q.tolist(),removed_nodes=sorted(removed),travel_saving_proxy_s=saved,scan_fee_s=fee,margin_s=self.opt['cover']))
            self.scan(q);self.redesign_stats['extra_scans']+=1

    def localize(self,ch):
        super().localize(ch)
        self.refine_optical(ch)
        if ch in self.known and 'ready' in self.opt:
            q=closest_clear(self.known[ch],self.position)
            if q is not None and np.linalg.norm(q-self.position)<=self.opt['ready']:
                self.clear(ch,q);self.redesign_stats['ready_completions']+=1
        self.coverage_scan()

    def run(self):
        result=super().run();result.update(redesign_variant=self.redesign_variant,redesign_options=self.opt,mechanisms=self.redesign_stats)
        return result
