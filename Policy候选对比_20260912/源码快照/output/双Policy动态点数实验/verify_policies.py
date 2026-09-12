import bootstrap_policy
from bootstrap_policy import HERE
import json,itertools,math
import numpy as np
from shapely.ops import unary_union
from geometry3 import DOMAIN,cover_disk
from policies import ring_plan,radius_for,open_tsp,SequentialPolicy
from evaluate import execute,valid
import compare

def main():
    out=HERE/'results';out.mkdir(exist_ok=True)
    assert radius_for(6) is None
    planner=[]
    for r0 in np.linspace(0,3600,73):
        for angle in (0.,.173,.781):
            p=r0*np.array([math.cos(angle),math.sin(angle)])
            for dynamic in (True,False):
                points,meta=ring_plan(p,dynamic)
                remaining=DOMAIN.difference(unary_union([cover_disk(q) for q in points]))
                assert remaining.is_empty,(r0,angle,meta)
                path=np.vstack((p,points));length=np.linalg.norm(np.diff(path,axis=0),axis=1).sum()
                assert abs(length-meta['planned_empty_move_m'])<1e-7
                planner.append(meta)
    rng=np.random.default_rng(82000);gaps=[]
    for n in range(1,9):
        points=rng.normal(size=(n,2))*100;start=rng.normal(size=2)*100
        route,length=open_tsp(start,points)
        assert sorted(route)==list(range(n))
        dist=np.linalg.norm(points[:,None,:]-points[None,:,:],axis=2)
        startdist=np.linalg.norm(points-start,axis=1)
        brute=min(startdist[p[0]]+sum(dist[p[i-1],p[i]] for i in range(1,n)) for p in itertools.permutations(range(n)))
        gaps.append(abs(length-brute));assert gaps[-1]<1e-7
    # Near feedback must defer even when a previous broad region exists.
    def transport(path,args):
        if path=='/measure':return dict(accepted=True,virtual_time_s=5.,measure_result='near')
        raise AssertionError('Deferred near must not send clear')
    near=SequentialPolicy(transport,compare.Config3(),deferred=True)
    near.known[1]=np.array([[-100.,0.],[100.,0.],[0.,100.]])
    near.measure(1,np.array([2.,3.]))
    assert 1 in near.ready and 1 not in near.known and near.clear_count==0
    checks=[]
    for variant in ('p1_fixed','p2_fixed','p1_dynamic','p2_dynamic'):
        r=execute((80001,'uniform','hashed',variant,None,f'functional/{variant}'))
        assert valid(r),(variant,r['stop_reason'])
        if variant.startswith('p2'):
            assert len(r['batch_order'])==r['total_targets']
            assert r['phase_cost']['search']['clear_success']==0 and r['phase_cost']['localize']['clear_success']==0
            assert r['phase_cost']['batch_clear']['switch']==0
        checks.append(dict(variant=variant,complete=r['complete'],mean_s=r['average_time_s']))
    (out/'geometry_and_functional.json').write_text(json.dumps(dict(planner_checks=len(planner),
         selected_n=sorted({r['n'] for r in planner}),tsp_brute_max_gap=max(gaps),deferred_near='passed',functional=checks),indent=2),encoding='utf-8')
    (out/'empty_sweep_plans.json').write_text(json.dumps(planner,indent=2),encoding='utf-8')
    print(json.dumps(checks,indent=2));print('planner',len(planner),'DP max gap',max(gaps))

if __name__=='__main__':main()
