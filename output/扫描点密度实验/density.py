"""Q3 density experiment: reuse original controller, replace only station geometry."""
import bootstrap_density
from bootstrap_density import HERE,PROJECT
from contextlib import contextmanager
import math
import numpy as np
from scipy.optimize import minimize_scalar
from shapely.geometry import Polygon
import controller,geometry3,compare

VARIANTS={'base7':(7,False),'common8':(8,False),'common9':(9,False),'free8':(8,True),'free9':(9,True)}
ORIGINAL_STATIONS=controller.stations
ORIGINAL_SECTORS=controller.sectors
ORIGINAL_ROUTE=controller.flexible_route

def safe_bounds(total):
    alpha=math.pi/(total-1)
    # Cover a superset of the polygonal annulus: radius from 999.6 to R.
    R=1800.000001/math.cos(math.pi/128)+.001
    intervals=[]
    for r in (999.6,R):
        delta=math.sqrt(999.6**2-(r*math.sin(alpha))**2)
        intervals.append((r*math.cos(alpha)-delta,r*math.cos(alpha)+delta))
    return max(a for a,b in intervals)+1.,min(b for a,b in intervals)-1.

def functions(total,free):
    if total==7 and not free:return ORIGINAL_STATIONS,ORIGINAL_SECTORS,ORIGINAL_ROUTE
    m=total-1
    def angles(rotation):return np.arange(m)*2*math.pi/m+rotation*6/m
    def stations(rho=1125.,rotation=0.):
        t=angles(rotation);return rho*np.c_[np.cos(t),np.sin(t)]
    def sectors(rotation=0.):
        out=[]
        for t in angles(rotation):
            p=geometry3.disk_outer([0,0],1800.)
            for a in (np.array([math.sin(t-math.pi/m),-math.cos(t-math.pi/m)]),
                      np.array([-math.sin(t+math.pi/m),math.cos(t+math.pi/m)])):
                p=geometry3.clip(p,a,0.)
            out.append(Polygon(p))
        return out
    if not free:return stations,sectors,ORIGINAL_ROUTE
    lo,hi=safe_bounds(total)
    def route(position,points,radial_indices,improve=True):
        coords=np.array(points,float)
        for _ in range(3):
            order=geometry3.route_order(position,list(coords),improve)
            for k,i in enumerate(order):
                if i not in radial_indices:continue
                direction=coords[i]/np.linalg.norm(coords[i])
                prev=position if k==0 else coords[order[k-1]]
                nxt=None if k==len(order)-1 else coords[order[k+1]]
                def cost(r):
                    q=r*direction
                    return np.linalg.norm(q-prev)+(np.linalg.norm(q-nxt) if nxt is not None else 0.)
                opt=minimize_scalar(cost,bounds=(lo,hi),method='bounded',options={'xatol':.1})
                coords[i]=min((lo,hi,opt.x),key=cost)*direction
        return geometry3.route_order(position,list(coords),improve),coords
    return stations,sectors,route

class Instrumented(controller.Controller):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.phase='other';self.last_path=None
        self.phase_moves={k:0. for k in ('scan','localize','share','other')}
        self.direct_clear_scan_distances=[]
    def call(self,path,p=None,ch=None):
        distance=0. if p is None else float(np.linalg.norm(self.position-p))
        result=super().call(path,p,ch)
        self.phase_moves[self.phase]+=distance;self.last_path=path
        return result
    def scan(self,q):
        if self.last_path=='/clear':self.direct_clear_scan_distances.append(float(np.linalg.norm(self.position-q)))
        old=self.phase;self.phase='scan'
        try:return super().scan(q)
        finally:self.phase=old
    def localize(self,ch):
        old=self.phase;self.phase='localize'
        try:return super().localize(ch)
        finally:self.phase=old
    def share(self,q,exclude=None):
        old=self.phase;self.phase='share'
        try:return super().share(q,exclude)
        finally:self.phase=old
    def run(self):
        r=super().run();r.update(phase_move_m=self.phase_moves,
          direct_clear_scan_distances_m=self.direct_clear_scan_distances)
        assert abs(sum(self.phase_moves.values())-r['move_m'])<1e-6
        return r

@contextmanager
def strategy(total,free):
    original=(controller.stations,controller.sectors,controller.flexible_route,compare.Base3)
    controller.stations,controller.sectors,controller.flexible_route=functions(total,free)
    compare.Base3=Instrumented
    try:yield
    finally:controller.stations,controller.sectors,controller.flexible_route,compare.Base3=original

def execute(job):
    seed,layout,error,variant,stress=job
    with strategy(*VARIANTS[variant]):
        r=compare.execute((3,seed,layout,error,'baseline',stress,None))
    r.update(variant=variant,nominal_scan_points=VARIANTS[variant][0],
             radial_bounds_m=safe_bounds(VARIANTS[variant][0]) if VARIANTS[variant][1] else [1125.,1725.])
    return r
