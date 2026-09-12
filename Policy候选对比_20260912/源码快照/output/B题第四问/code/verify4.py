"""Independent geometry/physics checks and conservative certificate output."""
from pathlib import Path
import json,math
import numpy as np
from shapely.geometry import Polygon,Point
from shapely.ops import unary_union
from geometry4 import *
from experiments4 import DirectionalSession,Scenario,Target,Robot,LocalTransport,ROOT


def verify():
    rng=np.random.default_rng(419220)
    pts,ids,pieces=ring_plan();cover=unary_union(pieces)
    assert cover.covers(DOMAIN)
    gap=cover.boundary.distance(DOMAIN)
    assert gap>1
    # The finite polygonal certificate is continuous; random checks are separate.
    sample_count=12000
    theta=rng.uniform(-math.pi,math.pi,sample_count)
    radius=1800*np.sqrt(rng.random(sample_count));radius[:2000]=1800
    g=radius[:,None]*np.column_stack((np.cos(theta),np.sin(theta)))
    offsets=pts[None,:,:]-g[:,None,:]
    valid=np.linalg.norm(offsets,axis=2)<=1000
    angles=np.sort(np.where(valid,np.arctan2(offsets[:,:,1],offsets[:,:,0]),10),axis=1)
    count=valid.sum(axis=1)
    internal=np.where(np.arange(len(pts)-1)<count[:,None]-1,np.diff(angles,axis=1),0).max(axis=1)
    wrap=angles[:,0]+2*math.pi-angles[np.arange(sample_count),count-1]
    maxgap=np.maximum(internal,wrap)
    assert maxgap.max()<math.pi
    # Construct arbitrary valid first bearings and emission normals at/near boundary.
    cuts=0;checks=0;max_bound=0;max_violation=0
    for i in range(5000):
        target=rng.uniform(-900,900,2)
        angle=rng.uniform(-math.pi,math.pi);distance=rng.uniform(6,1499)
        anchor=target-distance*np.array([math.cos(angle),math.sin(angle)])
        error=rng.choice([-1.,0.,1.]) if i%3==0 else rng.uniform(-1,1)
        reading=round((math.degrees(angle)+error)%360,2)%360
        poly=observe(disk_outer([0,0],1800),anchor,reading)
        probes,e,cut,bound=pair_probes(poly,anchor,reading,fraction=.4)
        max_bound=max(max_bound,bound)
        to_anchor=anchor-target
        # Positive anchor allows normals through the closed half-plane endpoints.
        phi=math.atan2(to_anchor[1],to_anchor[0])+rng.choice([-1,1])*(math.pi/2 if i%2 else rng.uniform(0,math.pi/2))
        normal=np.array([math.cos(phi),math.sin(phi)])
        results=[np.dot(normal,q-target)>=-1e-10 for q in probes]
        if not any(results):
            child=clip(poly,e,float(e@anchor+cut))
            violation=Polygon(child).distance(Point(*target))
            max_violation=max(max_violation,violation);cuts+=1
            assert violation<1e-5
        checks+=1
    # Rule fixtures: outward no-signal, boundary included, and optical ignores beam.
    scenario=Scenario(1,(Target(1,0.,0.,1000.),),error_model='zero',fixture=True)
    s=DirectionalSession(scenario,{1:0.});robot=Robot(LocalTransport(s.dispatch))
    robot.enter()
    assert robot.measure(-10,0,1)['measure_result']=='no_signal'
    assert robot.measure(0,100,1)['measure_result']=='direction'
    assert robot.measure(5,0,1)['measure_result']=='near'
    assert robot.measure(1000,0,1)['measure_result']=='direction'
    assert robot.measure(1000.001,0,1)['measure_result']=='no_signal'
    assert robot.clear(-20,0,1)['clear_result']=='success'
    robot.exit()
    # Optical cover proof numerically exercised on random candidate polygons.
    optical_points=0
    for i in range(100):
        ang=rng.uniform(-math.pi,math.pi);a=rng.uniform(-500,500,2)
        p=observe(disk_outer([0,0],1800),a,math.degrees(ang))
        grid=optical_grid(p,a,bearing=math.degrees(ang))
        assert len(grid)<=112
        disks=unary_union([Point(*q).buffer(19.5,quad_segs=32) for q in grid])
        assert disks.covers(Polygon(p));optical_points+=len(grid)
    result=dict(continuous_polygon_covered=True,station_count=len(pts),certificate_pieces=len(pieces),
                domain_outer_radius_m=1800/math.cos(math.pi/128),
                inscribed_reception_radius_m=999.8*math.cos(math.pi/256),
                certificate_boundary_separation_m=gap,orientation_check_points=sample_count,
                largest_angular_gap_deg=float(np.degrees(maxgap.max())),paired_probe_cases=checks,
                paired_silence_cuts=cuts,paired_cut_max_truth_violation_m=max_violation,
                maximum_pair_distance_bound_m=max_bound,physical_rule_checks=6,
                optical_cover_cases=100,optical_cover_grid_points=optical_points)
    (ROOT/'results/geometry_verification.json').write_text(json.dumps(result,indent=2))
    (ROOT/'results/search_stations.json').write_text(json.dumps(pts.tolist(),indent=2))
    (ROOT/'results/coverage_certificate.json').write_text(json.dumps(dict(
        radius_inner_polygon=999.8,disk_quad_segs=64,domain_sides=128,
        indices=ids.tolist(),stations=pts.tolist(),covered=True,boundary_margin_m=gap),indent=2))
    print(json.dumps(result,indent=2))

if __name__=='__main__':verify()
