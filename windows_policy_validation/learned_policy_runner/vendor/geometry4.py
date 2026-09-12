"""Conservative directional search geometry; no environment state access."""
from pathlib import Path
import sys
import math
import itertools
from functools import lru_cache
import numpy as np
from scipy.spatial import Delaunay
from shapely.geometry import Polygon,Point
from shapely.ops import unary_union
sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'B题第三问/code'))
from geometry3 import (DOMAIN, disk_outer, observe, circle, clip, clear_point,
                       bearing_clip, route_order, EPS)


def mesh(spacing=999., offset=(0.,0.), rotation=0.):
    base=np.array([(i+j/2,j*math.sqrt(3)/2) for i in range(-5,6) for j in range(-5,6)])
    c,s=math.cos(rotation),math.sin(rotation)
    pts=(base*spacing+np.array(offset))@np.array([[c,s],[-s,c]])
    triangles=[]
    for inds in Delaunay(pts).simplices:
        if Polygon(pts[inds]).intersects(DOMAIN): triangles.append(inds)
    used=sorted(set(int(i) for tri in triangles for i in tri))
    remap={j:i for i,j in enumerate(used)}
    return pts[used],np.array([[remap[int(i)] for i in tri] for tri in triangles])


class Certificate:
    """Union of explicitly witnessed short-edge triangles, never sampled area."""
    def __init__(self,general=False):
        self.points=[]
        self.remaining=DOMAIN
        self.general=general
        self.disks=[]

    def add(self,q):
        q=np.asarray(q,float)
        if any(np.linalg.norm(p-q)<1e-6 for p in self.points): return
        limit=1999.5 if self.general else 999.5
        near=[i for i,p in enumerate(self.points) if np.linalg.norm(p-q)<=limit]
        disk=Point(*q).buffer(999.8,quad_segs=64) if self.general else None
        pieces=[]
        for i,j in itertools.combinations(near,2):
            a,b=self.points[i],self.points[j]
            if np.linalg.norm(a-b)<=limit:
                tri=Polygon([q,a,b])
                if tri.area>1e-6:
                    if self.general:tri=tri.intersection(disk).intersection(self.disks[i]).intersection(self.disks[j])
                    if not tri.is_empty:pieces.append(tri)
        self.points.append(q)
        self.disks.append(disk)
        if pieces: self.remaining=self.remaining.difference(unary_union(pieces))


@lru_cache(maxsize=32)
def ring_plan(ni=8,no=12,ri=995.,ro=1866.,rotation=0.):
    a=np.arange(ni)*2*math.pi/ni+rotation
    b=np.arange(no)*2*math.pi/no+rotation
    pts=np.vstack(([0,0],ri*np.column_stack((np.cos(a),np.sin(a))),ro*np.column_stack((np.cos(b),np.sin(b)))))
    disks=[Point(*p).buffer(999.8,quad_segs=64) for p in pts]
    pieces=[];indices=[]
    for ids in itertools.combinations(range(len(pts)),3):
        i,j,k=ids
        if max(np.linalg.norm(pts[a]-pts[b]) for a,b in ((i,j),(i,k),(j,k)))>1999.5:continue
        part=Polygon(pts[list(ids)])
        if part.area<1e-6:continue
        for t in ids:part=part.intersection(disks[t])
        if not part.is_empty and part.area>1e-6:pieces.append(part);indices.append(ids)
    cover=unary_union(pieces)
    if not DOMAIN.difference(cover).is_empty:raise RuntimeError('Ring plan lacks a continuous coverage certificate')
    return pts,np.asarray(indices),pieces


def pair_probes(poly,anchor,angle,fraction=.5):
    e=np.array([math.cos(math.radians(angle)),math.sin(math.radians(angle))])
    n=np.array([-e[1],e[0]])
    local=poly-np.asarray(anchor)
    xx,yy=local@e,local@n
    cut=float(xx.min()+fraction*np.ptp(xx))
    h=float(max(abs(yy.min()),abs(yy.max()))+.1)
    points=[np.asarray(anchor)+cut*e+h*n,np.asarray(anchor)+cut*e-h*n]
    bound=max(np.linalg.norm(poly-q,axis=1).max() for q in points)
    if cut<=0 or bound>999.5: raise RuntimeError('Paired probe certificate precondition failed')
    return points,e,cut,bound


def optical_grid(poly,position,step=27.,bearing=None):
    """Finite cover: each square of side 27 lies inside its 19.1 m disk."""
    # Orient along principal extent to avoid covering a long diagonal bounding box.
    if bearing is None:
        vals,vec=np.linalg.eigh(np.cov(poly.T));basis=vec[:,np.argsort(vals)[::-1]]
    else:
        a=math.radians(bearing);basis=np.array([[math.cos(a),-math.sin(a)],[math.sin(a),math.cos(a)]])
    coords=poly@basis
    lo,hi=coords.min(axis=0),coords.max(axis=0)
    count=np.maximum(1,np.ceil((hi-lo)/step).astype(int))
    axes=[np.linspace(lo[k],hi[k],count[k]+1) for k in range(2)]
    points=[]
    region=Polygon(coords)
    for i in range(count[0]):
        for j in (range(count[1]) if i%2==0 else range(count[1]-1,-1,-1)):
            x0,x1=axes[0][i:i+2];y0,y1=axes[1][j:j+2]
            cell=Polygon([(x0,y0),(x1,y0),(x1,y1),(x0,y1)])
            if region.intersects(cell): points.append(np.array([(x0+x1)/2,(y0+y1)/2])@basis.T)
    optimized=[points[i] for i in route_order(position,points)]
    def length(path):return np.linalg.norm(path[0]-position)+sum(np.linalg.norm(a-b) for a,b in zip(path[:-1],path[1:]))
    return min([points,points[::-1],optimized],key=length)


def route_multistart(position,points,starts=6):
    """Deterministic multiple starts plus 2-opt and single-node relocation."""
    if len(points)<3:return route_order(position,points)
    pts=np.asarray(points);n=len(pts)
    d=np.linalg.norm(pts[:,None,:]-pts[None,:,:],axis=2)
    root=np.linalg.norm(pts-position,axis=1)
    def cost(path):return root[path[0]]+sum(d[a,b] for a,b in zip(path[:-1],path[1:]))
    best=route_order(position,points);bestcost=cost(best)
    for first in np.argsort(root)[:min(starts,n)]:
        route=[int(first)];remaining=set(range(n))-{int(first)}
        while remaining:
            j=min(remaining,key=lambda j:d[route[-1],j]);route.append(j);remaining.remove(j)
        for iteration in range(8):
            change=False
            for i in range(n-1):
                for j in range(i+1,n):
                    old=root[route[i]] if i==0 else d[route[i-1],route[i]]
                    new=root[route[j]] if i==0 else d[route[i-1],route[j]]
                    if j+1<n:old+=d[route[j],route[j+1]];new+=d[route[i],route[j+1]]
                    if new<old-1e-7:route[i:j+1]=reversed(route[i:j+1]);change=True
            current=cost(route)
            bestmove=None;gain=0.
            for i in range(n):
                short=route[:i]+route[i+1:];v=route[i]
                # Removal contribution, followed by the insertion contribution.
                removed=(root[v] if i==0 else d[route[i-1],v])+(d[v,route[i+1]] if i+1<n else 0)
                bridge=(root[route[i+1]] if i==0 else d[route[i-1],route[i+1]]) if i+1<n else 0
                for j in range(n):
                    inserted=(root[v] if j==0 else d[short[j-1],v])+(d[v,short[j]] if j<n-1 else 0)
                    before=(root[short[j]] if j==0 else d[short[j-1],short[j]]) if j<n-1 else 0
                    delta=bridge-removed+inserted-before
                    if delta<gain-1e-7:gain=delta;bestmove=(i,j)
            if bestmove:
                i,j=bestmove;v=route.pop(i);route.insert(j,v);change=True
            if not change:break
        value=cost(route)
        if value<bestcost:best,bestcost=route,value
    return best
