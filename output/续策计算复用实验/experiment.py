"""Paired equivalence and serial runtime experiment in the existing evaluator."""
import bootstrap_reuse
from bootstrap_reuse import HERE,PROJECT
import argparse,hashlib,json,platform,random,time
from concurrent.futures import ProcessPoolExecutor
import run_stability as old
from reuse_policy import Reuse3,VARIANTS
old.HERE=HERE

def hashes():
    paths=list(json.loads((PROJECT/'output/局部续策价值实验/results/frozen.json').read_text(encoding='utf-8')))
    paths += [(HERE/p).relative_to(PROJECT).as_posix() for p in ('bootstrap_reuse.py','reuse_policy.py','experiment.py','PLAN.md','SOURCES.md')]
    paths += ['verify_reuse.py']
    return {p:hashlib.sha256((PROJECT/p).read_bytes()).hexdigest() for p in sorted(set(paths))}

def execute(job):
    old.Research3=Reuse3
    start=time.perf_counter();r=old.execute(job[:9]);r['execute_wall_s']=time.perf_counter()-start
    r['repeat']=job[9] if len(job)>9 else 0
    return r

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--stage',choices=['smoke','dev','regression','serial_dev','test','stress','cpu'],required=True)
    ap.add_argument('--workers',type=int,default=8);a=ap.parse_args()
    if a.stage in ('cpu','serial_dev') and a.workers!=1:ap.error('Timing stages require one worker')
    out=HERE/'results';out.mkdir(exist_ok=True);target=out/f'{a.stage}.jsonl'
    if target.exists():raise FileExistsError('Preserve completed or partial evidence')
    f=out/'frozen.json'
    if f.exists():assert json.loads(f.read_text())==hashes(),'Frozen source changed'
    else:f.write_text(json.dumps(hashes(),indent=2),encoding='utf-8')
    variants=list(VARIANTS[:-1])
    if a.stage in ('test','stress','cpu'):
        selected=json.loads((out/'selected.json').read_text())['selected']
        variants=['original',selected]+(['bounded'] if a.stage=='test' else [])
        variants=list(dict.fromkeys(variants))
    base=180000000+dict(smoke=0,dev=100000,test=200000,stress=300000,cpu=400000,serial_dev=500000,regression=600000)[a.stage]
    cases=[]
    if a.stage=='regression':
        rows=[json.loads(s) for s in (PROJECT/'output/局部续策价值实验/results/regression.jsonl').read_text(encoding='utf-8').splitlines()]
        cases=[tuple(row[k] for k in ('n','seed','layout','error','profile')) for row in rows if row['variant']=='baseline']
        cases.append((13,170203084,'uniform','smooth',0))
    else:
        for n in range(10,17):
            for j in range(dict(smoke=1,dev=5,serial_dev=2,test=100,stress=12,cpu=5)[a.stage]):
                layout=old.LAYOUTS[j%4];error=old.ERRORS[j%5]
                if a.stage=='stress':layout='boundary' if j%2 else 'minimum_radius'
                cases.append((n,base+(n-10)*1000+j,layout,error,0))
    rng=random.Random(base);rng.shuffle(cases);jobs=[]
    for n,seed,layout,error,profile in cases:
        for repeat in range(2 if a.stage=='cpu' else 1):
            order=variants.copy();rng.shuffle(order)
            stage=a.stage+('_r'+str(repeat) if a.stage=='cpu' else '')
            keep=a.stage=='regression' or a.stage in ('smoke','dev','stress','test') and seed%1000==0
            jobs += [(3,stage,n,seed,layout,error,profile,v,keep,repeat) for v in order]
    design=dict(stage=a.stage,jobs=jobs,variants=variants,workers=a.workers,hashes=hashes(),python=platform.python_version())
    (out/f'{a.stage}_design.json').write_text(json.dumps(design,indent=2),encoding='utf-8')
    start=time.monotonic();valid=0
    with target.open('x',encoding='utf-8') as stream,ProcessPoolExecutor(max_workers=a.workers) as pool:
        for i,row in enumerate(pool.map(execute,jobs),1):
            stream.write(json.dumps(row,ensure_ascii=False)+'\n');stream.flush();valid+=int(row['valid'])
            if not row['valid']:print('INVALID',row['seed'],row['variant'],flush=True)
            if i%25==0 or i==len(jobs):print(a.stage,i,'/',len(jobs),'seconds',round(time.monotonic()-start,1),flush=True)
    print('VALID',valid,'/',len(jobs),flush=True)

if __name__=='__main__':main()
