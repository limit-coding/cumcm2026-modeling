import bootstrap_groups
from bootstrap_groups import HERE,PROJECT
import argparse,json,hashlib,random,time
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from evaluate_groups import execute,valid,VARIANTS
from compare import LAYOUTS,ERRORS

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--stage',choices=['train','test','stress'],required=True);args=ap.parse_args()
    out=HERE/'results';out.mkdir(exist_ok=True)
    if args.stage!='train':assert (out/'selection.json').exists(),'Lock development selection first'
    jobs=[]
    if args.stage=='stress':
        for kind in range(10):
            for error in ('zero','constant_positive','hashed'):
                for v in VARIANTS:jobs.append((9000+kind,'stress_'+str(kind),error,v,kind,None))
    else:
        n,start=(40,91000) if args.stage=='train' else (200,92000)
        for i in range(n):
            for v in VARIANTS:jobs.append((start+i,LAYOUTS[i%4],ERRORS[(i//4)%5],v,None,f'{args.stage}_representative/{v}' if i==0 else None))
    random.Random(93002).shuffle(jobs)
    files=list(HERE.glob('*.py'))+[HERE/'用户思路003与交替点组测试记录.md']
    files+=list((PROJECT/'output/B题第三问/code').glob('*.py'))+list((PROJECT/'output/B题第三问/simulator/jammer_sim').glob('*.py'))
    files += [PROJECT/'output/持续优化/compare.py',PROJECT/'output/B题第一问/code/geometry.py',PROJECT/'output/B题第三问/results/selected_config.json',PROJECT/'output/扫描点密度实验/density.py']
    (out/f'manifest_{args.stage}.json').write_text(json.dumps(dict(jobs=jobs,files={str(p.relative_to(PROJECT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}),indent=2),encoding='utf-8')
    rows=[];start=time.monotonic()
    with ProcessPoolExecutor(max_workers=4) as pool:
        for r in pool.map(execute,jobs):
            rows.append(r)
            if not valid(r):print('FAIL',r['seed'],r['variant'],r['stop_reason'],flush=True)
            if len(rows)%40==0:print(args.stage,len(rows),'/',len(jobs),round(time.monotonic()-start,1),flush=True)
    (out/f'{args.stage}.json').write_text(json.dumps(rows,indent=2),encoding='utf-8')
    summary={v:dict(mean_s=float(np.mean([r['average_time_s'] for r in rows if r['variant']==v])) if all(valid(r) for r in rows if r['variant']==v) else None,
                   valid=sum(valid(r) for r in rows if r['variant']==v),n=sum(r['variant']==v for r in rows)) for v in VARIANTS}
    (out/f'summary_{args.stage}.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    if args.stage=='train':
        candidates=[v for v in ('tri_stage','tri_adaptive','square_stage','square_adaptive') if summary[v]['mean_s'] is not None]
        candidate=min(candidates,key=lambda v:summary[v]['mean_s']) if candidates else None
        (out/'selection.json').write_text(json.dumps(dict(primary_candidate=candidate,same_geometry_control=candidate.split('_')[0]+'_pool' if candidate else None),indent=2),encoding='utf-8')
    print(json.dumps(summary,indent=2))

if __name__=='__main__':main()
