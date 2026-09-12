"""Independent single-ring sweep, exact open TSP and observation-only localizers."""
from dataclasses import dataclass
import math
import numpy as np
from geometry3 import DOMAIN, circle, bearing_clip, disk_outer, next_measure

CLEAR_RADIUS = 19.8
RECEPTION = 999.5
DOMAIN_RADIUS = float(np.max(np.linalg.norm(np.asarray(DOMAIN.exterior.coords),axis=1)))


class EmptySweepPlanner:
    """Exact within equally spaced rings, including phase and open visit order.

    A ring covers the disk iff rho <= R and the midpoint of every outer
    boundary arc is within R. Cost is |r0-rho| + (n-1)*2*rho*sin(pi/n).
    All inter-node distances are >= one chord; the radial first point and
    adjacent order attain this lower bound. Its rho slope is positive even
    when rho < r0, so the smallest feasible rho is optimal for each n.
    n enumeration stops only when measure cost alone exceeds the incumbent.
    """
    def choose(self, radial):
        best = None
        n = 3
        while best is None or 5*n < best['cost_s']:
            a = math.pi/n
            disc = RECEPTION**2 - DOMAIN_RADIUS**2*math.sin(a)**2
            if disc >= 0:
                rho = DOMAIN_RADIUS*math.cos(a)-math.sqrt(disc)+1e-7
                if 0 <= rho <= RECEPTION:
                    length=abs(radial-rho)+2*(n-1)*rho*math.sin(a)
                    cost=length/5+5*n
                    if best is None or cost < best['cost_s']:
                        best=dict(n=n,rho=rho,cost_s=cost,path_m=length,
                                  coverage_radius_m=RECEPTION,domain_radius_m=DOMAIN_RADIUS)
            n += 1
        return best

    def plan(self, position):
        choice = self.choose(float(np.linalg.norm(position)))
        angle = math.atan2(position[1],position[0])
        angles = angle+np.arange(choice['n'])*2*math.pi/choice['n']
        return choice, choice['rho']*np.column_stack((np.cos(angles),np.sin(angles)))


def open_tsp(start, points):
    """Exact Held-Karp DP, fixed start and free end; <=16 pending targets."""
    p=np.asarray(points,float)
    n=len(p)
    if not n:
        return [], 0.
    if n > 16:
        raise ValueError('Held-Karp limit is 16 targets')
    distances=np.linalg.norm(p[:,None]-p[None,:],axis=2)
    dp=np.full((1<<n,n),np.inf)
    parent=np.full((1<<n,n),-1,dtype=np.int8)
    for j in range(n):
        dp[1<<j,j]=np.linalg.norm(p[j]-start)
    masks=np.arange(1,1<<n,dtype=np.int32)
    popcount=np.array([int(m).bit_count() for m in masks],dtype=np.uint8)
    for size in range(2,n+1):
        group=masks[popcount==size]
        for j in range(n):
            rows=group[(group & (1<<j)) != 0]
            prev=rows^(1<<j)
            costs=dp[prev,:]+distances[:,j]
            idx=np.argmin(costs,axis=1)
            dp[rows,j]=costs[np.arange(len(rows)),idx]
            parent[rows,j]=idx
    mask=(1<<n)-1
    j=int(np.argmin(dp[mask]))
    cost=float(dp[mask,j])
    route=[]
    while mask:
        route.append(j)
        old=j
        j=int(parent[mask,j])
        mask ^= 1<<old
    return route[::-1],cost


@dataclass(frozen=True)
class LocalizerConfig:
    mode: str = 'gain'
    lateral: float = 30.
    samples: int = 4
    sample_seed: int = 481516


class TargetLocalizer:
    """Candidates/sample scenarios rank actions; only full polygons certify clear.

    Fixed-seed area-weighted triangle sampling, not hidden target coordinates.
    Sample observations include quantization and bounded error endpoints.
    Rollout uses gain as the base policy for one further measurement and a
    radius-halving terminal estimate if the second observation is not ready.
    """
    def __init__(self, config=None):
        self.config=config or LocalizerConfig()

    def candidates(self, poly, position, compact=False):
        c,r=circle(poly)
        axis=c-position
        if np.linalg.norm(axis)<1e-8:
            axis=poly[np.argmax(np.linalg.norm(poly-c,axis=1))]-c
        e=axis/max(1e-12,np.linalg.norm(axis)); normal=np.array([-e[1],e[0]])
        offset=min(self.config.lateral,.5*r)
        points=[c,position]
        for side in (-1,1):
            points.append(position+.65*(c-position)+side*offset*normal)
            if not compact:
                points.append(c+side*offset*normal)
        safe=[]
        for p in points:
            if np.max(np.linalg.norm(poly-p,axis=1)) <= RECEPTION and not any(np.linalg.norm(p-q)<1e-6 for q in safe):
                safe.append(p)
        if not safe:
            raise RuntimeError('No guaranteed-reception candidate')
        return safe

    def samples(self, poly, count):
        c=np.mean(poly,axis=0)
        nxt=np.roll(poly,-1,axis=0)
        a=poly-c; b=nxt-c
        areas=np.abs(a[:,0]*b[:,1]-a[:,1]*b[:,0])
        if areas.sum() <= 1e-12:
            return np.array([c])
        rng=np.random.default_rng(self.config.sample_seed)
        indices=rng.choice(len(poly),count,p=areas/areas.sum())
        uv=rng.random((count,2))
        uv[uv.sum(axis=1)>1] = 1-uv[uv.sum(axis=1)>1]
        return np.vstack([c,c+uv[:,0,None]*a[indices]+uv[:,1,None]*b[indices]])

    def children(self, poly, q, count):
        for target in self.samples(poly,count):
            d=target-q
            if np.linalg.norm(d)<=5:
                # Exact public near constraint is sufficient without sampling.
                # Keep the same weight as each direction target's three errors.
                for _ in (-1.,0.,1.):
                    yield disk_outer(q,5.), True
                continue
            angle=math.degrees(math.atan2(d[1],d[0]))
            for error in (-1.,0.,1.):
                child=bearing_clip(poly,q,round((angle+error)%360,2)%360)
                if not len(child):
                    raise RuntimeError('Sample branch unexpectedly empty')
                yield child, False

    def gain(self, poly, position, compact=False):
        r=circle(poly)[1]
        ranked=[]
        for q in self.candidates(poly,position,compact):
            children=list(self.children(poly,q,1 if compact else self.config.samples))
            predicted=np.mean([circle(child)[1] for child,_ in children])
            cost=np.linalg.norm(q-position)/5+5
            ranked.append(((r-predicted)/cost,q))
        return max(ranked,key=lambda item:item[0])[1]

    def terminal(self, poly, position):
        c,r=circle(poly)
        # Common deterministic heuristic, not a guarantee of remaining time.
        return float(np.linalg.norm(c-position)/5+5+10*max(0.,math.log2(max(r,CLEAR_RADIUS)/CLEAR_RADIUS)))

    def select(self, poly, position, fallback=False):
        c,r=circle(poly)
        if fallback or r<35:
            return c
        if self.config.mode=='frozen':
            return next_measure(poly,position,'lookahead',self.config.lateral)
        if self.config.mode=='gain':
            return self.gain(poly,position)
        if self.config.mode!='rollout':
            raise ValueError('Unknown localizer mode')
        ranked=[]
        for q in self.candidates(poly,position):
            future=[]
            for child,near in self.children(poly,q,self.config.samples):
                cc,rr=circle(child)
                if rr <= CLEAR_RADIUS:
                    future.append(float(np.linalg.norm(cc-q)/5+5))
                else:
                    q2=self.gain(child,q,compact=True)
                    continuation=[self.terminal(grand,q2) for grand,_ in self.children(child,q2,1)]
                    future.append(float(np.linalg.norm(q2-q)/5+5+np.mean(continuation)))
            ranked.append((float(np.linalg.norm(q-position)/5+5+np.mean(future)),q))
        return min(ranked,key=lambda item:item[0])[1]
