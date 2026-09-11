"""B2 robust second-bearing design. Distances m; angles radians internally.
Numerical solver, no simulator access or hidden source data.
"""
from pathlib import Path
import ctypes, subprocess, sys, math, json, time, platform
import numpy as np
from scipy.optimize import differential_evolution, minimize

ROOT=Path(__file__).resolve().parents[1]
EPS=np.deg2rad(1.)
LIB=ROOT/'code'/('sweep-'+sys.platform+'-'+platform.machine()+('.dll' if sys.platform=='win32' else '.so'))
def build():
    if not LIB.exists() or LIB.stat().st_mtime<(ROOT/'code/sweep.cpp').stat().st_mtime:
        subprocess.run(['c++','-O3','-std=c++17','-shared','-fPIC',str(ROOT/'code/sweep.cpp'),'-o',str(LIB)],check=True)
build()
lib=ctypes.CDLL(str(LIB)); fun=lib.sweep
ptr=np.ctypeslib.ndpointer(dtype=np.float64,flags='C_CONTIGUOUS')
fun.argtypes=[ptr,ctypes.c_int]+[ctypes.c_double]*5+[ctypes.c_int,ptr]
fun.restype=ctypes.c_double

def clip(poly,a,b):
    out=[]
    for u,v in zip(np.roll(poly,1,axis=0),poly):
        fu=np.dot(a,u)-b;fv=np.dot(a,v)-b
        if (fu<=0)!=(fv<=0):out.append(u+fu/(fu-fv)*(v-u))
        if fv<=0:out.append(v)
    return np.array(out).reshape(-1,2)

def prior(eps=EPS,arcs=32,outer=True,station=None,bearing=0):
    """Certified inclusion: inner subset true prior subset outer (normal first reading).
    Inner uses x>=5; outer uses x>=5 cos eps. Circular arcs inner chords / outer tangents.
    Optional global target disk clipped by tangent/inscribed regular polygon.
    """
    angles=np.linspace(-eps,eps,arcs+1)
    if outer:
        p=np.array([[0.,0.],[1500.,-1500*np.tan(eps)],[1500.,1500*np.tan(eps)]])
        for a in angles:p=clip(p,[np.cos(a),np.sin(a)],1500.)
        p=clip(p,[-1,0],-5*np.cos(eps))
    else:
        p=np.vstack(([0.,0.],1500*np.c_[np.cos(angles),np.sin(angles)]))
        p=clip(p,[-1,0],-5.)
    if station is not None:
        rot=np.array([[np.cos(bearing),-np.sin(bearing)],[np.sin(bearing),np.cos(bearing)]])
        # 2048 sides: target disk excess radius <= 0.00212 m.
        da=2*np.pi/2048
        for angle in np.arange(2048)*da:
            normal=np.array([np.cos(angle),np.sin(angle)])
            p=clip(p,normal@rot,1800*(1 if outer else np.cos(da/2))-normal@np.array(station))
            if not len(p):raise ValueError('Empty first-bearing prior')
    return np.ascontiguousarray(p)

def angular_interval(p,q,eps):
    a=np.mod(np.arctan2(p[:,1]-q[1],p[:,0]-q[0]),2*np.pi)
    a=np.sort(a);gaps=np.diff(np.r_[a,a[0]+2*np.pi]);i=np.argmax(gaps)
    start=a[(i+1)%len(a)];width=2*np.pi-gaps[i]
    if width>=np.pi:return 0.,2*np.pi
    return start-eps,start+width+eps

def worst(q,p=None,step_deg=.1,eps=EPS,inflate=False,details=False):
    if p is None:p=prior(eps)
    q=np.array(q,float);start,stop=angular_interval(p,q,eps)
    steps=max(1,int(np.ceil((stop-start)/np.deg2rad(step_deg))))
    actual_step=(stop-start)/steps
    half=eps+actual_step/2 if inflate else eps
    res=np.zeros(5)
    val=fun(p,len(p),*q,half,start,stop,steps,res)
    return (val,res) if details else val

def margins(q,eps=EPS):
    a,b=q;m=a*np.cos(eps)-abs(b)*np.sin(eps);r2=a*a+b*b
    return np.array([1e6-r2-25+10*m,2000*m-r2])

def solve(budget=1005,step=.12,eps=EPS,seed=20260910,p=None):
    if p is None:p=prior(eps,outer=True)
    def objective(q):
        violation=max(0.,-np.min(margins(q,eps)),np.dot(q,q)-budget**2)
        if violation>0:return 1500+violation*.01
        return worst(q,p,step,eps,inflate=True)
    t=time.perf_counter()
    de=differential_evolution(objective,[(0,min(1005,budget)),(1,min(1005,budget))],seed=seed,popsize=12,maxiter=100,tol=1e-7,polish=False)
    local=minimize(objective,de.x,method='Nelder-Mead',options={'maxiter':300,'xatol':1e-7,'fatol':1e-7})
    q=local.x if local.fun<de.fun else de.x
    return {'q':q.tolist(),'coarse_upper':objective(q),'seconds':time.perf_counter()-t,'seed':seed,'budget':budget}

if __name__=='__main__':
    t=time.perf_counter();p=prior()
    r=solve();q=r['q']
    r['lower']=worst(q,prior(outer=False),.002)
    r['upper']=worst(q,p,.002,inflate=True)
    r['witness']=worst(q,prior(outer=False),.002,details=True)[1].tolist()
    r['distance']=float(np.linalg.norm(q));r['margins']=margins(q).tolist()
    (ROOT/'results/optimum_initial.json').write_text(json.dumps(r,indent=2))
    print(json.dumps(r,indent=2),flush=True)
