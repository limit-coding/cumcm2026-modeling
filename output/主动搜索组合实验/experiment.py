"""Reuse the prior checked evaluator; only policies and disjoint jobs change."""
import bootstrap_active
from bootstrap_active import HERE
import argparse, hashlib, json, random, time
from concurrent.futures import ProcessPoolExecutor
import numpy as np
import run_stability as prior
from policies import Active3,Active4,Q3,Q4
prior.HERE=HERE
prior.Research3=Active3
prior.Research4=Active4
execute=prior.execute

def metrics(rows,baseline,variant):
    a={r['seed']:r for r in rows if r['variant']==baseline}
    b={r['seed']:r for r in rows if r['variant']==variant}
    if set(a)!=set(b):raise ValueError('Unpaired scenarios')
    keys=sorted(a);x=np.array([a[k]['virtual_time_s'] for k in keys]);y=np.array([b[k]['virtual_time_s'] for k in keys])
    if not all(a[k]['scenario_sha256']==b[k]['scenario_sha256'] for k in keys):raise ValueError('Scene mismatch')
    def tail(t):return np.mean(np.sort(t)[-max(1,int(np.ceil(.05*len(t)))):])
    strata={n:float(1-np.mean([b[k]['virtual_time_s'] for k in keys if a[k]['n']==n])/np.mean([a[k]['virtual_time_s'] for k in keys if a[k]['n']==n])) for n in range(10,17)}
    gain=float(1-y.mean()/x.mean());p95=float(np.quantile(y,.95)/np.quantile(x,.95)-1);cvar=float(tail(y)/tail(x)-1)
    worst=float(np.max(y/x-1));ok=all(r['valid'] for r in b.values())
    return dict(variant=variant,mean=float(y.mean()),gain=gain,p95_regression=p95,cvar_regression=cvar,
        worst_relative_regression=worst,per_count_gain=strata,all_valid=ok,win_rate=float(np.mean(y<x-1e-6)),
        development_gate=bool(ok and gain>=.005 and p95<=.005 and cvar<=.005 and min(strata.values())>=-.01 and worst<=.5))

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--mode',type=int,choices=[3,4],required=True)
    ap.add_argument('--stage',choices=['smoke','dev','test','stress','cpu'],default='smoke')
    ap.add_argument('--workers',type=int,default=6);ap.add_argument('--variants',nargs='+');args=ap.parse_args()
    mode,stage=args.mode,args.stage;out=HERE/'results';out.mkdir(exist_ok=True)
    target=out/f'q{mode}_{stage}.json'
    if target.exists():raise FileExistsError('Preserve evidence; use a new output directory for a new run')
    baseline='guarded_all' if mode==3 else 'q4_combo'
    variants=args.variants or list(Q3 if mode==3 else Q4)
    if stage not in ('smoke','dev'):
        chosen=json.loads((out/f'q{mode}_selected.json').read_text())
        assert chosen['policy_sha256']==hashlib.sha256((HERE/'policies.py').read_bytes()).hexdigest(),'Frozen policy changed'
        variants=args.variants or list(dict.fromkeys([baseline,chosen['selected']]+(['q4_original'] if mode==4 else [])))
    base=mode*1000000+dict(smoke=0,dev=10000,test=20000,stress=30000,cpu=40000)[stage]
    jobs=[]
    for n in range(10,17):
        for j in range(dict(smoke=1,dev=20,test=100,stress=12,cpu=3)[stage]):
            layout=prior.LAYOUTS[(j//5)%4];error=prior.ERRORS[j%5]
            profile=j//20 if stage=='test' else j%5
            if stage=='stress':layout='boundary' if j%2 else 'minimum_radius';profile=5+j%3
            for v in variants:jobs.append((mode,stage,n,base+(n-10)*1000+j,layout,error,profile,v,j==0 and n==10))
    random.Random(base).shuffle(jobs)
    manifest=dict(mode=mode,stage=stage,variants=variants,jobs=jobs,workers=args.workers,
        hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in HERE.glob('*.py')})
    (out/f'q{mode}_{stage}_design.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    rows=[];start=time.monotonic()
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for r in pool.map(execute,jobs):
            rows.append(r)
            if not r['valid']:print('FAIL',r['variant'],r['seed'],r['stop_reason'],flush=True)
            if len(rows)%50==0 or len(rows)==len(jobs):
                target.write_text(json.dumps(rows,indent=2),encoding='utf-8')
                print(mode,stage,len(rows),'/',len(jobs),'seconds',round(time.monotonic()-start,1),flush=True)
    if stage=='dev':
        scores=[metrics(rows,baseline,v) for v in variants if v!=baseline]
        eligible=[s for s in scores if s['development_gate']]
        valid=[s for s in scores if s['all_valid']]
        selected=min(eligible or valid,key=lambda s:s['mean'])['variant'] if valid else baseline
        decision=dict(selected=selected,baseline=baseline,development_pass=bool(eligible),scores=scores,
            test_seen=False,policy_sha256=manifest['hashes']['policies.py'])
        (out/f'q{mode}_selected.json').write_text(json.dumps(decision,indent=2),encoding='utf-8')
        print(json.dumps(decision,indent=2),flush=True)
    print('VALID',sum(r['valid'] for r in rows),'/',len(rows),flush=True)

if __name__=='__main__':main()
