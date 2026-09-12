"""Paired Q4 transfer, existing simulator only; immutable stage outputs."""
import bootstrap_cross
from bootstrap_cross import HERE,PROJECT
import argparse,hashlib,json,platform,random,time
from concurrent.futures import ProcessPoolExecutor
import run_stability as old
from cross_policy import Cross4,VARIANTS,BASELINE
old.HERE=HERE

def execute(job):
    old.Research4=Cross4
    return old.execute(job)

def hashes():
    paths=list(json.loads((PROJECT/'output/全程续行探针实验/results/frozen.json').read_text(encoding='utf-8')))
    paths += [(HERE/p).relative_to(PROJECT).as_posix() for p in ('bootstrap_cross.py','cross_prediction.py','cross_policy.py','PROOF.md','SOURCES.md','experiment.py','PLAN.md')]
    paths += ['verify_cross_kernel.py','output/全程续行探针实验/results/worst_replay.json']
    return {p:hashlib.sha256((PROJECT/p).read_bytes()).hexdigest() for p in sorted(set(paths))}

def regressions():
    design=json.loads((PROJECT/'output/定向可见域实验/results/regression_design.json').read_text(encoding='utf-8'))
    cases=set(tuple(j[2:7]) for j in design['jobs'])
    last=json.loads((PROJECT/'output/朝向分区外包实验/results/worst_replay.json').read_text(encoding='utf-8'))['cases'][0]
    cases.add(tuple(last[k] for k in ('n','seed','layout','error','profile')))
    last=json.loads((PROJECT/'output/朝向联合记忆实验/results/worst_replay.json').read_text(encoding='utf-8'))['cases'][0]
    cases.add(tuple(last[k] for k in ('n','seed','layout','error','profile')))
    last=json.loads((PROJECT/'output/分支预测探针实验/results/worst_replay.json').read_text(encoding='utf-8'))['cases'][0]
    cases.add(tuple(last[k] for k in ('n','seed','layout','error','profile')))
    last=json.loads((PROJECT/'output/全程续行探针实验/results/worst_replay.json').read_text(encoding='utf-8'))['cases'][0]
    cases.add(tuple(last[k] for k in ('n','seed','layout','error','profile')))
    assert len(cases)==9
    return sorted(cases)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--stage',choices=['smoke','dev','regression','test','stress','cpu'],required=True)
    ap.add_argument('--workers',type=int,default=4);args=ap.parse_args()
    if args.stage=='cpu' and args.workers!=1:ap.error('CPU timing requires one worker')
    out=HERE/'results';out.mkdir(exist_ok=True);target=out/f'{args.stage}.jsonl'
    if target.exists():raise FileExistsError('Never overwrite existing experiment evidence')
    frozen=out/'frozen.json'
    if frozen.exists():assert json.loads(frozen.read_text(encoding='utf-8'))==hashes(),'Frozen source changed'
    else:frozen.write_text(json.dumps(hashes(),indent=2),encoding='utf-8')
    variants=list(VARIANTS)
    if args.stage in ('test','stress','cpu'):
        variants=list(dict.fromkeys([BASELINE,'prior',json.loads((out/'selected.json').read_text(encoding='utf-8'))['selected']]))
    base=240000000+dict(smoke=0,dev=100000,test=200000,stress=300000,cpu=400000,regression=500000)[args.stage]
    cases=[]
    if args.stage=='regression':cases=regressions()
    else:
        for n in range(10,17):
            for j in range(dict(smoke=1,dev=20,test=100,stress=12,cpu=3)[args.stage]):
                layout=old.LAYOUTS[(j//5)%4];error=old.ERRORS[j%5]
                profile=j//20 if args.stage=='test' else j%5
                if args.stage=='stress':layout='boundary' if j%2 else 'minimum_radius';profile=5+j%3
                cases.append((n,base+(n-10)*1000+j,layout,error,profile))
    jobs=[(4,args.stage,n,seed,layout,error,profile,v,args.stage=='regression' or n==10 and seed%1000==0)
          for n,seed,layout,error,profile in cases for v in variants]
    random.Random(base).shuffle(jobs)
    design=dict(stage=args.stage,jobs=jobs,variants=variants,workers=args.workers,hashes=hashes(),python=platform.python_version())
    (out/f'{args.stage}_design.json').write_text(json.dumps(design,indent=2),encoding='utf-8')
    start=time.monotonic();valid=0
    with target.open('x',encoding='utf-8') as f,ProcessPoolExecutor(max_workers=args.workers) as pool:
        for i,row in enumerate(pool.map(execute,jobs),1):
            f.write(json.dumps(row,ensure_ascii=False)+'\n');f.flush();valid+=int(row['valid'])
            if not row['valid']:print('INVALID',row['seed'],row['variant'],row['stop_reason'],flush=True)
            if i%50==0 or i==len(jobs):print(args.stage,i,'/',len(jobs),'seconds',round(time.monotonic()-start,1),flush=True)
    print('VALID',valid,'/',len(jobs),flush=True)

if __name__=='__main__':main()
