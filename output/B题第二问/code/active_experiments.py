"""Reproducible search, fine verification, budgets and global B&B for Policy B."""
from active_solver import *
from experiments import point_poly_distance
import heapq

def far_pair(q):
    lo=np.array([np.cos(EPS),-np.sin(EPS)]);hi=lo*np.array([1,-1])
    rot=np.array([[np.cos(2*EPS),np.sin(2*EPS)],[-np.sin(2*EPS),np.cos(2*EPS)]])
    g=1500*lo;w=rot@(g-q);cross=lambda a,b:a[0]*b[1]-a[1]*b[0]
    t=cross(q,w)/cross(hi,w);h=t*hi
    return np.linalg.norm(g-h),g,h

def refine(q):
    p=prior(arcs=128)
    def vals(z):return np.array([far_pair(z[:2])[0],diameter(no_signal_hull(z[:2],p))])
    res=minimize(lambda z:z[2],[*q,100.],constraints=[{'type':'ineq','fun':lambda z:z[2]-vals(z)}],method='SLSQP',options={'ftol':1e-11,'maxiter':500})
    return dict(q=res.x[:2].tolist(),t=float(res.x[2]),success=bool(res.success),message=res.message)

def verify(q):
    out=[]
    for h in [.02,.005,.001,.0001,.00002]:
        r=ActiveObjective(arcs=128,step=h).evaluate(q,True);r.pop('no_signal_hull')
        lo=ActiveObjective(arcs=128,step=h,outer=False).evaluate(q,True)
        # Report only legitimate lower witnesses (outside second near disk).
        _,wit=worst(q,prior(arcs=128,outer=False),h,details=True)
        r.update(step_deg=h,lower=max(lo['no_signal'],lo['direction']),witness_clear_of_near=bool(min(np.linalg.norm(wit[1:3]-q),np.linalg.norm(wit[3:5]-q))>5))
        out.append(r)
    return out

def certificate(upper,tol=.15,maxnodes=300000,budget=None):
    """Float64 inclusion B&B over whole plane using two no-signal anchors.
    Outside B((5.001,0),1000) union B((120,0),1000), N contains
    both anchors, hence diameter>=114.999. Reflection permits b>=0.
    Grid targets give no-signal lower witnesses shared by every q in a box.
    Direction lower bound uses inner subsets wholly within 1500-delta,
    wholly beyond 5+delta; angle shrinks by asin(delta/distance).
    """
    p=prior(arcs=16,outer=False)
    subsets=[clip(p,[-1,0],-1200),clip(clip(p,[-1,0],-10),[1,0],500),clip(clip(p,[-1,0],-1200),[1,0],1450),clip(clip(p,[-1,0],-500),[1,0],1000),p]
    radii=np.unique(np.r_[5.001,np.arange(10,1501,10),1500.])
    angles=np.array([-EPS,0,EPS]);samples=(radii[:,None,None]*np.stack([np.cos(angles),np.sin(angles)],axis=1)[None,:,:]).reshape(-1,2)
    sr=np.maximum(1000,np.linalg.norm(samples,axis=1))
    anchor2=120. if upper<114.9 else upper+20.
    anchors=np.array([[5.001,0],[anchor2,0]])
    t=time.perf_counter();count=0;serial=0
    def evaluate(box):
        a,b,c,d=box;z=np.array([(a+b)/2,(c+d)/2]);delta=math.hypot(b-a,d-c)/2
        if budget is not None and np.linalg.norm(np.clip([0.,0.],[a,c],[b,d]))>budget:return math.inf
        nearest=np.clip(anchors,[a,c],[b,d])
        if np.all(np.linalg.norm(nearest-anchors,axis=1)>1000):return math.inf
        nearest=np.clip(samples,[a,c],[b,d]);mask=np.linalg.norm(nearest-samples,axis=1)>sr+1e-7
        nn=samples[mask]
        lb=diameter(nn)
        if lb>=upper-tol:return lb
        for subset in subsets:
            if len(subset)<3:continue
            dd=point_poly_distance(z,subset)
            if dd<=delta+5:continue
            if np.max(np.linalg.norm(subset-z,axis=1))+delta>1500:continue
            ep=EPS-math.asin(min(1.,delta/dd))
            if ep<=0:continue
            lb=max(lb,worst(z,subset,.03,ep))
            if lb>=upper-tol:break
        # Analytic common no-signal inner set: for all |q-z|<=delta,
        # d_q^2-r^2 >= |z|^2-2z.g-2delta*max_g|g-z|.
        if lb<upper-tol and np.linalg.norm(z)>1e-8:
            dm=np.max(np.linalg.norm(p-z,axis=1))
            pp=clip(p,z,np.dot(z,z)/2-delta*dm-1e-8)
            lb=max(lb,diameter(outside_hull(pp,z,1000+delta+1e-8)))
        return lb
    heap=[(0.,0,(-994.999,anchor2+1000.,0.,1000.))]
    while heap and count<maxnodes:
        lb,_,box=heapq.heappop(heap)
        if lb>=upper-tol:
            heapq.heappush(heap,(lb,serial+1,box));break
        a,b,c,d=box
        children=[(a,(a+b)/2,c,d),((a+b)/2,b,c,d)] if b-a>=d-c else [(a,b,c,(c+d)/2),(a,b,(c+d)/2,d)]
        for child in children:
            val=evaluate(child);serial+=1;count+=1
            if math.isfinite(val):heapq.heappush(heap,(val,serial,child))
        if count%10000==0:print('certificate',count,heap[0][0],time.perf_counter()-t,flush=True)
    lower=min(anchor2-5.001,heap[0][0] if heap else upper-tol)
    return dict(lower=lower,upper=upper,gap=upper-lower,nodes=count,seconds=time.perf_counter()-t,completed=lower>=upper-tol-1e-8,tolerance=tol,remaining_boxes=len(heap),budget=budget,anchors=anchors.tolist(),lowest_boxes=[list(x) for x in heapq.nsmallest(5,heap)])

def main():
    data={'assumption':'one fixed unknown omnidirectional R in [1000,1500] across observations; full first sector; epsilon=1 degree','runs':[]}
    for seed in [42,7,20260911]:
        r=search(seed,step=.003);data['runs'].append(r);print('run',r,flush=True)
    best=min(data['runs'],key=lambda r:r['worst']);data['refined']=refine(best['q']);q=np.array(data['refined']['q'])
    data['convergence']=verify(q);data['refined']['branches']=ActiveObjective(128,.00002).evaluate(q,True)
    val,g,h=far_pair(q);data['refined']['direction_witness']={'distance':val,'points':[g.tolist(),h.tolist()]}
    print('refined',data['refined'],flush=True)
    data['comparisons']=[]
    qa=json.loads((ROOT/'results/final.json').read_text())['refined']['q']
    for label,qq in [('Policy A',qa),('B rounded',[972,493]),('side500',[0,500]),('risky750',[750,750]),('risky800',[800,700]),('risky850',[850,650]),('risky900',[900,550]),('bad1200',[1200,0])]:
        r=ActiveObjective(128,.0001).evaluate(qq,True);r['label']=label;data['comparisons'].append(r);print('compare',label,r['worst'],flush=True)
    data['budgets']=[]
    for budget in [500,800,900,950,975,1000,1004.145833866,1025,1050,1075,1090]:
        r=search(42,budget,.003);r['fine']=ActiveObjective(128,.0001).evaluate(r['q'],True)
        data['budgets'].append(r);print('budget',budget,r['q'],r['fine']['worst'],flush=True)
    (ROOT/'results/active_results.json').write_text(json.dumps(data,indent=2))
    data['certificate']=certificate(data['convergence'][-1]['worst'])
    (ROOT/'results/active_results.json').write_text(json.dumps(data,indent=2));print('DONE',data['certificate'],flush=True)
if __name__=='__main__':main()
