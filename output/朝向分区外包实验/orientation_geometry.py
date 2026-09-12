"""Conservative position projection of continuous orientation sectors."""
import bootstrap_orientation
from functools import lru_cache
import math
import numpy as np
from scipy.spatial import ConvexHull
from geometry4 import clip

@lru_cache(maxsize=8)
def directions(bins):
    if bins<4:raise ValueError('At least four complete sectors required')
    angles=np.arange(bins)*2*math.pi/bins
    return np.c_[np.cos(angles),np.sin(angles)]

def project_outer(poly,positives,negatives,bins):
    """Retain the true position for any orientation consistent with public evidence.

    Negative observations are usable only when the entire input polygon is
    within 999.5 m of their measurement point. Until one qualifies, retain
    omnidirectional hypotheses by returning the original polygon.
    """
    positive=np.asarray(positives[-8:],float).reshape(-1,2)
    negative=np.asarray(negatives[-8:],float).reshape(-1,2)
    qualified=[q for q in negative if np.max(np.linalg.norm(poly-q,axis=1))<=999.5]
    stats=dict(eligible_negatives=len(qualified),nonempty_sectors=0,sectors=bins)
    if not len(positive) or not qualified:return poly,stats
    slack=2*math.sin(math.pi/(2*bins))
    evidence=[(p,1.) for p in positive]+[(q,-1.) for q in qualified]
    bounds=[slack*float(np.max(np.linalg.norm(poly-p,axis=1)))+1e-6 for p,_ in evidence]
    vertices=[]
    for u in directions(bins):
        region=poly
        for (p,sign),bound in zip(evidence,bounds):
            region=clip(region,sign*u,float(sign*np.dot(u,p)+bound))
            if len(region)<3:break
        if len(region)>=3:
            vertices.extend(region);stats['nonempty_sectors']+=1
    if not vertices:raise RuntimeError('No feasible orientation sector: public evidence inconsistent')
    points=np.asarray(vertices)
    hull=points[ConvexHull(points).vertices]
    return hull,stats
