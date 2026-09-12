from solver import *
from experiments import point_poly_distance
from scipy.optimize import minimize_scalar
from itertools import combinations

def cross(a,b):return a[0]*b[1]-a[1]*b[0]

def enclosing(p):
    """Independent exhaustive minimum covering circle for small posteriors."""
    best=(None,math.inf)
    def check(c,r):
        nonlocal best
        if r<best[1] and np.max(np.linalg.norm(p-c,axis=1))<=r+1e-7:best=(c,r)
    for v in p:check(v,0.)
    for a,b in combinations(p,2):check((a+b)/2,np.linalg.norm(a-b)/2)
    for a,b,c in combinations(p,3):
        u=b-a;v=c-a;det=2*cross(u,v)
        if abs(det)<1e-10:continue
        z=a+np.array([np.dot(u,u)*v[1]-np.dot(v,v)*u[1],u[0]*np.dot(v,v)-v[0]*np.dot(u,u)])/det
        check(z,np.linalg.norm(z-a))
    return best

def posterior(q,beta,p=None,eps=EPS):
    if p is None:p=prior(eps)
    for aa in [np.array([np.sin(beta-eps),-np.cos(beta-eps)]),np.array([-np.sin(beta+eps),np.cos(beta+eps)])]:
        p=clip(p,aa,aa@q)
    return p

def main():
    data=json.loads((ROOT/'results/optimization.json').read_text())
    elo=np.array([np.cos(EPS),-np.sin(EPS)]);ehi=np.array([np.cos(EPS),np.sin(EPS)])
    rot=np.array([[np.cos(2*EPS),np.sin(2*EPS)],[-np.sin(2*EPS),np.cos(2*EPS)]])
    def pair(q):
        g=1500*elo;w=rot@(g-q);t=cross(q,w)/cross(ehi,w)
        return float(np.linalg.norm(g-t*ehi)),float(t)
    res=minimize_scalar(lambda a:pair(5*elo+1000*np.array([np.cos(a),np.sin(a)]))[0],bounds=(.2,1.),method='bounded',options={'xatol':1e-13})
    q=5*elo+1000*np.array([np.cos(res.x),np.sin(res.x)])
    val,t=pair(q);g=1500*elo;h=t*ehi
    data['refined']={'q':q.tolist(),'distance':float(np.linalg.norm(q)),'time':float(np.linalg.norm(q)/5+5),'lower_witness':val,'witness_points':[g.tolist(),h.tolist()],'upper':worst(q,prior(arcs=128),.00005,inflate=True),'method':'far-tip witness minimization on active reception circle, verified by full angular sweep'}
    data['global_gap']=data['refined']['upper']-data['certificate']['lower']
    qround=np.array([843.,545.]);data['practical']={'q':qround.tolist(),'margins':margins(qround).tolist(),'upper':worst(qround,prior(arcs=128),.0001,inflate=True),'distance':float(np.linalg.norm(qround)),'time':float(np.linalg.norm(qround)/5+5)}
    pout=prior(arcs=32);pin=prior(arcs=32,outer=False)
    # Continuous certificate for all points in both 30 m x 25 m rectangles.
    rectworst=0.;count=0
    for a in np.arange(810.25,840.,.5):
        for b in np.arange(520.25,545.,.5):
            center=np.array([a,b]);delta=np.sqrt(2)/4
            dd=point_poly_distance(center,pout)
            ee=EPS+math.asin(delta/dd)
            rectworst=max(rectworst,worst(center,pout,.01,ee,True));count+=1
    data['rectangle']={'a':[810,840],'abs_b':[520,545],'upper':rectworst,'cells':count,'cell_side':.5,'feasible_margins_at_corners':[margins(c).tolist() for c in [[810,520],[810,545],[840,520],[840,545]]]}
    print('rectangle',data['rectangle'],flush=True)
    # Independent polygon implementation versus compiled sweep; random valid readings.
    rng=np.random.default_rng(20260910);stats=[];maxerr=0.;violations=0;coverviol=0;signalviol=0
    n=3000
    rr=np.sqrt(rng.uniform(25,1500**2,n));phi=rng.uniform(-EPS,EPS,n);err=rng.uniform(-EPS,EPS,n)
    goals=rr[:,None]*np.c_[np.cos(phi),np.sin(phi)]
    policies=[('precision',qround),('budget500',np.array(data['pareto'][4]['q'])),('forward500',np.array([500.,0.]))]
    for name,station in policies:
        diam=[];radii=[];loss=0
        for goal,r,e in zip(goals,rr,err):
            if np.linalg.norm(goal-station)>max(1000.,r)+1e-7:loss+=1
            beta=np.arctan2(*(goal-station)[::-1])+e
            p=posterior(station,beta,pout)
            if not len(p):raise AssertionError('Empty valid posterior')
            distance=np.max(np.linalg.norm(p[:,None,:]-p[None,:,:],axis=2))
            buf=np.zeros(5);fast=fun(pout,len(pout),*station,EPS,beta,beta,1,buf)
            maxerr=max(maxerr,abs(distance-fast))
            if abs(np.arctan2(goal[1],goal[0]))>EPS+1e-12:violations+=1
            for aa in [np.array([np.sin(beta-EPS),-np.cos(beta-EPS)]),np.array([-np.sin(beta+EPS),np.cos(beta+EPS)])]:
                if aa@(goal-station)>1e-7:violations+=1
            c,R=enclosing(p)
            if np.linalg.norm(goal-c)>R+1e-6:coverviol+=1
            diam.append(float(distance));radii.append(float(R))
        stats.append({'name':name,'n':n,'diameter_median':float(np.median(diam)),'diameter_p95':float(np.quantile(diam,.95)),'diameter_max':max(diam),'cover_radius_median':float(np.median(radii)),'certified_clear_fraction':float(np.mean(np.array(radii)<=20)),'signal_failures':loss})
        print('simulation',stats[-1],flush=True)
    data['verification']={'n_per_policy':n,'seed':20260910,'distribution':'uniform area on first bearing sector; independent uniform second errors for synthetic diagnostics only','stats':stats,'max_diameter_difference_cpp_python':maxerr,'constraint_violations':violations,'cover_violations':coverviol}
    # Rotation and target-disk clipping checks for arbitrary first stations.
    cases=[]
    for station,deg in [([0,0],0),([1500,0],0),([1500,0],180),([-1200,900],330)]:
        pp=prior(station=station,bearing=np.deg2rad(deg))
        r1=solve(step=.02,p=pp);mirror=pp.copy();mirror[:,1]*=-1
        r2=solve(step=.02,p=np.ascontiguousarray(mirror))
        rr=min([r1,r2],key=lambda z:z['coarse_upper']);qq=np.array(rr['q']);qq[1]*=(-1 if rr is r2 else 1)
        angle=np.deg2rad(deg);rot=np.array([[np.cos(angle),-np.sin(angle)],[np.sin(angle),np.cos(angle)]])
        cases.append({'station':station,'bearing_deg':deg,'q_local':qq.tolist(),'q_world':(np.array(station)+rot@qq).tolist(),'upper':worst(qq,pp,.002,inflate=True)})
    data['clipped_examples']=cases
    (ROOT/'results/final.json').write_text(json.dumps(data,ensure_ascii=False,indent=2))
    print('DONE refined',data['refined'],'gap',data['global_gap'],flush=True)
if __name__=='__main__':main()
