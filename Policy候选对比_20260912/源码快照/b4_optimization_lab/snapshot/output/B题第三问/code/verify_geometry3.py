"""Independent analytic and containment checks, no empirical optimality claims."""
from pathlib import Path
import json
import math
import numpy as np
from scipy.optimize import minimize
from shapely.geometry import Point, Polygon
from geometry3 import *


def main():
    rng=np.random.default_rng(20260911)
    max_gap=0.
    for rotation in np.arange(72)*math.pi/216:
        for rho in (1125.,1425.,1725.):
            for q,cell in zip(stations(rho,rotation),sectors(rotation)):
                residual=cell.difference(cover_disk([0,0])).difference(cover_disk(q))
                max_gap=max(max_gap,residual.area)
    assert max_gap==0.
    inscribed_radius=999.8*math.cos(math.pi/256)
    outer_radius=(1800.+1e-6)/math.cos(math.pi/128)
    corner_max=max(math.sqrt(t*t+rho*rho-2*t*rho*math.cos(math.pi/6))
                   for t in (inscribed_radius,outer_radius) for rho in (1125.,1725.))
    assert corner_max < inscribed_radius-.16
    containment=0
    contraction=0.
    for i in range(600):
        t=rng.uniform(0,2*math.pi)
        g=1800*np.sqrt(rng.random())*np.array([np.cos(t),np.sin(t)])
        b=rng.uniform(0,2*math.pi)
        p=g-rng.uniform(5.001,1500)*np.array([np.cos(b),np.sin(b)])
        poly=disk_outer([0,0],1800.)
        for j in range(7):
            dist=np.linalg.norm(g-p)
            if dist<=5:
                break
            theta=round((math.degrees(math.atan2(g[1]-p[1],g[0]-p[0]))+(-1 if i%2 else 1))%360,2)%360
            poly=observe(poly,p,theta)
            assert Polygon(poly).buffer(1e-5).covers(Point(*g))
            containment+=1
            c,r=circle(poly)
            if j:
                contraction=max(contraction,r/previous_r)
                assert r <= previous_r*.501 +1e-4
            if r <=19.8:
                q=clear_point(poly,p)
                assert np.linalg.norm(q-g)<20
                break
            previous_r=r
            p=c
        else:
            raise AssertionError('center contraction did not terminate')
    # Check enclosing disk against an independent constrained convex solve.
    max_mec_error=0.
    for i in range(80):
        points=rng.normal(size=(rng.integers(3,20),2))*rng.uniform(1,500)
        c,r=circle(points)
        opt=minimize(lambda z:z[2],np.r_[c,r],constraints=[{'type':'ineq',
            'fun':lambda z:z[2]-np.linalg.norm(points-z[:2],axis=1)}],
            method='SLSQP',bounds=[(None,None),(None,None),(0,None)],
            options={'ftol':1e-8,'maxiter':300})
        assert opt.success or abs(opt.fun-r)<1e-4
        max_mec_error=max(max_mec_error,abs(opt.fun-r))
    assert max_mec_error<1e-3
    result=dict(sector_cases=72*3*6,uncovered_area_m2=max_gap,
                trajectories=600,truth_containment_checks=containment,
                max_observed_center_contraction=contraction,mec_reference_cases=80,
                max_mec_radius_difference_m=max_mec_error,
                epsilon_deg=EPS_DEG,sector_radius_interval=[1125,1725],
                theoretical_rho_min=1800*math.cos(math.pi/6)-math.sqrt(1000**2-900**2),
                theoretical_center_factor=1/(2*math.cos(EPS)))
    result.update(inner_coverage_radius_m=inscribed_radius,outer_domain_radius_m=outer_radius,
                  analytic_sector_distance_upper_m=corner_max,
                  analytic_sector_margin_m=inscribed_radius-corner_max)
    (Path(__file__).resolve().parents[1]/'results/geometry_verification.json').write_text(json.dumps(result,indent=2))
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    main()
