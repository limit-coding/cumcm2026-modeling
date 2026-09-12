import math
import numpy as np
from geometry3 import clear_point as original_clear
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
