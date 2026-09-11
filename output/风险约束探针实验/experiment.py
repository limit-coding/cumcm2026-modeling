"""Run paired Q4 trials in the existing checked evaluator, preserve all rows."""
import bootstrap_risk
from bootstrap_risk import HERE,PROJECT
import argparse,hashlib,json,random,time,platform
from concurrent.futures import ProcessPoolExecutor
import numpy as np
import run_stability as prior
from risk_policy import Risk4,VARIANTS,OPTIONS
import importlib.util
spec=importlib.util.spec_from_file_location('active_experiment',PROJECT/'output/主动搜索组合实验/experiment.py')
active=importlib.util.module_from_spec(spec);spec.loader.exec_module(active)
metrics=active.metrics
prior.HERE=HERE;prior.Research4=Risk4
execute=prior.execute

def hashes():
    dirs=['B题第一问/code','B题第三问/code','B题第三问/simulator/jammer_sim','B题第四问/code',
          '融合优化实验','交替点组实验','扫描点密度实验','持续优化','科研迁移稳定性实验','主动搜索组合实验','风险约束探针实验']
    return {p.relative_to(PROJECT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
            for d in dirs for p in (PROJECT/'output'/d).glob('*.py')}

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--stage',choices=['smoke','dev','test','stress','cpu','regression'],required=True)
    ap.add_argument('--workers',type=int,default=4);args=ap.parse_args()
    stage=args.stage;out=HERE/'results';out.mkdir(exist_ok=True)
    target=out/f'{stage}.jsonl'
    if target.exists():raise FileExistsError('Evidence exists; never overwrite or restart blindly')
    if stage in ('smoke','dev'):variants=VARIANTS
    else:
        sel=json.loads((out/'selected.json').read_text())
        assert sel['hashes']==hashes(),'Frozen source changed'
        variants=['q4_combo','s4_probe_share',sel['selected']]
    jobs=[];offset=dict(smoke=0,dev=100000,test=200000,stress=300000,cpu=400000,regression=500000)[stage]
    if stage=='regression':
        for seed,error in [(426013,'hashed'),(4026026,'constant_positive')]:
            # Old case 426013 parameters are loaded from original case evidence below.
            if seed==426013:
                old=json.loads((PROJECT/'output/科研迁移稳定性实验/results/q4_test.json').read_text())
                row=next(r for r in old if r['seed']==seed)
                layout,error,profile=row['layout'],row['error'],row['profile']
            else:layout,profile='boundary',1
            for v in variants:jobs.append((4,stage,16,seed,layout,error,profile,v,True))
    else:
        for n in range(10,17):
            for j in range(dict(smoke=1,dev=20,test=100,stress=12,cpu=3)[stage]):
                layout=prior.LAYOUTS[(j//5)%4];error=prior.ERRORS[j%5]
                profile=j//20 if stage=='test' else j%5
                if stage=='stress':layout='boundary' if j%2 else 'minimum_radius';profile=5+j%3
                for v in variants:jobs.append((4,stage,n,84000000+offset+(n-10)*1000+j,layout,error,profile,v,j==0 and n==10))
    random.Random(84000000+offset).shuffle(jobs)
    manifest=dict(stage=stage,variants=variants,jobs=jobs,hashes=hashes(),python=platform.python_version(),workers=args.workers)
    (out/f'{stage}_design.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    rows=[];start=time.monotonic()
    with target.open('x',encoding='utf-8') as f,ProcessPoolExecutor(max_workers=args.workers) as pool:
        for r in pool.map(execute,jobs):
            rows.append(r);f.write(json.dumps(r,ensure_ascii=False)+'\n');f.flush()
            if not r['valid']:print('INVALID',r['variant'],r['seed'],r['stop_reason'],flush=True)
            if len(rows)%50==0 or len(rows)==len(jobs):print(stage,len(rows),'/',len(jobs),'elapsed',round(time.monotonic()-start,1),flush=True)
    assert len(rows)==len(jobs)
    if stage=='dev':
        scores=[metrics(rows,'q4_combo',v) for v in OPTIONS]
        eligible=[s for s in scores if s['development_gate']]
        valid=[s for s in scores if s['all_valid']]
        selected=min(eligible or valid,key=lambda s:s['mean'])['variant'] if valid else 'q4_combo'
        decision=dict(selected=selected,development_pass=bool(eligible),scores=scores,hashes=manifest['hashes'],test_seen=False)
        (out/'selected.json').write_text(json.dumps(decision,indent=2),encoding='utf-8')
        print(json.dumps({k:decision[k] for k in ['selected','development_pass']},indent=2),flush=True)
    print('VALID',sum(r['valid'] for r in rows),'/',len(rows),flush=True)

if __name__=='__main__':main()
