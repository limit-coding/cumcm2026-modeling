"""Frozen same-scene mechanism factorial, using the existing Q3 evaluator."""
import bootstrap_transfer
from bootstrap_transfer import HERE,PROJECT
import argparse,hashlib,json,random,platform,time
from concurrent.futures import ProcessPoolExecutor
import run_stability as old
from transfer_policy import policy_class,VARIANTS
old.HERE=HERE

def hashes():
    dirs=['B题第一问/code','B题第三问/code','B题第三问/simulator/jammer_sim','B题第四问/code',
          '融合优化实验','交替点组实验','扫描点密度实验','持续优化','科研迁移稳定性实验']
    files=[p for d in dirs for p in (PROJECT/'output'/d).glob('*.py')]
    files += [HERE/n for n in ['bootstrap_transfer.py','reference_b.py','transfer_policy.py','experiment.py']]
    files += [PROJECT/'output/B题第三问/results/selected_config.json']
    return {p.relative_to(PROJECT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in files}

def execute(job):
    old.Research3=policy_class(job[7]);return old.execute(job)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--stage',choices=['smoke','dev','test','stress','cpu','regression'],required=True)
    ap.add_argument('--workers',type=int,default=4);a=ap.parse_args();out=HERE/'results';out.mkdir(exist_ok=True)
    file=out/f'{a.stage}.jsonl'
    if file.exists():raise FileExistsError('Preserve evidence, never overwrite existing stage')
    frozen=out/'frozen.json'
    if frozen.exists():assert json.loads(frozen.read_text())==hashes(),'Frozen source changed'
    else:frozen.write_text(json.dumps(hashes(),indent=2),encoding='utf-8')
    variants=list(VARIANTS)
    if a.stage in ('test','stress','cpu'):
        selected=json.loads((out/'selected.json').read_text())['selected']
        variants=list(dict.fromkeys(['h000','ref01','ref41',selected]))
    jobs=[];base=110000000+dict(smoke=0,dev=100000,test=200000,stress=300000,cpu=400000,regression=500000)[a.stage]
    if a.stage=='regression':
        for seed,error in [(9516053,'hashed'),(9516072,'constant_negative')]:
            for v in variants:jobs.append((3,a.stage,16,seed,'clustered',error,0,v,True))
    else:
        for n in range(10,17):
            for j in range(dict(smoke=1,dev=20,test=100,stress=12,cpu=3)[a.stage]):
                layout=old.LAYOUTS[(j//5)%4];error=old.ERRORS[j%5]
                if a.stage=='stress':layout='boundary' if j%2 else 'minimum_radius'
                for v in variants:jobs.append((3,a.stage,n,base+(n-10)*1000+j,layout,error,0,v,j==0 and n==10))
    random.Random(base).shuffle(jobs)
    design=dict(stage=a.stage,jobs=jobs,variants=variants,workers=a.workers,hashes=hashes(),python=platform.python_version())
    (out/f'{a.stage}_design.json').write_text(json.dumps(design,indent=2),encoding='utf-8')
    start=time.monotonic();valid=0
    with file.open('x',encoding='utf-8') as f,ProcessPoolExecutor(max_workers=a.workers) as pool:
        for i,r in enumerate(pool.map(execute,jobs),1):
            f.write(json.dumps(r,ensure_ascii=False)+'\n');f.flush();valid+=int(r['valid'])
            if not r['valid']:print('INVALID',r['seed'],r['variant'],r['stop_reason'],flush=True)
            if i%100==0 or i==len(jobs):print(a.stage,i,'/',len(jobs),'seconds',round(time.monotonic()-start,1),flush=True)
    print('VALID',valid,'/',len(jobs),flush=True)

if __name__=='__main__':main()
