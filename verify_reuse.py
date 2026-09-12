"""Exercise exact cache keys and scope isolation on real geometry."""
from pathlib import Path
from types import SimpleNamespace
import sys,json
import numpy as np
ROOT=Path(__file__).resolve().parent;HERE=ROOT/'output/续策计算复用实验'
sys.path.insert(0,str(HERE))
from reuse_policy import ReuseSensing,continuation
from continuation_policy import ContinuationSensing
from reference_b import Options
from scipy.spatial import ConvexHull

def host(p):
    return SimpleNamespace(known={1:p},route_context=[(1,np.zeros(2))],branch_cache={},depth=2,blend=.5,
        continuation_stats=dict(branch_pairs=0,near_deleted=0,valuations=0))

def main():
    rng=np.random.default_rng(180999001);checks=0
    sense=ReuseSensing(host(np.zeros((3,2))),Options(),False,True)
    for i in range(100):
        points=rng.normal(size=(12,2))*rng.uniform(5,180)
        p=points[ConvexHull(points).vertices];g=p.mean(axis=0)
        start=rng.normal(size=2)*300;nxt=rng.normal(size=2)*300
        inputs=[(p,start,nxt,g,0.,2),(p.copy()+.01,start,nxt,g,0.,2),
                (p,start+.01,nxt,g,0.,2),(p,start,nxt+.01,g,0.,2),
                (p,start,nxt,g+.01,0.,2),(p,start,nxt,g,1.,2),
                (p,start,nxt,g,0.,1),(p,start,None,g,0.,2)]
        for args in inputs:
            before=[a.copy() for a in args[:4] if a is not None]
            expected=continuation(*args)
            assert sense.rollout(*args)==expected
            hits=sense.reuse_stats['cache_hits']
            assert sense.rollout(*args)==expected and sense.reuse_stats['cache_hits']==hits+1
            after=[a for a in args[:4] if a is not None]
            assert all(np.array_equal(a,b) for a,b in zip(before,after));checks+=1
        reference=ContinuationSensing(host(p),Options())
        optimized=ReuseSensing(host(p),Options(),True,True)
        raw=optimized.prediction(1,start)
        full=reference.prediction(1,start)
        assert raw['future']==full['future']
        optimized.bundle_scope=True
        assert optimized.prediction(1,start)==full
    assert sense.reuse_stats['cache_hits']>=800
    assert sense.reuse_stats['cache_misses']==800
    # Eviction must change only recomputation frequency, never the value.
    for i in range(2200):
        p=np.array([[-1.,-1.],[1.,-1.],[1.,1.],[-1.,1.]])
        args=(p,np.array([float(i),0.]),None,np.zeros(2),0.,2)
        assert sense.rollout(*args)==continuation(*args)
    assert sense.reuse_stats['peak_entries']==2048 and sense.reuse_stats['cache_evictions']>0
    result=dict(valid=True,input_variant_checks=checks,scope_pairs=100,eviction_checks=2200,stats=sense.reuse_stats)
    (HERE/'results').mkdir(exist_ok=True)
    (HERE/'results/kernel.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result))

if __name__=='__main__':main()
