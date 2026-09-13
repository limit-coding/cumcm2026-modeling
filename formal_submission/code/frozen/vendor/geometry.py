"""B1: bearing half-planes, sorted-deque intersection, diameter and covering disk.

Coordinates: metres; bearings: degrees CCW from east; input is one source.
No target-area disk, range disk, or artificial bounding box is silently added.
Float64 solver: ambiguous/ill-conditioned geometry raises NumericalGeometryError.
"""
from itertools import combinations
from collections import deque
import math
import numpy as np
from scipy.optimize import linprog


class NumericalGeometryError(RuntimeError):
    pass


def cross(a, b):
    return float(a[0]*b[1]-a[1]*b[0])


def hull(points):
    """Andrew monotone chain; CCW, without repeated or collinear vertices."""
    p = sorted(set(map(tuple, np.asarray(points, dtype=float))))
    if len(p) <= 1:
        return np.asarray(p).reshape(-1, 2)
    def chain(seq):
        out = []
        for q in seq:
            while len(out) >= 2 and cross(np.subtract(out[-1], out[-2]),
                                          np.subtract(q, out[-1])) <= 0:
                out.pop()
            out.append(q)
        return out
    return np.asarray(chain(p)[:-1] + chain(p[::-1])[:-1])


def bearing_halfplanes(stations, bearings_deg, epsilon_deg=1.0):
    s = np.asarray(stations, dtype=float)
    th = np.asarray(bearings_deg, dtype=float)
    if s.ndim != 2 or s.shape[1] != 2 or th.shape != (len(s),):
        raise ValueError('stations must be n by 2; bearings must have length n')
    if not (np.isfinite(s).all() and np.isfinite(th).all()):
        raise ValueError('all input values must be finite')
    if not 0 < epsilon_deg < 90:
        raise ValueError('epsilon must be strictly between 0 and 90 degrees')
    th = th % 360.0
    lo, hi = np.deg2rad(th-epsilon_deg), np.deg2rad(th+epsilon_deg)
    A = np.empty((2*len(s), 2))
    A[0::2] = np.column_stack((np.sin(lo), -np.cos(lo)))
    A[1::2] = np.column_stack((-np.sin(hi), np.cos(hi)))
    b = np.einsum('ij,ij->i', A, np.repeat(s, 2, axis=0))
    return A, b


def _lp(c, A, b, bounds):
    r = linprog(c, A_ub=A, b_ub=b, bounds=bounds, method='highs',
                options={'primal_feasibility_tolerance': 1e-9,
                         'dual_feasibility_tolerance': 1e-9})
    if r.status not in (0, 2, 3):
        raise NumericalGeometryError('LP failed: '+r.message)
    return r


def polar_polygon(A, b, center):
    """O(m log m) geometric core, given a strictly feasible interior point.

    Returns CCW primal vertices. None means a certified nontrivial recession
    direction from the dual hull. A near-zero dual edge offset is ambiguous.
    """
    slack = b-A@center
    if np.min(slack) <= 0:
        raise NumericalGeometryError('strict interior point required')
    q = A/slack[:, None]
    qscale = np.max(np.linalg.norm(q, axis=1))
    q = q/qscale
    h = hull(q)
    if len(h) < 3:
        return None
    verts = []
    for u, v in zip(h, np.roll(h, -1, axis=0)):
        det = cross(u, v)
        if det < -1e-13:
            return None
        if det <= 1e-13:
            raise NumericalGeometryError('dual hull touches origin or is ill-conditioned')
        # u.z=v.z=1/qscale, solved by Cramer's rule.
        z = np.array([v[1]-u[1], u[0]-v[0]])/(det*qscale)
        verts.append(center+z)
    return np.asarray(verts)


def max_violation(A, b, vertices):
    """Check all halfplanes using ordered support queries, O(m log m + h).

    Avoid allocating an m by h matrix or performing m*h dot products.
    """
    v=np.asarray(vertices)
    order=np.argsort(np.arctan2(A[:,1],A[:,0]))
    j=int(np.argmax(v@A[order[0]]))
    maximum=-math.inf
    for i in order:
        a=A[i]
        steps=0
        while float(a@v[(j+1)%len(v)]) > float(a@v[j]):
            j=(j+1)%len(v)
            steps+=1
            if steps>len(v):
                raise NumericalGeometryError('support scan failed')
        maximum=max(maximum,float(a@v[j]-b[i]))
    return maximum


def deque_polygon(A,b):
    """Angle-sort plus deque half-plane intersection, O(m log m), O(m) space.

    Fast path only: return None for empty, unbounded, degenerate or numerically
    ambiguous data; the diagnostic LP fallback distinguishes those cases.
    """
    # Remove exactly identical normal directions, retaining the tighter bound.
    unique={}
    for a,beta in zip(A,b):
        key=tuple(a)
        unique[key]=min(unique.get(key,math.inf),float(beta))
    lines=[(np.asarray(a),beta) for a,beta in unique.items()]
    lines.sort(key=lambda line:math.atan2(line[0][1],line[0][0]))
    if len(lines)<3:return None
    angles=np.array([math.atan2(a[1],a[0]) for a,_ in lines])
    gaps=np.diff(np.r_[angles,angles[0]+2*math.pi])
    if np.max(gaps)>=math.pi-1e-12:return None
    def intersection(u,v):
        a,bb=u;c,dd=v;det=cross(a,c)
        if abs(det)<1e-13:
            raise NumericalGeometryError('parallel or near-parallel active lines')
        return np.array([bb*c[1]-a[1]*dd,a[0]*dd-bb*c[0]])/det
    def outside(line,p):
        return float(line[0]@p-line[1])>1e-12
    q=deque()
    try:
        for line in lines:
            while len(q)>1 and outside(line,intersection(q[-2],q[-1])):
                q.pop()
            while len(q)>1 and outside(line,intersection(q[0],q[1])):
                q.popleft()
            if q and abs(cross(q[-1][0],line[0]))<1e-13:return None
            q.append(line)
        while len(q)>2 and outside(q[0],intersection(q[-2],q[-1])):
            q.pop()
        while len(q)>2 and outside(q[-1],intersection(q[0],q[1])):
            q.popleft()
        if len(q)<3:return None
        lines=list(q)
        vertices=np.array([intersection(lines[i],lines[(i+1)%len(lines)])
                           for i in range(len(lines))])
    except NumericalGeometryError:
        return None
    if not np.isfinite(vertices).all():return None
    # Cleaning also makes triple-line intersections safe for rotating calipers.
    vertices=hull(vertices)
    if len(vertices)<3:return None
    center=vertices.mean(axis=0)
    if np.min(b-A@center)<=1e-10:return None
    violation=max_violation(A,b,vertices)
    if violation>1e-9:return None
    return vertices,center,max(0.,violation)


def intersect_halfplanes(A, b, origin=None, scale=1000.0):
    """General entry point. Status: polygon / empty / unbounded / point / segment.

    The O(m log m) deque path handles ordinary bounded polygons without LP.
    Exceptional inputs use LP diagnosis and a polar-dual fallback.
    Degenerate results are accepted only with a pair of opposite inequalities
    that certifies an affine equality; otherwise request higher precision.
    """
    A, b = np.asarray(A, float), np.asarray(b, float)
    origin = np.zeros(2) if origin is None else np.asarray(origin, float)
    if len(A) == 0:
        return {'status': 'unbounded', 'vertices': np.empty((0, 2))}
    norms = np.linalg.norm(A, axis=1)
    if np.any(norms == 0) or scale <= 0:
        raise ValueError('nonzero normals and positive scale required')
    A, b = A/norms[:, None], b/norms
    bn = (b-A@origin)/scale
    fast=deque_polygon(A,bn)
    if fast is not None:
        v,center,violation=fast
        return {'status':'polygon', 'vertices':v*scale+origin,
                'interior':center*scale+origin, 'algorithm':'sorted_deque',
                'max_halfplane_violation_m':violation*scale}
    c = _lp([0, 0, -1], np.column_stack((A, np.ones(len(A)))), bn,
            [(None, None), (None, None), (0, 1)])
    if c.status == 2:
        return {'status': 'empty', 'vertices': np.empty((0, 2))}
    center, t = c.x[:2], c.x[2]
    if t > 1e-9:
        try:
            v = polar_polygon(A, bn, center)
        except NumericalGeometryError:
            v = None
        if v is not None:
            violation = max_violation(A,bn,v)
            if violation > 1e-7:
                raise NumericalGeometryError('reconstructed vertices violate constraints')
            return {'status':'polygon', 'vertices':v*scale+origin,
                    'interior':center*scale+origin, 'capped_clearance_m':float(t*scale),
                    'algorithm':'lp_polar_fallback',
                    'max_halfplane_violation_m':max(0.0, violation*scale)}
    # Four coordinate LPs distinguish boundedness without any artificial box.
    extrema = []
    for objective in ([1,0], [-1,0], [0,1], [0,-1]):
        r = _lp(objective, A, bn, [(None,None)]*2)
        if r.status == 3:
            return {'status':'unbounded', 'vertices':np.empty((0,2))}
        if r.status != 0:
            raise NumericalGeometryError('inconsistent LP statuses')
        extrema.append(r.x)
    if t > 1e-9:
        raise NumericalGeometryError('bounded polygon is too ill-conditioned for float64')
    extrema = np.asarray(extrema)
    if np.max(np.ptp(extrema, axis=0)) <= 2e-13:
        v = extrema.mean(axis=0)*scale+origin
        return {'status':'point', 'vertices':v.reshape(1,2)}
    # In R2 a nontrivial segment has opposite active normals defining its line.
    # Very small positive widths are not silently collapsed to zero.
    pair = None
    for i, j in combinations(range(len(A)), 2):
        if np.linalg.norm(A[i]+A[j]) <= 2e-14 and abs(bn[i]+bn[j]) <= 2e-14:
            pair = i, j
            break
    if pair is None:
        raise NumericalGeometryError('near-degenerate geometry needs higher precision')
    i, _ = pair
    p = A[i]*bn[i]
    d = np.array([-A[i,1], A[i,0]])
    left, right = -math.inf, math.inf
    for a, beta in zip(A, bn):
        k, w = float(a@d), float(beta-a@p)
        if abs(k) < 2e-14:
            if w < -1e-10:
                raise NumericalGeometryError('degeneracy certificate inconsistent')
        elif k > 0:
            right = min(right, w/k)
        else:
            left = max(left, w/k)
    if not np.isfinite([left,right]).all():
        return {'status':'unbounded', 'vertices':np.empty((0,2))}
    if right < left-1e-10:
        raise NumericalGeometryError('interval endpoints inconsistent')
    v = np.array([p+left*d, p+right*d])*scale+origin
    if np.linalg.norm(v[1]-v[0]) <= scale*2e-13:
        return {'status':'point', 'vertices':v[:1]}
    return {'status':'segment', 'vertices':v}


def diameter(vertices):
    """Rotating calipers, O(h), squared distances and parallel-edge ties."""
    p = np.asarray(vertices, float)
    n = len(p)
    if not n:
        return None, None
    if n == 1:
        return 0.0, (0,0)
    if n == 2:
        return float(np.linalg.norm(p[0]-p[1])), (0,1)
    best, pair, j = -1.0, (0,0), 1
    def update(a, b):
        nonlocal best, pair
        z = p[a]-p[b]
        d2 = float(z@z)
        if d2 > best:
            best, pair = d2, (a,b)
    for i in range(n):
        ni = (i+1)%n
        edge = p[ni]-p[i]
        def area(k):
            return cross(edge, p[k]-p[i])
        steps = 0
        while area((j+1)%n) > area(j):
            j = (j+1)%n
            steps += 1
            if steps > n:
                raise NumericalGeometryError('vertices are not a CCW convex polygon')
        update(i,j)
        update(ni,j)
        nj = (j+1)%n
        if abs(area(nj)-area(j)) <= 1e-12*max(1,abs(area(j))):
            update(i,nj)
            update(ni,nj)
    return math.sqrt(best), pair


def diameter_brute(p):
    best, pair = 0.0, (0,0)
    for i,j in combinations(range(len(p)),2):
        d = float(np.linalg.norm(p[i]-p[j]))
        if d > best:
            best,pair = d,(i,j)
    return best,pair


def enumeration_polygon(A,b,tol=1e-7):
    """O(m^3) independent small-instance oracle, bounded 2D inputs only."""
    out=[]
    for i,j in combinations(range(len(A)),2):
        det = cross(A[i],A[j])
        if abs(det) < 1e-13:
            continue
        x = np.linalg.solve(A[[i,j]],b[[i,j]])
        if np.max(A@x-b) <= tol:
            out.append(x)
    return hull(out)


def enclosing_circle(p, seed=20260910):
    """Randomized incremental minimum enclosing circle, expected O(h).

    The final radius is recomputed as the maximum vertex distance, for a
    direct numerical coverage check. This is not interval-certified arithmetic.
    """
    p = np.asarray(p,float)
    if not len(p):
        return None,None
    offset = p.mean(axis=0)
    order=np.random.default_rng(seed).permutation(len(p))
    q=p[order]-offset
    c,r=np.zeros(2),-1.0
    def outside(x,c,r):
        return r < 0 or np.linalg.norm(x-c)>r+1e-11*max(1,r)
    for i in range(len(q)):
        if outside(q[i],c,r):
            c,r=q[i].copy(),0.0
            for j in range(i):
                if outside(q[j],c,r):
                    c=(q[i]+q[j])/2
                    r=float(np.linalg.norm(q[i]-q[j])/2)
                    for k in range(j):
                        if outside(q[k],c,r):
                            u,v=q[j]-q[i],q[k]-q[i]
                            mat=2*np.array([u,v])
                            if abs(cross(u,v)) <= 1e-14*np.linalg.norm(u)*np.linalg.norm(v):
                                pts=q[[i,j,k]]
                                _,pair=diameter_brute(pts)
                                c=(pts[pair[0]]+pts[pair[1]])/2
                            else:
                                c=q[i]+np.linalg.solve(mat,[u@u,v@v])
                            r=float(np.max(np.linalg.norm(q[[i,j,k]]-c,axis=1)))
    c=c+offset
    r=float(np.max(np.linalg.norm(p-c,axis=1)))
    return c,r


def solve(stations, bearings_deg, epsilon_deg=1.0):
    A,b=bearing_halfplanes(stations,bearings_deg,epsilon_deg)
    s=np.asarray(stations,float)
    result=intersect_halfplanes(A,b,origin=s.mean(axis=0) if len(s) else None)
    if result['status']=='empty':
        result['diameter_m']=None
    elif result['status']=='unbounded':
        result['diameter_m']=math.inf
    else:
        v=result['vertices']
        D,pair=diameter(v)
        midpoint=(v[pair[0]]+v[pair[1]])/2
        distances=np.linalg.norm(v-midpoint,axis=1)
        excess=float(np.max(distances)-D/2)
        center,radius=enclosing_circle(v)
        result.update(diameter_m=D,diameter_pair=pair,
                      diameter_midpoint=midpoint,
                      diameter_disk_covers=excess<=1e-8*max(1,D),
                      diameter_disk_excess_m=excess,
                      mec_center=center,mec_radius_m=radius,
                      mec_diameter_m=2*radius)
    return result


def serializable(x):
    if isinstance(x,dict):return {k:serializable(v) for k,v in x.items()}
    if isinstance(x,np.ndarray):return x.tolist()
    if isinstance(x,(np.integer,np.floating)):return x.item()
    if isinstance(x,float) and not math.isfinite(x):return str(x)
    if isinstance(x,(list,tuple)):return [serializable(v) for v in x]
    return x


if __name__=='__main__':
    import argparse,json
    parser=argparse.ArgumentParser()
    parser.add_argument('input',help='JSON with stations, bearings_deg, optional epsilon_deg')
    parser.add_argument('--out')
    args=parser.parse_args()
    with open(args.input,encoding='utf8') as f:data=json.load(f)
    answer=json.dumps(serializable(solve(**data)),ensure_ascii=False,indent=2,allow_nan=False)
    if args.out:
        with open(args.out,'w',encoding='utf8') as f:f.write(answer+'\n')
    else:print(answer)
