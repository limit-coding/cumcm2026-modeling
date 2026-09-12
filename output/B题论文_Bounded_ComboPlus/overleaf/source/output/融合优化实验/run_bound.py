import bootstrap_fusion
from bootstrap_fusion import HERE,PROJECT
import argparse,json,hashlib,random,time
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from evaluate_bound import execute,valid
from compare import LAYOUTS,ERRORS
VARIANTS=['strong7','all','bound_original','bound_all','guarded_all']

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--stage',choices=['test','stress','regression'],required=True);args=ap.parse_args()
    jobs=[];out=HERE/'results'
    if args.stage=='test':
        for i in range(400):
            for v in VARIANTS:jobs.append((104000+i,LAYOUTS[i%4],ERRORS[(i//4)%5],v,None,f'bound_test_representative/{v}' if i==0 else None))
    elif args.stage=='stress':
        for k in range(10):
            for e in ('zero','constant_positive','hashed'):
                for v in VARIANTS:jobs.append((9000+k,'stress_'+str(k),e,v,k,None))
    else:
        for seed,error in ((102250,'constant_negative'),(102114,'hashed'),(102010,'constant_negative')):
            for v in VARIANTS:jobs.append((seed,'clustered',error,v,None,f'count_regression/{v}'))
    random.Random(105002).shuffle(jobs)
    files=list(HERE.glob('*.py'))+[HERE/'第二阶段_数量上界规则验证.md']
    for folder in ('B题第三问/code','B题第三问/simulator/jammer_sim','交替点组实验','持续优化'):
        files+=list((PROJECT/'output'/folder).glob('*.py'))
    files+=[PROJECT/'output/B题第三问/results/selected_config.json',PROJECT/'output/B题第一问/code/geometry.py']
    manifest=dict(jobs=jobs,files={p.relative_to(PROJECT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in files})
    (out/f'manifest_bound_{args.stage}.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    rows=[];start=time.monotonic()
    with ProcessPoolExecutor(max_workers=4) as pool:
        for r in pool.map(execute,jobs):
            rows.append(r)
            if not valid(r):print('FAIL',r['seed'],r['variant'],r['stop_reason'],flush=True)
            if len(rows)%80==0:print(args.stage,len(rows),'/',len(jobs),round(time.monotonic()-start,1),flush=True)
    (out/f'bound_{args.stage}.json').write_text(json.dumps(rows,indent=2),encoding='utf-8')
    summary={v:dict(mean_s=float(np.mean([r['average_time_s'] for r in rows if r['variant']==v])),valid=sum(valid(r) for r in rows if r['variant']==v),n=sum(r['variant']==v for r in rows)) for v in VARIANTS}
    (out/f'summary_bound_{args.stage}.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print(json.dumps(summary,indent=2))

if __name__=='__main__':main()
