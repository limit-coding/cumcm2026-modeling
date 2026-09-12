"""Replay the current exact Q4 policy or the rejected visible-region candidate."""
from pathlib import Path
import sys,json,hashlib,argparse,importlib.util
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parent;HERE=ROOT/'output/定向可见域实验'

def main():
    if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(encoding='utf-8')
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--strategy',choices=['recommended','local','candidate'],default='recommended')
    ap.add_argument('--count',type=int,choices=range(10,17),default=13);ap.add_argument('--seed',type=int,default=42)
    ap.add_argument('--layout',choices=['uniform','boundary','clustered','minimum_radius'],default='uniform')
    ap.add_argument('--error',choices=['zero','constant_positive','constant_negative','hashed','smooth'],default='hashed')
    ap.add_argument('--profile',type=int,choices=range(8),default=1);args=ap.parse_args()
    decision=json.loads((HERE/'results/decision.json').read_text(encoding='utf-8'))
    canonical=json.loads((HERE/'canonical_source_hashes.json').read_text(encoding='utf-8'))
    assert canonical.keys()==decision['hashes'].keys()
    for relative,expected in decision['hashes'].items():
        data=(ROOT/relative).read_bytes()
        if hashlib.sha256(data).hexdigest()!=expected and hashlib.sha256(data.replace(b'\r\n',b'\n')).hexdigest()!=canonical[relative]:
            raise RuntimeError('Audited source changed: '+relative)
    sys.path.insert(0,str(HERE))
    spec=importlib.util.spec_from_file_location('visibility_manual_experiment',HERE/'experiment.py')
    ex=importlib.util.module_from_spec(spec);spec.loader.exec_module(ex)
    use_candidate=args.strategy=='candidate' or args.strategy=='recommended' and decision['adopt'] and all(decision['gates'].values())
    variant=decision['selected'] if use_candidate else ex.BASELINE
    stage='manual_'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%f')
    result=ex.execute((4,stage,args.count,args.seed,args.layout,args.error,args.profile,variant,True))
    print(json.dumps({k:result[k] for k in ('variant','n','seed','cleared_count','virtual_time_s','average_time_s','valid')},ensure_ascii=False,indent=2))
    print('现有本地合成引擎，非官方跑分。日志：'+str(HERE/f'results/q4_{stage}/{args.seed}_{variant}'))
    return 0 if result['valid'] else 1

if __name__=='__main__':raise SystemExit(main())
