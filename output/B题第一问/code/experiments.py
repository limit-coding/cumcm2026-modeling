"""Reproduce constructed examples, independent checks and measured benchmarks."""
from pathlib import Path
import json, math, time, platform, sys
from itertools import combinations
import numpy as np
import scipy
from scipy.spatial import HalfspaceIntersection, ConvexHull
from geometry import (solve, serializable, bearing_halfplanes, intersect_halfplanes,
                      polar_polygon, hull, diameter, diameter_brute,
                      enclosing_circle, enumeration_polygon, deque_polygon, max_violation)

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'results'
OUT.mkdir(exist_ok=True)
SEED=20260910


def write(name,data):
    (OUT/name).write_text(json.dumps(serializable(data),ensure_ascii=False,indent=2,
                                   allow_nan=False)+'\n',encoding='utf8')


def triangle_input(side=40.0,L=1000.0):
    v=np.array([[0,0],[side,0],[side/2,side*math.sqrt(3)/2]])
    directions=np.array([[1,0],[-.5,math.sqrt(3)/2],[-.5,-math.sqrt(3)/2]])
    return dict(stations=v-L*directions,bearings_deg=[1.,121.,241.])


def circle_oracle(p):
    """Enumerate every 1/2/3-point support; independent small-set oracle."""
    candidates=[(v,0.) for v in p]
    for i,j in combinations(range(len(p)),2):
        c=(p[i]+p[j])/2
        candidates.append((c,float(np.linalg.norm(p[i]-c))))
    for i,j,k in combinations(range(len(p)),3):
        u,v=p[j]-p[i],p[k]-p[i]
        if abs(np.linalg.det(np.array([u,v])))>1e-10:
            c=p[i]+np.linalg.solve(2*np.array([u,v]),[u@u,v@v])
            candidates.append((c,float(np.linalg.norm(p[i]-c))))
    valid=[(c,r) for c,r in candidates if np.max(np.linalg.norm(p-c,axis=1))<=r+1e-7]
    return min(valid,key=lambda x:x[1])


def examples():
    cases={
        'two_stations':dict(stations=[[-500,0],[500,0]],bearings_deg=[45,135]),
        'three_stations':dict(stations=[[-500,0],[500,0],[500,500]],bearings_deg=[45,135,180]),
        'equilateral_counterexample':triangle_input(),
        'single_unbounded':dict(stations=[[0,0]],bearings_deg=[0]),
        'inconsistent_empty':dict(stations=[[0,0],[0,10]],bearings_deg=[0,180]),
        'point':dict(stations=[[0,0],[0,0]],bearings_deg=[0,180]),
        'segment':dict(stations=[[0,0],[100,0]],bearings_deg=[1,181]),
        'wraparound':dict(stations=[[-1000,0],[0,-1000]],bearings_deg=[359.9,90.1]),
        'nearly_parallel_bounded':dict(stations=[[-1000,0],[-1000,-50]],bearings_deg=[0,3]),
        'parallel_unbounded':dict(stations=[[-1000,0],[-900,0]],bearings_deg=[0,0]),
    }
    ans={}
    for name,data in cases.items():
        r=solve(**data)
        ans[name]=dict(input=data,output=r)
        write(name+'.json',data)
        print(name,r['status'],r.get('diameter_m'),r.get('mec_radius_m'),flush=True)
    assert abs(ans['equilateral_counterexample']['output']['diameter_m']-40)<1e-7
    assert abs(ans['equilateral_counterexample']['output']['mec_radius_m']-40/math.sqrt(3))<1e-7
    for k,s in [('single_unbounded','unbounded'),('inconsistent_empty','empty'),
                ('point','point'),('segment','segment'),('parallel_unbounded','unbounded')]:
        assert ans[k]['output']['status']==s,(k,ans[k])
    assert abs(ans['segment']['output']['diameter_m']-100)<1e-7
    write('examples.json',ans)
    return ans


def verification(count=2000):
    rng=np.random.default_rng(SEED)
    err_d=err_mec=err_h=violation=0.
    state_counts={};algorithm_counts={}
    checked=0
    for k in range(count):
        n=int(rng.integers(2,13))
        g=rng.uniform(-900,900,2)
        angles=rng.uniform(0,2*np.pi,n)
        s=g+rng.uniform(100,1400,(n,1))*np.column_stack((np.cos(angles),np.sin(angles)))
        true=np.rad2deg(np.arctan2(g[1]-s[:,1],g[0]-s[:,0]))%360
        measured=np.round(true+rng.uniform(-.994,.994,n),2)%360
        r=solve(s,measured)
        if 'algorithm' in r:algorithm_counts[r['algorithm']]=algorithm_counts.get(r['algorithm'],0)+1
        state_counts[r['status']]=state_counts.get(r['status'],0)+1
        A,b=bearing_halfplanes(s,measured)
        assert np.max(A@g-b)<1e-7
        if r['status']!='polygon':
            assert r['status']=='unbounded'
            continue
        p=r['vertices']; checked+=1
        oracle=enumeration_polygon(A,b)
        D,_=diameter_brute(oracle)
        err_d=max(err_d,abs(D-r['diameter_m']))
        hd=max(np.max(np.min(np.linalg.norm(p[:,None]-oracle,axis=2),axis=1)),
               np.max(np.min(np.linalg.norm(oracle[:,None]-p,axis=2),axis=1)))
        err_h=max(err_h,hd)
        violation=max(violation,float(np.max(A@p.T-b[:,None])))
        assert abs(D-r['diameter_m'])<1e-5*max(1,D)
        assert hd<1e-4
        support_violation=max_violation(A,b,p)
        assert abs(support_violation-np.max(A@p.T-b[:,None]))<1e-7
        # Qhull is a separate implementation of half-plane intersection.
        qh=HalfspaceIntersection(np.column_stack((A,-b)),r['interior']).intersections
        dq,_=diameter_brute(qh)
        assert abs(dq-D)<1e-5*max(1,D)
        co,ro=circle_oracle(p)
        err_mec=max(err_mec,abs(ro-r['mec_radius_m']))
        assert abs(ro-r['mec_radius_m'])<1e-6*max(1,ro)
        assert r['mec_radius_m']<=D/math.sqrt(3)+1e-6
        assert r['mec_radius_m']>=D/2-1e-6
        # Add an admissible observation: set inclusion must not enlarge D.
        ang=rng.uniform(0,2*np.pi)
        extra=g+800*np.array([np.cos(ang),np.sin(ang)])
        bt=math.degrees(math.atan2(g[1]-extra[1],g[0]-extra[0]))
        rn=solve(np.vstack((s,extra)),np.r_[measured,bt+rng.uniform(-.99,.99)])
        assert rn['diameter_m']<=r['diameter_m']+1e-5
        if k%500==0:print('random validation',k,flush=True)
    # Standalone calipers and minimum-circle checks, including parallel ties.
    for k in range(1000):
        p=hull(rng.normal(size=(int(rng.integers(3,70)),2))*rng.uniform(.1,1e4))
        d,_=diameter(p); db,_=diameter_brute(p)
        assert abs(d-db)<1e-8*max(1,d)
        c,r=enclosing_circle(p); co,ro=circle_oracle(p)
        assert abs(r-ro)<1e-7*max(1,r)
    rect=np.array([[0.,0.],[40,0],[40,30],[0,30]])
    assert abs(diameter(rect)[0]-50)<1e-10
    # Identical constraints do not shrink the region; translation/scale invariance.
    data=triangle_input(); r=solve(**data)
    dup=solve(np.tile(data['stations'],(20,1)),np.tile(data['bearings_deg'],20))
    assert abs(dup['diameter_m']-40)<1e-7
    for factor in [1e-3,1,1e3]:
        rr=solve(data['stations']*factor+[1e5,-2e5],data['bearings_deg'])
        assert abs(rr['diameter_m']/factor-40)<1e-5
    stats=dict(seed=SEED,random_bearing_cases=count,bounded_cases=checked,
               states=state_counts,algorithms=algorithm_counts,random_convex_polygon_cases=1000,
               max_diameter_error_m=err_d,max_vertex_hausdorff_error_m=err_h,
               max_mec_radius_error_m=err_mec,max_constraint_violation_m=max(0.,violation),
               checks=['enumeration oracle','Qhull oracle','all-pairs diameter',
                       'all support circles','new observation monotonicity',
                       'duplicate constraints','coordinate scaling and translation',
                       'parallel antipodal ties'])
    write('verification.json',stats)
    return stats


def timing(fn,repeats=5):
    fn()
    samples=[]
    for _ in range(repeats):
        t=time.perf_counter();fn();samples.append((time.perf_counter()-t)*1000)
    return float(np.median(samples))


def benchmarks():
    rng=np.random.default_rng(SEED+1)
    rows=[]
    for n in [10,30,100,300,1000,10000]:
        ang=np.linspace(0,2*np.pi,n,endpoint=False)
        s=1000*np.column_stack((np.cos(ang),np.sin(ang)))
        th=np.rad2deg(ang)+180+rng.uniform(-.8,.8,n)
        A,b=bearing_halfplanes(s,th)
        p=polar_polygon(A,b,np.zeros(2))
        row=dict(n=n,m=2*n,h=len(p),
                 core_ms=timing(lambda:diameter(deque_polygon(A,b)[0])),
                 polar_core_ms=timing(lambda:diameter(polar_polygon(A,b,np.zeros(2)))),
                 complete_ms=timing(lambda:solve(s,th)),
                 brute_ms=timing(lambda:diameter_brute(enumeration_polygon(A,b)),3) if n<=100 else None)
        rows.append(row);print('benchmark',row,flush=True)
    dr=[]
    for h in [10,100,1000,10000]:
        a=np.linspace(0,2*np.pi,h,endpoint=False)
        p=100*np.column_stack((np.cos(a),np.sin(a)))
        row=dict(h=h,calipers_ms=timing(lambda:diameter(p)),
                 pairwise_ms=timing(lambda:diameter_brute(p),3) if h<=1000 else None)
        dr.append(row)
    out=dict(environment=dict(python=sys.version.split()[0],numpy=np.__version__,
             scipy=scipy.__version__,platform=platform.platform(),processor=platform.processor()),
             timing_method='perf_counter, one warm-up, median of 5; baseline median of 3; milliseconds',
             intersection=rows,diameter=dr)
    write('benchmarks.json',out)
    return out


def sensitivity():
    rows=[]
    for phi in [3,5,10,20,30,45,60,75,90,105,120,150,170,175,177]:
        angles=np.deg2rad([-phi/2,phi/2])
        s=1000*np.column_stack((np.cos(angles),np.sin(angles)))
        th=np.rad2deg(angles)+180
        r=solve(s,th)
        rows.append(dict(crossing_angle_deg=phi,D=r['diameter_m'],R=r['mec_radius_m']))
    epsrows=[]
    for e in [.25,.5,.75,1,1.005,1.25,1.5,2]:
        r=solve([[-500,0],[500,0]],[45,135],e)
        epsrows.append(dict(epsilon_deg=e,D=r['diameter_m'],R=r['mec_radius_m']))
    write('sensitivity.json',dict(crossing_angle=rows,error_bound=epsrows))


if __name__=='__main__':
    examples();verification();benchmarks();sensitivity()
    print('ALL CHECKS PASSED',flush=True)
