"""Independent full-path arithmetic and old-policy trace identity checks."""
from pathlib import Path
import sys,json,math,importlib.util
import numpy as np
ROOT=Path(__file__).resolve().parent;HERE=ROOT/'output/局部续策价值实验'
sys.path.insert(0,str(HERE))
import experiment as ex

def geometry():
    from continuation_policy import action,feedback,continuation
    from shapely.geometry import Point,Polygon
    from scipy.spatial import ConvexHull
    import inspect
    rng=np.random.default_rng(17000912);checks=0
    for j in range(200):
        points=rng.uniform(-400,400,(12,2));p=points[ConvexHull(points).vertices];q=rng.uniform(-100,100,2)
        g=np.mean(p,axis=0)
        for err in (-1.,0.,1.):
            child=feedback(p,q,g,err)
            if child is not None:assert Polygon(child).distance(Point(g))<1e-6
            before=p.copy();kind,point=action(p,q)
            assert np.array_equal(before,p)
            if kind=='clear':assert np.max(np.linalg.norm(p-point,axis=1))<=19.80001
            assert np.isfinite(continuation(p,q,None,g,err,2))
            checks+=1
    assert 'latent' not in inspect.signature(action).parameters
    small=np.array([[-1.,-1.],[1.,-1.],[1.,1.],[-1.,1.]])
    assert feedback(small,np.zeros(2),np.zeros(2),0) is None
    assert abs(continuation(small,np.zeros(2),None,np.zeros(2),0,1)-5)<1e-10
    # Isolate a guaranteed near branch with a wide prior, so success must remove
    # a later visit instead of placing q at its former route index.
    from types import SimpleNamespace
    import continuation_policy as module
    from reference_b import Options
    wide=np.array([[-30.,-1.],[30.,-1.],[30.,1.],[-30.,1.]])
    prev=np.array([200.,0.]);nxt=np.array([400.,0.]);q=np.zeros(2)
    host=SimpleNamespace(known={1:wide},route_context=[(None,prev),(1,q),(None,nxt)],
        branch_cache={},depth=2,blend=1.,continuation_stats=dict(branch_pairs=0,near_deleted=0,valuations=0))
    sense=module.ContinuationSensing(host,Options(lambda_info=0.))
    saved=module.samples
    try:
        module.samples=lambda p: np.array([[0.,0.]])
        result=sense.prediction(1,q)
    finally:module.samples=saved
    expected=continuation(wide,prev,nxt,q,0.,2)-5.-math.dist(prev,nxt)/5.
    assert abs(result['continuation_gain_s']-expected)<1e-8
    assert result['near_deleted_branches']==3
    return dict(checks=checks,valid=True,action_has_no_latent_argument=True,
                safe_clear_and_feedback_checked=True,near_deletion_gain_s=expected)

def identity():
    spec=importlib.util.spec_from_file_location('old_transfer',ROOT/'output/01_41机制迁移实验/experiment.py')
    old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
    rows=[json.loads(s) for s in (HERE/'results/smoke.jsonl').read_text(encoding='utf-8').splitlines()]
    checks=[]
    for r in rows:
        if r['variant']!=ex.BASELINE:continue
        # Only old evaluator's module output directory is redirected; policy unchanged.
        old.old.HERE=HERE
        rr=old.execute((3,'identity',r['n'],r['seed'],r['layout'],r['error'],0,'bounded',True))
        keys=('virtual_time_s','action_trace_sha256','scenario_sha256','cleared_count')
        assert rr['valid'] and all(rr[k]==r[k] for k in keys)
        checks.append({k:r[k] for k in ('seed','n',*keys)})
    assert len(checks)==7
    return dict(valid=True,runs=7,checks=checks)

if __name__=='__main__':
    action=sys.argv[1];result=geometry() if action=='geometry' else identity()
    (HERE/'results').mkdir(exist_ok=True)
    (HERE/'results'/f'{action}.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result,indent=2))
