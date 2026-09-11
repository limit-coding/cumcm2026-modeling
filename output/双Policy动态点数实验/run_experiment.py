import bootstrap_policy
from bootstrap_policy import HERE,PROJECT
import argparse,json,random,hashlib,time
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from evaluate import execute,valid,VARIANTS
from compare import LAYOUTS,ERRORS

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--stage',choices=['test','stress'],required=True);args=ap.parse_args()
    out=HERE/'results';out.mkdir(exist_ok=True);jobs=[]
    if args.stage=='test':
        for i in range(100):
            for v in VARIANTS:jobs.append((81000+i,LAYOUTS[i%4],ERRORS[(i//4)%5],v,None,f'representative/{v}' if i==0 else None))
    else:
        for kind in range(10):
            for error in ('zero','constant_positive','hashed'):
                for v in VARIANTS:jobs.append((9000+kind,'stress_'+str(kind),error,v,kind,None))
    random.Random(82002).shuffle(jobs)
    files=list(HERE.glob('*.py'))+[HERE/'用户思路002与双Policy测试记录.md']
    files+=list((PROJECT/'output/B题第三问/code').glob('*.py'))
    files+=list((PROJECT/'output/B题第三问/simulator/jammer_sim').glob('*.py'))
    files+=[PROJECT/'output/持续优化/compare.py',PROJECT/'output/B题第一问/code/geometry.py',PROJECT/'output/B题第三问/results/selected_config.json']
    (out/f'manifest_{args.stage}.json').write_text(json.dumps(dict(jobs=jobs,files={str(p.relative_to(PROJECT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}),indent=2),encoding='utf-8')
    rows=[];start=time.monotonic()
    with ProcessPoolExecutor(max_workers=4) as pool:
        for r in pool.map(execute,jobs):
            rows.append(r)
            if not valid(r):print('FAIL',r['variant'],r['seed'],r['stop_reason'],flush=True)
            if len(rows)%25==0:print(args.stage,len(rows),'/',len(jobs),round(time.monotonic()-start,1),flush=True)
    (out/f'{args.stage}.json').write_text(json.dumps(rows,indent=2),encoding='utf-8')
    summary={v:dict(mean_s=float(np.mean([r['average_time_s'] for r in rows if r['variant']==v])) if all(valid(r) for r in rows if r['variant']==v) else None,valid=sum(valid(r) for r in rows if r['variant']==v),n=sum(r['variant']==v for r in rows)) for v in VARIANTS}
    (out/f'summary_{args.stage}.json').write_text(json.dumps(summary,indent=2),encoding='utf-8');print(json.dumps(summary,indent=2))

if __name__=='__main__':main()
