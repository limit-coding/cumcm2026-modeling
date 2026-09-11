"""Counterexamples and full-region coverage checks for the requested criterion."""
import bootstrap_batch
from bootstrap_batch import HERE
import json, math
import numpy as np
from shapely.geometry import Polygon
from shapely.ops import unary_union
from geometry3 import circle, clear_point, DOMAIN, cover_disk
from geometry_groups import points, selected_radius


def main():
    slender = np.array([[-50.,-.1],[50.,-.1],[50.,.1],[-50.,.1]])
    c,r = circle(slender)
    assert Polygon(slender).area < math.pi*20**2 and r > 20
    assert clear_point(slender, np.zeros(2)) is None
    angles=np.arange(3)*2*math.pi/3
    triangle=22*np.c_[np.cos(angles),np.sin(angles)]
    diameter=max(np.linalg.norm(a-b) for a in triangle for b in triangle)
    assert diameter<40 and circle(triangle)[1]>20
    small=slender*.19
    q=clear_point(small,np.array([100.,100.]))
    assert q is not None and np.max(np.linalg.norm(small-q,axis=1))<=19.80001
    a,b=points(3,selected_radius(3))
    six=unary_union([cover_disk(q) for q in np.vstack((a,b))])
    center_gap=DOMAIN.difference(six)
    assert not center_gap.is_empty
    assert DOMAIN.difference(unary_union([six,cover_disk([0,0])])).is_empty
    result=dict(slender_area_m2=Polygon(slender).area,slender_mec_radius_m=r,
                triangle_diameter_m=float(diameter),triangle_mec_radius_m=circle(triangle)[1],
                safe_clear_max_vertex_distance_m=float(np.max(np.linalg.norm(small-q,axis=1))),
                six_station_uncovered_area_m2=center_gap.area,
                center_completes_coverage=True,passed=True)
    (HERE/'results/geometry_checks.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
