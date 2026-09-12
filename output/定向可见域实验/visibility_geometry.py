"""Robust inner visible region from a convex location set and positive sites.

K(P,H) = intersection over vertices v of P of conv(H union {v}).
The finite-vertex reduction is proved in PROOF.md, not a sampling assumption.
"""
import numpy as np
from shapely.geometry import MultiPoint,Polygon,Point
from shapely.ops import nearest_points

def visible_kernel(poly,anchors,margin=.05):
    anchors=np.asarray(anchors,float)
    if len(anchors)<2:return Polygon()
    result=None
    for vertex in poly:
        hull=MultiPoint(np.vstack((anchors,vertex))).convex_hull
        result=hull if result is None else result.intersection(hull)
        if result.is_empty:return result
    # Discard degenerate or numerically narrow kernels; erosion stays inside.
    if result.geom_type!='Polygon':return Polygon()
    result=result.buffer(-margin)
    return result if result.geom_type=='Polygon' else Polygon()

def candidates(kernel,center,position):
    if kernel.is_empty:return []
    out=[np.asarray(nearest_points(kernel,Point(*center))[0].coords[0]),
         np.asarray(kernel.centroid.coords[0])]
    vertices=np.asarray(kernel.exterior.coords)[:-1]
    if len(vertices):
        out.extend(vertices[np.argsort(np.linalg.norm(vertices-center,axis=1))[:3]])
    # Geometry ranking candidates are certified again against the inner set.
    return [p for p in out if kernel.distance(Point(*p))<1e-8 and np.linalg.norm(p-position)>1.]
