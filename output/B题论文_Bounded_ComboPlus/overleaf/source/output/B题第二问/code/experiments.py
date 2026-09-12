from solver import *
import heapq

def validate(q,eps=EPS):
    conv=[]
    for step in [.1,.02,.005,.001]:
        lo=worst(q,prior(eps,64,False),step,eps)
        hi=worst(q,prior(eps,64,True),step,eps,True)
        conv.append({'step_deg':step,'lower':lo,'upper':hi})
    return conv

def point_poly_distance(q,p):
    u=p;v=np.roll(p,-1,axis=0);e=v-u
    t=np.clip(np.sum((q-u)*e,axis=1)/np.sum(e*e,axis=1),0,1)
    dist=np.min(np.linalg.norm(u+t[:,None]*e-q,axis=1))
    if np.all(e[:,0]*(q-u)[:,1]-e[:,1]*(q-u)[:,0]>=-1e-10):return 0.
    return dist

def certificate(upper,tol=.25,maxnodes=200000):
    """Branch and bound lower certificate for all robust-feasible q, b>=0.
    Uses inscribed true-prior subsets and a bearing perturbation bound.
    All computed bounds are float64 numerical certificates, not interval arithmetic.
    """
    p=prior(arcs=32,outer=False)
    subsets=[p,clip(p,[-1,0],-1200),clip(p,[1,0],500)]
    centers=[np.array([r*np.cos(EPS),-r*np.sin(EPS)]) for r in [5,1000]]
    def evaluate(box):
        a,b,c,d=box;q=np.array([(a+b)/2,(c+d)/2]);delta=math.hypot(b-a,d-c)/2
        for cent in centers:
            z=np.clip(cent,[a,c],[b,d])
            if np.linalg.norm(z-cent)>1000+1e-9:return math.inf
        lb=0.
        for subset in subsets:
            dd=point_poly_distance(q,subset)
            if dd<=delta+5:continue
            reduced=EPS-math.asin(min(1,delta/dd))
            if reduced<=0:continue
            lb=max(lb,worst(q,subset,.025,reduced))
            if lb>=upper-tol:break
        return lb
    heap=[(0.,0,(0.,1005.,0.,1000.))];count=0;serial=0;t=time.perf_counter()
    while heap and count<maxnodes:
        lb,_,box=heapq.heappop(heap)
        if lb>=upper-tol:
            heapq.heappush(heap,(lb,serial,box));break
        a,b,c,d=box
        children=[(a,(a+b)/2,c,d),((a+b)/2,b,c,d)] if b-a>=d-c else [(a,b,c,(c+d)/2),(a,b,(c+d)/2,d)]
        for child in children:
            val=evaluate(child);serial+=1;count+=1
            if math.isfinite(val):heapq.heappush(heap,(val,serial,child))
        if count%10000==0:print('certificate',count,'lower',heap[0][0],flush=True)
    lower=heap[0][0] if heap else upper-tol
    return dict(lower=lower,upper=upper,gap=upper-lower,nodes=count,seconds=time.perf_counter()-t,tolerance=tol,completed=lower>=upper-tol-1e-8)

def main():
    results={'method':'worst posterior diameter with signal guarantee','runs':[]}
    for seed in [20260910,42,7]:
        r=solve(step=.003,seed=seed)
        r['convergence']=validate(r['q']);results['runs'].append(r)
        print('optimized',r,flush=True)
    best=min(results['runs'],key=lambda r:r['convergence'][-1]['upper'])
    results['best']=best
    # Whole-metre recommendation safely inside the feasible set.
    q=np.floor(best['q']);results['rounded']={'q':q.tolist(),'margins':margins(q).tolist(),'convergence':validate(q)}
    results['certificate']=certificate(best['convergence'][-1]['upper'])
    for field in ['pareto','baselines','sensitivity']:results[field]=[]
    for budget in [100,200,300,400,500,600,700,800,900,1000]:
        r=solve(budget,step=.008);r['lower']=worst(r['q'],prior(outer=False),.002);r['upper']=worst(r['q'],prior(),.002,inflate=True)
        results['pareto'].append(r);print('pareto',budget,r['q'],r['upper'],flush=True)
    for name,q in [('forward500',[500,0]),('side500',[0,500]),('diagonal500',[353.553390593,353.553390593]),('balanced',[750,500]),('precision',best['q'])]:
        results['baselines'].append({'name':name,'q':list(q),'distance':float(np.linalg.norm(q)),'guaranteed_signal':bool(min(margins(q))>=-1e-5),'lower':worst(q,prior(outer=False),.002),'upper':worst(q,prior(),.002,inflate=True)})
    for deg in [.5,1.005,1.5,2.]:
        eps=np.deg2rad(deg);r=solve(step=.008,eps=eps);r['eps_deg']=deg;r['upper']=worst(r['q'],prior(eps),.002,eps,True)
        results['sensitivity'].append(r)
    (ROOT/'results/optimization.json').write_text(json.dumps(results,indent=2));print('DONE',results['certificate'],flush=True)
if __name__=='__main__':main()
