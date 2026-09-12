"""Isolated optimization layers; snapshot controller and safety geometry remain frozen."""
from pathlib import Path
import sys, math, itertools, inspect, textwrap, hashlib, json, time
import numpy as np
from shapely.geometry import Polygon, Point
from shapely.ops import unary_union
LAB=Path(__file__).resolve().parent
sys.path.insert(0,str(LAB/'snapshot/output/B题第四问/code'))
from controller4 import Controller as Locked, Config
from geometry4 import *

class JointOuter:
    """Finite union of boxes over position, R and phi, plus omni branch.

    Bounds are conservative analytical bounds, expanded by 1e-7; floating point
    implementation is not formal interval arithmetic. NEVER a safety authority.
    Equal box votes are a ranking score, not a calibrated posterior probability.
    """
    def __init__(self,poly,observations):
        angle=next((v for _,k,v in observations if k=='direction'),0.)
        a=math.radians(angle);self.basis=np.array([[math.cos(a),-math.sin(a)],[math.sin(a),math.cos(a)]])
        coords=poly@self.basis; lo=coords.min(0); hi=coords.max(0)
        # 12 x 2 oriented position boxes, 5 R intervals, 24 phi intervals + omni.
        shape=np.array([12,2]); half=(hi-lo)/shape/2
        centers=np.array([lo+(np.array([i,j])+.5)*(hi-lo)/shape for i in range(12) for j in range(2)])@self.basis.T
        self.z=np.repeat(centers,125,axis=0); self.h=float(np.linalg.norm(half)); self.half=half
        self.rlo=np.tile(np.repeat(np.arange(1000,1500,100),25),len(centers));self.rhi=self.rlo+100
        self.phi=np.tile(np.tile(np.r_[np.arange(24)*2*math.pi/24,0.],5),len(centers))
        self.omni=np.tile(np.tile(np.r_[np.zeros(24,dtype=bool),True],5),len(centers))
        self.normal=np.c_[np.cos(self.phi),np.sin(self.phi)]
        self.keep=np.ones(len(self.z),dtype=bool)
        for q,k,_ in observations:
            possible,certain=self.bounds(q)
            self.keep &= possible if k in ('direction','near') else ~certain
        self.size=int(self.keep.sum())
    def bounds(self,q):
        v=np.asarray(q)-self.z;d=np.linalg.norm(v,axis=1);dot=np.sum(v*self.normal,axis=1)
        error=self.h+2*math.sin(math.pi/48)*d+1e-7
        possible=(d-self.h<=self.rhi+1e-7)&(self.omni|(dot+error>=-1e-7))
        certain=(d+self.h<=self.rlo-1e-7)&(self.omni|(dot-error>=1e-7))
        return possible,certain
    def score(self,q):
        if not self.size:return None
        v=np.asarray(q)-self.z;d=np.linalg.norm(v,axis=1)
        central=(d<=(self.rlo+self.rhi)/2)&(self.omni|(np.sum(v*self.normal,axis=1)>=0))
        # Balance source types independently to avoid 24:1 implicit type prior.
        scores=[central[self.keep&(self.omni==t)].mean() for t in (True,False) if np.any(self.keep&(self.omni==t))]
        return float(np.mean(scores))

class CoverPool:
    """The original 21-node certificate plus all accepted replacements.
    A mutation is accepted iff the complete outer DOMAIN remains covered by
    triangles intersected with all three inscribed reception disks.
    No area threshold, grid samples, ordinary silence or target count is used.
    """
    def __init__(self,pts,ids,pieces):
        self.points={i:p.copy() for i,p in enumerate(pts)}
        self.parts={tuple(map(int,t)):p for t,p in zip(ids,pieces)}
        self.checks=0;self.accepted=[]
    def proposal(self,key,q):
        parts={t:p for t,p in self.parts.items() if key not in t}
        if q is not None:
            neighbors=[i for i,p in self.points.items() if i!=key and np.linalg.norm(p-q)<=1999.5]
            dq=Point(*q).buffer(999.8,quad_segs=64)
            disks={i:Point(*self.points[i]).buffer(999.8,quad_segs=64) for i in neighbors}
            for i,j in itertools.combinations(neighbors,2):
                if np.linalg.norm(self.points[i]-self.points[j])>1999.5:continue
                tri=Polygon([q,self.points[i],self.points[j]])
                if tri.area<=1e-6:continue
                part=tri.intersection(dq).intersection(disks[i]).intersection(disks[j])
                if not part.is_empty:parts[tuple(sorted((key,i,j)))]=part
        self.checks+=1
        cover=unary_union(list(parts.values()))
        if not DOMAIN.difference(cover).is_empty:return False
        # A fresh, canonical recomputation must also pass. Floating-point set
        # union order can otherwise create different nonempty slivers. Reject
        # on any nonempty remainder; never use an area tolerance.
        prospective=dict(self.points)
        if q is None:prospective.pop(key)
        else:prospective[key]=np.asarray(q).copy()
        keys=list(prospective);disks={i:Point(*prospective[i]).buffer(999.8,quad_segs=64) for i in keys}
        fresh=[]
        for i,j,k in itertools.combinations(keys,3):
            if any(np.linalg.norm(prospective[a]-prospective[b])>1999.5 for a,b in ((i,j),(i,k),(j,k))):continue
            p=Polygon([prospective[i],prospective[j],prospective[k]])
            if p.area<1e-6:continue
            p=p.intersection(disks[i]).intersection(disks[j]).intersection(disks[k])
            if not p.is_empty:fresh.append(p)
        if not unary_union(fresh).covers(DOMAIN):return False
        self.parts=parts
        if q is None:self.points.pop(key)
        else:self.points[key]=np.asarray(q).copy()
        self.accepted.append({'key':key,'point':None if q is None else list(map(float,q)),'covered':True})
        return True

class Telemetry:
    def __init__(self,*args,**kwargs):
        self.observations={};self.joint_cache={};self.joint_builds=0;self.joint_empty=0;self.share_skips=0;self.pair_reorders=0
        self.pruned=0;self.relocated=0;self.coverpool=None;self.trace=hashlib.sha256();self.joint_cpu_s=0.;self.cover_cpu_s=0.;self.optimization_errors=0
        super().__init__(*args,**kwargs)
    def call(self,path,p=None,ch=None):
        resp=super().call(path,p,ch)
        if path=='/measure':
            self.observations.setdefault(ch,[]).append((np.asarray(p).copy(),resp['measure_result'],resp.get('svd_deg')))
            self.joint_cache.pop(ch,None)
        # Exclude real deadline from hash; include all accepted public actions.
        self.trace.update(json.dumps([path,None if p is None else list(map(float,p)),ch,resp.get('measure_result'),resp.get('svd_deg'),resp.get('clear_result'),resp['virtual_time_s']],sort_keys=True).encode())
        return resp
    def joint(self,ch):
        if ch not in self.joint_cache:
            t=time.monotonic()
            obs=self.observations.get(ch,[])
            if not self.use_negative:obs=[v for v in obs if v[1]!='no_signal']
            try:state=JointOuter(self.known[ch],obs)
            except Exception:
                self.optimization_errors+=1
                state=type('Unavailable',(),{'size':0,'score':lambda self,q:None})()
            self.joint_cpu_s+=time.monotonic()-t
            self.joint_cache[ch]=state;self.joint_builds+=1;self.joint_empty+=state.size==0
        return self.joint_cache[ch]
    def pair_order(self,ch,probes):
        probes.sort(key=lambda p:np.linalg.norm(p-self.position))
        if not self.use_pair:return
        state=self.joint(ch);ps=[state.score(q) for q in probes]
        if any(p is None for p in ps):return
        between=np.linalg.norm(probes[1]-probes[0])/5+5
        costs=[np.linalg.norm(q-self.position)/5+5+(1-p)*between for q,p in zip(probes,ps)]
        if costs[1]<costs[0]-1e-9:probes.reverse();self.pair_reorders+=1
    def adjust_search(self,key,q,nodes):
        if not self.use_cover:return q
        t=time.monotonic()
        # Try deletion first; all previous scans and every remaining node form
        # the completion plan. Discovered/cleared targets never erase space.
        if self.coverpool.proposal(key,None):
            self.pruned+=1;nodes.pop(key,None);self.cover_cpu_s+=time.monotonic()-t;return None
        distance=np.linalg.norm(q-self.position)
        # Bounded proposals, max 120 m; no optimizer or new free-form mesh.
        for displacement in (120.,60.,30.,15.):
            if distance<displacement+1:continue
            candidate=q+(self.position-q)*(displacement/distance)
            if self.coverpool.proposal(key,candidate):
                self.relocated+=1;nodes[key]=candidate;self.cover_cpu_s+=time.monotonic()-t;return candidate
        self.cover_cpu_s+=time.monotonic()-t
        return q
    def run(self):
        row=super().run()
        row.update(action_hash=self.trace.hexdigest(),optimization_errors=self.optimization_errors,joint_builds=self.joint_builds,joint_empty=self.joint_empty,share_skips=self.share_skips,pair_reorders=self.pair_reorders,
                   pruned_search_points=self.pruned,relocated_search_points=self.relocated,certificate_checks=0 if self.coverpool is None else self.coverpool.checks,
                   joint_cpu_s=self.joint_cpu_s,cover_cpu_s=self.cover_cpu_s,
                   certificate_mutations=[] if self.coverpool is None else self.coverpool.accepted)
        original=ring_plan()[0]
        row['visited_original_search_points']=sum(any(np.linalg.norm(q-p)<1e-6 for p in original) for q in self.scan_points)
        return row

# Generate narrowly edited method copies; frozen methods remain reviewable.
# Baseline and A keep the exact original global search and exit logic.
ns=dict(Locked.run.__globals__)
local=textwrap.dedent(inspect.getsource(Locked.localize)).replace('probes.sort(key=lambda p:np.linalg.norm(p-self.position))','self.pair_order(ch,probes)')
exec(local,ns);new_local=ns['localize']
share=textwrap.dedent(inspect.getsource(Locked.share)).replace('if rr<.5*r and r-rr>35:self.measure(ch,q)', '''if rr<.5*r and r-rr>35:
            if self.use_share:
                score=self.joint(ch).score(q)
                if score is not None and score<.35:
                    self.share_skips+=1
                    continue
            self.measure(ch,q)''')
exec(share,ns);new_share=ns['share']
run=textwrap.dedent(inspect.getsource(Locked.run))
run=run.replace('nodes={i:q for i,q in enumerate(pts)}','nodes={i:q for i,q in enumerate(pts)}\n    self.coverpool=CoverPool(pts,tris,pieces)')
run=run.replace('if self.cert.remaining.is_empty or structural:self.unknown.clear()','if self.cert.remaining.is_empty or all(any(np.linalg.norm(p-s)<1e-6 for s in self.scan_points) for p in self.coverpool.points.values()):self.unknown.clear()')
run=run.replace("if kind=='search':self.scan(q);nodes.pop(key,None)","""if kind=='search':
                q=self.adjust_search(key,q,nodes)
                if q is None:continue
                self.scan(q);nodes.pop(key,None)""")
ns['CoverPool']=CoverPool;exec(run,ns);new_run=ns['run']
class Baseline(Telemetry,Locked):
    use_pair=use_share=use_cover=False
    use_negative=True
class A(Baseline):
    use_pair=use_share=True
    localize=new_local
    share=new_share
class APair(A):
    use_share=False
class AShare(A):
    use_pair=False
class BCore(Locked):
    run=new_run
class B(Telemetry,BCore):
    use_pair=use_share=False
    use_cover=True
    use_negative=True
class AB(B):
    use_pair=use_share=True
    localize=new_local
    share=new_share
class APositive(A):
    use_negative=False
VARIANTS={'A_positive':APositive,'baseline':Baseline,'A':A,'A_pair':APair,'A_share':AShare,'B':B,'AB':AB}
