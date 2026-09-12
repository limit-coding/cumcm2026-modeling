"""Independent truth-sector and winding checks on repeated public constraints."""
from pathlib import Path
import json,sys,math
import numpy as np
from shapely.geometry import Point,Polygon
ROOT=Path(__file__).resolve().parent;HERE=ROOT/'output/朝向联合记忆实验'
sys.path.insert(0,str(HERE))
from joint_geometry import SectorBank,intersect_convex

def main():
    rng=np.random.default_rng(210999012);checks=0;boundary=0;maximum=0.;smaller=0
    for i in range(40):
        g=rng.uniform(-1000,1000,2);theta=rng.uniform(-math.pi,math.pi)
        histories=[];positive=[];negative=[]
        for t in range(3):
            for sign,points in ((1,positive),(-1,negative)):
                for j in range(2):
                    angle=theta+rng.uniform(-1.55,1.55)+(0 if sign==1 else math.pi)
                    points.append(g+rng.uniform(100,400)*np.array([math.cos(angle),math.sin(angle)]))
            half=300-40*t;poly=g+np.array([[-half,-half],[half,-half],[half,half],[-half,half]])
            if i%2:poly=poly[::-1]
            histories.append((poly,positive.copy(),negative.copy()))
        for bins in (64,128,256):
            for rounds in (1,2):
                bank=SectorBank(bins,rounds);index=int(math.floor((theta%(2*math.pi))*bins/(2*math.pi)+.5))%bins
                for poly,pos,neg in histories:
                    result,stats=bank.update(poly,pos,neg)
                    assert bank.regions[index] is not None
                    distance=Polygon(bank.regions[index]).distance(Point(*g));maximum=max(maximum,distance)
                    assert distance<1e-6 and Polygon(result).distance(Point(*g))<1e-6
                    assert Polygon(result).difference(Polygon(poly).buffer(1e-5)).area<1e-4
                    checks+=1
                reset,_=SectorBank(bins,rounds).update(*histories[-1])
                if Polygon(result).area<Polygon(reset).area-1e-3:smaller+=1
    for bins in (64,128,256):
        for rounds in (1,2):
            for theta in (0.,math.pi/bins,2*math.pi-math.pi/bins,math.pi):
                g=np.array([300.,0.]);poly=g+np.array([[-100.,-100.],[100.,-100.],[100.,100.],[-100.,100.]])
                u=np.array([math.cos(theta),math.sin(theta)]);v=np.array([-u[1],u[0]])
                result,_=SectorBank(bins,rounds).update(poly,[g+200*v+1e-5*u,g-200*v+1e-5*u],[g+150*v-1e-5*u,g-150*v-1e-5*u])
                assert Polygon(result).distance(Point(*g))<1e-6;boundary+=1
    poly=np.array([[-50.,-50.],[50.,-50.],[50.,50.],[-50.,50.]])
    for neg in ([],[np.array([2000.,0.])]):
        bank=SectorBank(128,2);result,_=bank.update(poly,[np.array([0.,100.])],neg)
        assert bank.regions is None and np.array_equal(result,poly)
    record=dict(valid=True,continuous_state_updates=checks,boundary_updates=boundary,fallback_checks=2,max_truth_sector_violation_m=maximum,
        persistent_strictly_tighter_than_reset_cases=smaller,final_comparisons=240)
    (HERE/'results').mkdir(exist_ok=True)
    (HERE/'results/kernel.json').write_text(json.dumps(record,indent=2),encoding='utf-8');print(json.dumps(record))

if __name__=='__main__':main()
