"""Optional expected-diameter diagnostics under explicitly synthetic priors.
This does not replace minimax and does not optimize the expectation objective.
"""
from active_solver import *
from finalize_results import posterior
r=json.loads((ROOT/'results/active_results.json').read_text());a=json.loads((ROOT/'results/final.json').read_text())
rng=np.random.default_rng(20260912);out=[];n=5000;p=prior(arcs=128)
for model in ['uniform_radius','uniform_area']:
 rr=rng.uniform(5,1500,n) if model=='uniform_radius' else np.sqrt(rng.uniform(25,1500**2,n))
 phi=rng.uniform(-EPS,EPS,n);g=rr[:,None]*np.c_[np.cos(phi),np.sin(phi)]
 radius=rng.uniform(np.maximum(1000,rr),1500);error=rng.uniform(-EPS,EPS,n)
 for label,q in [('A',np.array(a['refined']['q'])),('B',np.array(r['refined']['q']))]:
  val=[];no=0;dn=diameter(no_signal_hull(q,p));pp=disk_clip(p,q,sides=1024)
  for gg,R,ee in zip(g,radius,error):
   dist=np.linalg.norm(gg-q)
   if dist>R:no+=1;val.append(dn)
   elif dist<=5:val.append(10.)
   else:
    beta=np.arctan2(*(gg-q)[::-1])+ee
    val.append(diameter(posterior(q,beta,pp)))
  out.append(dict(synthetic_prior=model,policy=label,n=n,mean=float(np.mean(val)),se=float(np.std(val,ddof=1)/np.sqrt(n)),p95=float(np.quantile(val,.95)),maximum=max(val),no_signal_count=no))
result={'seed':20260912,'assumptions':'r uniform or area uniform; phi uniform; R|g uniform [max(1000,r),1500]; second bearing error uniform [-1,1] deg. Synthetic only, not a physical prior or simulator measurement. Fixed A and minimax B compared; expectation was not optimized.','stats':out}
(ROOT/'results/active_expected.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
