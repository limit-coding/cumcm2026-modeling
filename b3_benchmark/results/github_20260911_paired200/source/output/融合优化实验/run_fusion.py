import bootstrap_fusion
from bootstrap_fusion import HERE,PROJECT
import argparse,json,hashlib,random,time
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from evaluate_fusion import execute,valid,VARIANTS
from fusion_policy import OPTIONS
from compare import LAYOUTS,ERRORS

def confirm_variants(candidate):
    vv=['strong7','tri_pool',candidate]
    flags=OPTIONS[candidate]
    for key,enabled in flags.items():
        if enabled:
            ablate={**flags,key:False}
            vv.append(next(v for v,op in OPTIONS.items() if op==ablate))
    return list(dict.fromkeys(vv))

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--stage',choices=['functional','train','test','stress'],required=True);args=ap.parse_args()
    out=HERE/'results';out.mkdir(exist_ok=True)
    variants=VARIANTS if args.stage in ('train','functional') else json.loads((out/'selection.json').read_text())['confirm_variants']
    jobs=[]
    if args.stage=='stress':
        for k in range(10):
            for err in ('zero','constant_positive','hashed'):
                for v in variants:jobs.append((9000+k,'stress_'+str(k),err,v,k,None))
    else:
        n,start={'functional':(2,100900),'train':(80,101000),'test':(400,102000)}[args.stage]
        for i in range(n):
            for v in variants:jobs.append((start+i,LAYOUTS[i%4] if args.stage!='functional' else 'minimum_radius',ERRORS[(i//4)%5] if args.stage!='functional' else 'hashed',v,None,f'{args.stage}_representative/{v}' if i==0 else None))
    random.Random(103002).shuffle(jobs)
    files=list(HERE.glob('*.py'))+[HERE/'用户思路004_融合优化与科研借鉴.md']
    for folder in ('B题第三问/code','B题第三问/simulator/jammer_sim','交替点组实验','扫描点密度实验','持续优化'):
        files+=list((PROJECT/'output'/folder).glob('*.py'))
    files+=[PROJECT/'output/B题第一问/code/geometry.py',PROJECT/'output/B题第三问/results/selected_config.json']
    manifest=dict(jobs=jobs,files={p.relative_to(PROJECT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in files})
    (out/f'manifest_{args.stage}.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    rows=[];start=time.monotonic()
    with ProcessPoolExecutor(max_workers=4) as pool:
        for r in pool.map(execute,jobs):
            rows.append(r)
            if not valid(r):print('FAIL',r['seed'],r['variant'],r['stop_reason'],flush=True)
            if len(rows)%20==0:print(args.stage,len(rows),'/',len(jobs),round(time.monotonic()-start,1),flush=True)
    (out/f'{args.stage}.json').write_text(json.dumps(rows,indent=2),encoding='utf-8')
    summary={v:dict(mean_s=float(np.mean([r['average_time_s'] or float('inf') for r in rows if r['variant']==v])),valid=sum(valid(r) for r in rows if r['variant']==v),n=sum(r['variant']==v for r in rows)) for v in variants}
    (out/f'summary_{args.stage}.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    if args.stage=='train':
        candidates=[v for v in OPTIONS if summary[v]['valid']==summary[v]['n']]
        if not candidates:raise RuntimeError('No valid candidate')
        selected=min(candidates,key=lambda v:summary[v]['mean_s'])
        (out/'selection.json').write_text(json.dumps(dict(primary_candidate=selected,confirm_variants=confirm_variants(selected)),indent=2),encoding='utf-8')
    print(json.dumps(summary,indent=2))

if __name__=='__main__':main()
