"""Policy B: same fixed unknown R across measurements, informative no-signal.
Distances in metres, local S1=(0,0), first bearing=0. Keeps Policy A unchanged.
"""
from solver import *
from scipy.spatial import ConvexHull
from experiments import point_poly_distance

def diameter(p):
    if len(p)<2:return 0.
    if len(p)>3:
        try:p=p[ConvexHull(p).vertices]
        except Exception:pass
    return float(np.sqrt(np.max(np.sum((p[:,None]-p[None,:])**2,axis=2))))

def outside_hull(p,q,radius):
    """Convex hull generators of polygon outside an OPEN disk.
    A convex circular exclusion creates no new smooth extreme points;
    only surviving vertices and edge-circle intersections are needed.
    Caller checks strict-exterior existence before using the closure.
    """
    if len(p)==0:return np.empty((0,2))
    z=p-q; f=np.sum(z*z,axis=1)-radius**2
    if np.max(f)<=1e-8:return np.empty((0,2))
    points=[x for x,t in zip(p,f) if t>=-1e-8]
    u=p;v=np.roll(p,-1,axis=0);d=v-u;a=np.sum(d*d,axis=1)
    b=2*np.sum((u-q)*d,axis=1);c=f
    disc=b*b-4*a*c
    for i in np.flatnonzero((disc>=0)&(a>1e-24)):
        for sign in [-1,1]:
            t=(-b[i]+sign*np.sqrt(disc[i]))/(2*a[i])
            if 0<=t<=1:points.append(u[i]+t*d[i])
    return np.asarray(points).reshape(-1,2)

def no_signal_hull(q,p):
    q=np.asarray(q,float)
    if np.linalg.norm(q)<1e-10:return np.empty((0,2))
    # Strict halfspace must have interior relative to prior.
    rhs=np.dot(q,q)/2
    if np.min(p@q)>=rhs-1e-9:return np.empty((0,2))
    pp=clip(p,q,rhs)
    return outside_hull(pp,q,1000.)

def disk_clip(p,q,radius=1500.,sides=256,outer=True):
    if not len(p):return p
    if np.max(np.linalg.norm(p-q,axis=1))<=radius*(1 if outer else np.cos(np.pi/sides)):
        return p
    for t in np.arange(sides)*2*np.pi/sides:
        a=np.array([np.cos(t),np.sin(t)])
        p=clip(p,a,a@q+radius*(1 if outer else np.cos(np.pi/sides)))
        if not len(p):break
    return np.ascontiguousarray(p)

class ActiveObjective:
    def __init__(self,arcs=32,step=.02,outer=True,disk_sides=256,p=None):
        self.p=prior(arcs=arcs,outer=outer) if p is None else p
        if len(self.p)>2 and np.sum(self.p[:,0]*np.roll(self.p[:,1],-1)-self.p[:,1]*np.roll(self.p[:,0],-1))<0:
            self.p=np.ascontiguousarray(self.p[::-1])
        self.step=step; self.outer=outer; self.disk_sides=disk_sides;self.calls=0
    def evaluate(self,q,details=False):
        self.calls+=1;q=np.asarray(q,float)
        nh=no_signal_hull(q,self.p);dn=diameter(nh)
        pp=disk_clip(self.p,q,sides=self.disk_sides,outer=self.outer)
        # For upper bounds omit 5m hole. For lower bounds below, all candidate
        # witnesses must be farther than 5; separately checked at reported points.
        dd=worst(q,pp,self.step,inflate=self.outer) if len(pp)>1 else 0.
        # Use 10 only if the near branch can intersect the prior.
        near_possible=bool(len(self.p)>2 and point_poly_distance(q,self.p)<=5.)
        near_upper=10. if near_possible else 0.
        value=max(dd,dn,near_upper)
        if details:return dict(q=q.tolist(),distance=float(np.linalg.norm(q)),direction=dd,no_signal=dn,near_upper=near_upper,near_possible=near_possible,worst=value,no_signal_hull=nh.tolist())
        return value

def search(seed=42,budget=None,step=.02,bounds=((-1600,3100),(0,1600)),maxiter=130,p=None):
    f=ActiveObjective(step=step,p=p)
    def obj(q):
        if budget is not None and np.linalg.norm(q)>budget:return 1500+10*(np.linalg.norm(q)-budget)
        return f.evaluate(q)
    t=time.perf_counter()
    de=differential_evolution(obj,bounds,seed=seed,popsize=12,maxiter=maxiter,tol=1e-8,polish=False)
    nm=minimize(obj,de.x,method='Nelder-Mead',options={'maxiter':500,'xatol':1e-7,'fatol':1e-8})
    q=nm.x if nm.fun<de.fun else de.x
    r=f.evaluate(q,True);r.update(seed=seed,budget=budget,seconds=time.perf_counter()-t,calls=f.calls)
    return r

if __name__=='__main__':
    import argparse
    a=argparse.ArgumentParser();a.add_argument('--seed',type=int,default=42);a.add_argument('--budget',type=float);a.add_argument('--step',type=float,default=.02)
    args=a.parse_args();r=search(args.seed,args.budget,args.step)
    print(json.dumps(r,indent=2),flush=True)
