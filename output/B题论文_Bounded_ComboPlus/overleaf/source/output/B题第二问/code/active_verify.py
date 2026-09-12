from active_solver import *
from active_policy import JointState
from scipy.spatial import ConvexHull

def main():
    rng=np.random.default_rng(20260911);n=100000
    r=rng.uniform(5.0001,1500,n);phi=rng.uniform(-EPS,EPS,n);g=r[:,None]*np.c_[np.cos(phi),np.sin(phi)]
    q=rng.uniform([-1500,-1500],[2500,1500],(n,2));d2=np.linalg.norm(g-q,axis=1)
    direct=(np.maximum(1000.,r)<=1500.)&(np.maximum(1000.,r)<d2)
    eliminated=(d2>1000.)&(2*np.sum(q*g,axis=1)<np.sum(q*q,axis=1))
    assert np.array_equal(direct,eliminated)
    qa=np.array([843.0347492144754,545.5284294035871]);qb=np.array([969.,498.])
    # Synthetic R values serve membership audits only, no claimed real prior.
    R=rng.uniform(np.maximum(1000.,r),1500.)
    counts={};maxviol=0.
    for label,qq in [('A',qa),('B',qb),('disconnected',np.array([500.,950.])),('side',np.array([0.,500.]))]:
        dd=np.linalg.norm(g-qq,axis=1);no=dd>R;near=dd<=5.;counts[label]={'n':n,'no_signal':int(no.sum()),'near':int(near.sum())}
        st=JointState().update([0,0],'direction',0).update(qq,'no_signal')
        assert np.all(st.contains(g[no]));nh=no_signal_hull(qq,prior(arcs=128))
        if np.any(no):
            hull=ConvexHull(nh);err=np.max(g[no]@hull.equations[:,:2].T+hull.equations[:,2]);maxviol=max(maxviol,float(err));assert err<1e-7
    # Equalities: no_signal strictly excludes d2=R_min; r1=1500 is still legal.
    st=JointState().update([0,0],'direction',0).update([1100,0],'no_signal')
    assert not st.contains([[100,0]])[0]
    assert st.contains([[99,0]])[0]
    # Historical R coupling survives: hit at 1400 => a no at 1200 is impossible.
    st=JointState().update([0,0],'direction',0).update([200,0],'no_signal')
    assert not st.contains([[1400,0]])[0]
    result=dict(n_elimination_cases=n,elimination_mismatches=0,counts=counts,max_hull_constraint_violation=maxviol,strict_boundary_and_history_checks='passed',seed=20260911,distribution='audit only: r uniform, phi uniform, R conditional uniform; not empirical simulator probabilities')
    (ROOT/'results/active_verification.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
if __name__=='__main__':main()
