"""Reproduce all Policy B numerical records, supplemental audits and figures.
Run from any directory: python3 path/to/active_reproduce.py
"""
from active_experiments import *
import subprocess,sys

def main():
    from active_experiments import main as primary
    primary()
    r=json.loads((ROOT/'results/active_results.json').read_text())
    r['practical']=ActiveObjective(128,.00002).evaluate([969,498],True)
    (ROOT/'results/active_results.json').write_text(json.dumps(r,indent=2))
    certificates=[]
    for L in [950,1000]:
        z=next(z for z in r['budgets'] if z['budget']==L)
        certificates.append(certificate(z['fine']['worst'],.25,budget=L))
    (ROOT/'results/active_budget_certificates.json').write_text(json.dumps(certificates,indent=2))
    p=prior(arcs=128);out=[]
    for target in [110.97,111.,115.,120.]:
        row={'target':target}
        for policy in ['A','B']:
            cons=[{'type':'ineq','fun':lambda q,t=target:t-far_pair(q)[0]}]
            cons.append({'type':'ineq','fun':(lambda q:margins(q)/1000.) if policy=='A' else (lambda q,t=target:t-diameter(no_signal_hull(q,p)))})
            opt=minimize(lambda q:np.linalg.norm(q),[843,545],method='SLSQP',bounds=[(500,1100),(300,750)],constraints=cons,options={'ftol':1e-10,'maxiter':500})
            row[policy]={'q':opt.x.tolist(),'distance':float(np.linalg.norm(opt.x)),'success':bool(opt.success),'fine':ActiveObjective(128,.00002).evaluate(opt.x,True)}
        out.append(row)
    (ROOT/'results/active_distance.json').write_text(json.dumps(out,indent=2))
    for name in ['active_verify.py','active_expected.py','active_figures.py']:
        subprocess.run([sys.executable,str(ROOT/'code'/name)],check=True)
    print('Numerical reproduction complete. active_report.py builds the supplement from these records.')
if __name__=='__main__':main()
