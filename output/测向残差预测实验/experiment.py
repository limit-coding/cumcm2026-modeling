"""Independent paired Q3 experiment, reusing the existing paid evaluator."""
import bootstrap_history
from bootstrap_history import HERE,PROJECT
import argparse,hashlib,json,platform,random,time
from concurrent.futures import ProcessPoolExecutor
import run_stability as old
from history_policy import History3,VARIANTS,BASELINE
old.HERE=HERE

def hashes():
    paths=list(json.loads((PROJECT/'output/01_41机制迁移实验/results/frozen.json').read_text(encoding='utf-8')))
    paths += [(HERE/p).relative_to(PROJECT).as_posix() for p in ('bootstrap_history.py','history_policy.py','experiment.py','PLAN.md','SOURCES.md')]
    paths += ['verify_history_prediction.py']
    return {p:hashlib.sha256((PROJECT/p).read_bytes()).hexdigest() for p in sorted(set(paths))}

def execute(job):
    old.Research3=History3
    return old.execute(job)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--stage',choices=['smoke','dev','regression','test','stress','cpu'],required=True)
    ap.add_argument('--workers',type=int,default=4);args=ap.parse_args()
    if args.stage=='cpu' and args.workers!=1:ap.error('CPU timing requires a single worker')
    out=HERE/'results';out.mkdir(exist_ok=True);target=out/f'{args.stage}.jsonl'
    if target.exists():raise FileExistsError('Preserve existing evidence')
    frozen=out/'frozen.json'
    if frozen.exists():assert json.loads(frozen.read_text(encoding='utf-8'))==hashes(),'Frozen source changed'
    else:frozen.write_text(json.dumps(hashes(),indent=2),encoding='utf-8')
    variants=list(VARIANTS)
    if args.stage in ('test','stress','cpu'):
        variants=[BASELINE,json.loads((out/'selected.json').read_text(encoding='utf-8'))['selected']]
        variants=list(dict.fromkeys(variants))
    base=190000000+dict(smoke=0,dev=100000,test=200000,stress=300000,cpu=400000,regression=500000)[args.stage]
    cases=[]
    if args.stage=='regression':
        cases=[(13,170203084,'uniform','smooth',0),(16,9516053,'clustered','hashed',0),(16,9516072,'clustered','constant_negative',0),(11,150201073,'clustered','hashed',0),(14,160204099,'minimum_radius','smooth',0)]
        rr=[json.loads(s) for s in (PROJECT/'output/01_41机制迁移实验/results/test.jsonl').read_text(encoding='utf-8').splitlines()]
        for seed in (110206052,110203000):
            r=next(r for r in rr if r['seed']==seed)
            cases.append(tuple(r[k] for k in ('n','seed','layout','error','profile')))
    else:
        for n in range(10,17):
            for j in range(dict(smoke=1,dev=20,test=100,stress=12,cpu=3)[args.stage]):
                layout=old.LAYOUTS[j%4];error=old.ERRORS[j%5]
                if args.stage=='stress':layout='boundary' if j%2 else 'minimum_radius'
                cases.append((n,base+(n-10)*1000+j,layout,error,0))
    jobs=[(3,args.stage,n,seed,layout,error,profile,v,args.stage=='regression' or n==10 and seed%1000==0)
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
