"""Conservative geometry for B3; no simulator or hidden-data imports."""
from pathlib import Path
import sys
import math
import numpy as np
from shapely.geometry import Polygon, Point

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'B题第一问/code'))
from geometry import enclosing_circle

EPS_DEG = 1.0051  # physical 1 degree + 0.005 quantization + tolerance
EPS = math.radians(EPS_DEG)
N_DISK = 128
ANGLES = np.arange(N_DISK) * (2 * math.pi / N_DISK)
UNIT = np.column_stack((np.cos(ANGLES), np.sin(ANGLES)))


def disk_outer(p, radius):
    return np.asarray(p) + (radius + 1e-6) / math.cos(math.pi/N_DISK) * UNIT


def clip(poly, a, b):
    if not len(poly):
        return poly
    val = poly @ a - b - 1e-7
    inside = val <= 0
    if inside.all():
        return poly
    if not inside.any():
        return np.empty((0, 2))
    out = []
    for i in range(len(poly)):
        j = (i+1) % len(poly)
        if inside[i]:
            out.append(poly[i])
        if inside[i] != inside[j]:
            t = val[i] / (val[i] - val[j])
            out.append(poly[i] + t*(poly[j]-poly[i]))
    return np.array(out)


def bearing_clip(poly, p, angle):
    lo, hi = math.radians(angle)-EPS, math.radians(angle)+EPS
    for a in (np.array([math.sin(lo), -math.cos(lo)]),
              np.array([-math.sin(hi), math.cos(hi)])):
        poly = clip(poly, a, a @ p)
    return poly


def observe(poly, p, angle, radius=1500.):
    poly = bearing_clip(poly, np.asarray(p), angle)
    # Circumscribed polygon: every true range disk remains inside.
    for a in UNIT:
        poly = clip(poly, a, radius + a @ p)
    if not len(poly):
        raise RuntimeError('Empty conservative localization set: inconsistent observations')
    return poly


def circle(poly):
    c, r = enclosing_circle(poly)
    return c, r + 1e-6


def cover_disk(p):
    # Strictly inside guaranteed 1000 m disk, including polygon edges.
    return Point(*p).buffer(999.8, quad_segs=64)


DOMAIN = Polygon(disk_outer([0, 0], 1800.))


def stations(rho=1125., rotation=0.):
    t = np.arange(6)*math.pi/3 + rotation
    return rho*np.column_stack((np.cos(t), np.sin(t)))


def sectors(rotation=0.):
    out=[]
    for t in np.arange(6)*math.pi/3+rotation:
        poly=disk_outer([0,0],1800.)
        for a in (np.array([math.sin(t-math.pi/6),-math.cos(t-math.pi/6)]),
                  np.array([-math.sin(t+math.pi/6),math.cos(t+math.pi/6)])):
            poly=clip(poly,a,0.)
        out.append(Polygon(poly))
    return out


def flexible_route(position, points, radial_indices, improve=True):
    """Alternating open 2-opt and coordinate minimization on safe radial segments."""
    from scipy.optimize import minimize_scalar
    coords=np.array(points,float)
    for _ in range(3):
        order=route_order(position,list(coords),improve)
        for k,i in enumerate(order):
            if i not in radial_indices:
                continue
            direction=coords[i]/np.linalg.norm(coords[i])
            prev=position if k==0 else coords[order[k-1]]
            nxt=None if k==len(order)-1 else coords[order[k+1]]
            def cost(r):
                q=r*direction
                return np.linalg.norm(q-prev)+(np.linalg.norm(q-nxt) if nxt is not None else 0.)
            opt=minimize_scalar(cost,bounds=(1125.,1725.),method='bounded',options={'xatol':.1})
            candidates=(1125.,1725.,opt.x)
            coords[i]=min(candidates,key=cost)*direction
    return route_order(position,list(coords),improve),coords


def clear_point(poly, position):
    c, r = circle(poly)
    if r > 19.8:
        return None
    d = np.linalg.norm(position-c)
    q = c + (position-c)*min(1., max(0., 19.8-r)/max(d, 1e-12))
    assert np.max(np.linalg.norm(poly-q, axis=1)) <= 19.80001
    return q


def next_measure(poly, position, mode='lookahead', lateral=60.):
    c, r = circle(poly)
    if mode == 'center' or r < 35:
        return c
    axis = c-position
    norm = np.linalg.norm(axis)
    if norm < 1e-5:
        axis = poly[np.argmax(np.linalg.norm(poly-c, axis=1))]-c
        norm = np.linalg.norm(axis)
    e = axis/max(norm, 1e-12)
    n = np.array([-e[1], e[0]])
    candidates = [c]
    for frac in (.65, 1.):
        for side in (-1, 1):
            for offset in (lateral, 2*lateral):
                candidates.append(position + frac*(c-position) + side*min(offset, .5*r)*n)
    # Discrete scenarios rank candidates only; they are never a guarantee.
    samples = np.vstack((poly[::max(1,len(poly)//5)], c))
    best = (math.inf, c)
    for q in candidates:
        if np.max(np.linalg.norm(poly-q, axis=1)) > 999.5:
            continue
        costs = []
        for g in samples:
            delta = g-q
            if np.linalg.norm(delta) < 5:
                costs.append(5.)
                continue
            true = math.degrees(math.atan2(delta[1], delta[0]))
            for err in (-1., 0., 1.):
                child = bearing_clip(poly, q, true+err)
                cc, rr = circle(child)
                # Require every sampled branch to improve; actual fallback below.
                cost = max(0., np.linalg.norm(cc-q)-max(0.,19.8-rr))/5
                cost += 5. + 5.*max(0., math.log2(max(rr,19.8)/19.8))
                costs.append(cost)
        score = np.linalg.norm(q-position)/5 + 5 + .65*np.mean(costs) + .35*max(costs)
        if score < best[0]:
            best = (score, q)
    return best[1]


def route_order(position, points, improve=True):
    """Open nearest-neighbor path and 2-opt; no return-to-origin edge."""
    if not points:
        return []
    coords = np.array(points)
    dist = np.linalg.norm(coords[:,None,:]-coords[None,:,:], axis=2)
    start = np.linalg.norm(coords-position, axis=1)
    remaining = set(range(len(points)))
    route = []
    while remaining:
        j = min(remaining, key=lambda j: start[j] if not route else dist[route[-1],j])
        route.append(j)
        remaining.remove(j)
    if improve:
        for _ in range(10):
            changed = False
            for i in range(len(route)-1):
                for j in range(i+1, len(route)):
                    before = (start[route[i]] if i==0 else dist[route[i-1],route[i]])
                    after = (start[route[j]] if i==0 else dist[route[i-1],route[j]])
                    if j+1 < len(route):
                        before += dist[route[j],route[j+1]]
                        after += dist[route[i],route[j+1]]
                    if after < before-1e-7:
                        route[i:j+1] = reversed(route[i:j+1])
                        changed = True
            if not changed:
                break
    return route
