"""Persist conservative position sets associated with continuous angle sectors."""
import bootstrap_joint
import math
import numpy as np
from scipy.spatial import ConvexHull
from geometry4 import clip
from orientation_geometry import directions

def intersect_convex(poly,other):
    """Intersect convex polygons using normalized, outward half-plane normals."""
    edges=np.roll(other,-1,axis=0)-other
    area2=float(np.sum(other[:,0]*np.roll(other[:,1],-1)-other[:,1]*np.roll(other[:,0],-1)))
    sense=1. if area2>=0 else -1.
    for point,edge in zip(other,edges):
        length=float(np.linalg.norm(edge))
        if length<1e-12:continue
        normal=sense*np.array([edge[1],-edge[0]])/length
        poly=clip(poly,normal,float(normal@point)+1e-6)
        if len(poly)<3:return None
    return poly

class SectorBank:
    def __init__(self,bins,rounds):
        self.bins=bins;self.rounds=rounds;self.regions=None
        self.slack=2*math.sin(math.pi/(2*bins))

    def update(self,poly,positives,negatives):
        stats=dict(active=False,sectors_examined=0,qualified_negative_uses=0,surviving_sectors=0)
        if self.regions is None:
            if not positives or not any(np.max(np.linalg.norm(poly-q,axis=1))<=999.5 for q in negatives):
                return poly,stats
            self.regions=[poly.copy() for _ in range(self.bins)]
        stats['active']=True
        for i,u in enumerate(directions(self.bins)):
            region=self.regions[i]
            if region is None:continue
            region=intersect_convex(region,poly)
            if region is None:self.regions[i]=None;continue
            for _ in range(self.rounds):
                stats['sectors_examined']+=1
                # Every bound uses the current sector's outer position set.
                for point,sign in [(p,1.) for p in positives]+[(q,-1.) for q in negatives]:
                    maximum=float(np.max(np.linalg.norm(region-point,axis=1)))
                    if sign<0:
                        if maximum>999.5:continue
                        stats['qualified_negative_uses']+=1
                    region=clip(region,sign*u,float(sign*(u@point)+self.slack*maximum+1e-6))
                    if len(region)<3:region=None;break
                if region is None:break
            self.regions[i]=region
        remaining=[r for r in self.regions if r is not None]
        if not remaining:raise RuntimeError('Joint orientation state became empty')
        stats['surviving_sectors']=len(remaining)
        points=np.concatenate(remaining)
        hull=points[ConvexHull(points).vertices]
        return hull,stats
