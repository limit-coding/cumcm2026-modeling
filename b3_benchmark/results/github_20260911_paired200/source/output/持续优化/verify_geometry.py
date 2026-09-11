"""Independent geometry checks; uses no HTTP or new simulation engine."""
import bootstrap
from bootstrap import HERE
import json
import numpy as np
from scipy.optimize import minimize
from scipy.spatial import ConvexHull
import geometry3,geometry4,controller,controller4,improvements
from improvements import closest_clear
from geometry_acceleration import cached_geometry


def main():
    rng=np.random.default_rng(20260911)
    maximum_gap=0.;maximum_violation=0.;cases=0;solver_failures=0
    for _ in range(200):
        points=rng.normal(size=(int(rng.integers(4,20)),2))
        points*=rng.uniform(1,18)/np.linalg.norm(points,axis=1).max()
        points=points[ConvexHull(points).vertices]+rng.uniform(-1000,1000,size=2)
        position=points.mean(axis=0)+rng.normal(size=2)*100
        # Translate independent numerical optimizer to improve conditioning.
        origin=points.mean(axis=0);poly=points-origin;p=position-origin
        q=closest_clear(points,position);assert q is not None
        initial=geometry3.clear_point(poly,p)
        scale=max(1.,np.linalg.norm(p))
        result=minimize(lambda x:np.sum((x-p)**2)/scale,initial,
            jac=lambda x:2*(x-p)/scale,method='SLSQP',
            constraints={'type':'ineq','fun':lambda x:19.8**2-np.sum((poly-x)**2,axis=1),
                         'jac':lambda x:2*(poly-x)},
            options={'ftol':1e-9,'maxiter':500})
        violation=max(0.,float(np.linalg.norm(points-q,axis=1).max()-19.8))
        maximum_violation=max(maximum_violation,violation)
        assert violation<1e-7
        assert np.linalg.norm(q-position)<=np.linalg.norm(initial-p)+1e-6
        # A failed optimizer is reported separately, never silently a reference.
        if not result.success:
            solver_failures+=1;continue
        gap=abs(np.linalg.norm(q-position)-np.linalg.norm(result.x-p))
        maximum_gap=max(maximum_gap,float(gap));assert gap<1e-4
        cases+=1
    for poly in (np.array([[0.,0.]]),np.array([[-10.,0.],[10.,0.]]),
                 np.array([[0.,0.],[0.,0.],[10.,0.]])):
        q=closest_clear(poly,np.array([50.,40.]));assert q is not None
        assert np.linalg.norm(poly-q,axis=1).max()<=19.800001
    inside=np.array([0.,0.]);assert np.array_equal(closest_clear(np.array([[-2.,0.],[2.,0.]]),inside),inside)
    assert closest_clear(np.array([[-40.,0.],[40.,0.]]),inside) is None
    modules=(geometry3,geometry4,controller,controller4,improvements)
    originals=[m.circle for m in modules]
    poly=np.array([[0.,0.],[10.,0.],[0.,5.]])
    expected=geometry3.circle(poly)
    with cached_geometry(maxsize=2) as info:
        actual=geometry3.circle(poly)
        assert np.array_equal(actual[0],expected[0]) and actual[1]==expected[1]
        actual[0][:]=999
        assert np.array_equal(geometry3.circle(poly.copy())[0],expected[0])
        assert info().hits==1
        mutated=poly.copy();mutated[0,0]=1.
        assert np.array_equal(geometry3.circle(mutated)[0],originals[0](mutated)[0])
        for i in range(5):geometry3.circle(poly+i)
        assert info().currsize==2
        try:
            with cached_geometry():pass
        except RuntimeError:pass
        else:raise AssertionError('nested cache context accepted')
    assert all(m.circle is f for m,f in zip(modules,originals))
    try:
        with cached_geometry():raise ValueError('test cleanup')
    except ValueError:pass
    assert all(m.circle is f for m,f in zip(modules,originals))
    with cached_geometry():geometry3.circle(poly)
    out=dict(random_projection_cases=200,independent_solver_successes=cases,
             independent_solver_failures=solver_failures,max_projection_distance_gap_m=maximum_gap,
             max_safety_violation_m=maximum_violation,degenerate_checks=5,
             cache_equivalence_mutation_eviction_nested_and_exception_checks='passed')
    (HERE/'results/geometry_checks.json').write_text(json.dumps(out,indent=2),encoding='utf-8')
    print(json.dumps(out,indent=2))

if __name__=='__main__':main()
