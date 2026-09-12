"""Check full-sector margins against continuous hidden orientations, offline only."""
from pathlib import Path
import json,math,sys
import numpy as np
from shapely.geometry import Polygon,Point
ROOT=Path(__file__).resolve().parent;HERE=ROOT/'output/朝向分区外包实验'
sys.path.insert(0,str(HERE))
from orientation_geometry import project_outer

def main():
    rng=np.random.default_rng(200999012);count=0;strict=0;max_violation=0.
    for i in range(200):
        g=rng.uniform(-1000,1000,2);half=rng.uniform(50,350,2)
        poly=g+np.array([[-half[0],-half[1]],[half[0],-half[1]],[half[0],half[1]],[-half[0],half[1]]])
        theta=rng.uniform(-math.pi,math.pi)
        positive=[];negative=[]
        for sign,points in ((1,positive),(-1,negative)):
            for j in range(4):
                angle=theta+rng.uniform(-math.pi/2+.001,math.pi/2-.001)+(0 if sign==1 else math.pi)
                points.append(g+rng.uniform(100,450)*np.array([math.cos(angle),math.sin(angle)]))
        for bins in (32,64,128):
            result,stats=project_outer(poly,positive,negative,bins);shape=Polygon(result)
            distance=shape.distance(Point(*g));max_violation=max(max_violation,distance)
            assert distance<1e-6
            assert shape.difference(Polygon(poly).buffer(1e-6)).area<1e-5
            if shape.area<Polygon(poly).area-1.:strict+=1
            count+=1
    # A narrow continuous orientation between grid centers is retained with margins.
    boundary_cases=0
    for bins in (32,64,128):
        for theta in (0.,math.pi/bins,2*math.pi-math.pi/bins,math.pi):
            g=np.array([300.,0.]);poly=g+np.array([[-100,-100],[100,-100],[100,100],[-100,100]])
            u=np.array([math.cos(theta),math.sin(theta)]);tangent=np.array([-u[1],u[0]])
            positive=[g+200*tangent+1e-5*u,g-200*tangent+1e-5*u]
            negative=[g+150*tangent-1e-5*u,g-150*tangent-1e-5*u]
            result,_=project_outer(poly,positive,negative,bins)
            assert Polygon(result).distance(Point(*g))<1e-6;boundary_cases+=1
    # A silence outside guaranteed reception cannot establish a directional source.
    poly=np.array([[-50.,-50.],[50.,-50.],[50.,50.],[-50.,50.]])
    result,stats=project_outer(poly,[np.array([0.,100.])],[np.array([2000.,0.])],64)
    assert np.array_equal(result,poly) and stats['eligible_negatives']==0
    # One uninformative source type (omnidirectional) is also preserved without silence.
    result,_=project_outer(poly,[np.array([0.,100.]),np.array([0.,-100.])],[],64)
    assert np.array_equal(result,poly)
    assert strict>0
    record=dict(valid=True,continuous_orientation_cases=count,strict_contractions=strict,max_inclusion_violation_m=max_violation,boundary_cases=boundary_cases,source_type_and_range_fallbacks=2)
    (HERE/'results').mkdir(exist_ok=True)
    (HERE/'results/kernel.json').write_text(json.dumps(record,indent=2),encoding='utf-8');print(json.dumps(record))

if __name__=='__main__':main()
