"""Compare the Q4 current local model and newly audited redesign candidates."""
from pathlib import Path
import sys,json,importlib.util,argparse
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parent;HERE=ROOT/'output/第四问结构优化实验'

def main():
    if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(encoding='utf-8')
    from released_q4_redesign import recommendation
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--strategy',choices=['recommended','local','candidate','exact'],default='recommended')
    ap.add_argument('--count',type=int,choices=range(10,17),default=13);ap.add_argument('--seed',type=int,default=42)
    ap.add_argument('--layout',choices=['uniform','boundary','clustered','minimum_radius'],default='uniform')
    ap.add_argument('--error',choices=['zero','constant_positive','constant_negative','hashed','smooth'],default='hashed')
    ap.add_argument('--profile',type=int,choices=range(8),default=1);args=ap.parse_args()
    variant=recommendation()
    if args.strategy=='local':variant='base'
    elif args.strategy=='candidate':variant=json.loads((HERE/'results/selected.json').read_text(encoding='utf-8'))['selected']
    elif args.strategy=='exact':variant='exact'
    spec=importlib.util.spec_from_file_location('redesign_experiment',HERE/'experiment.py')
    ex=importlib.util.module_from_spec(spec);spec.loader.exec_module(ex)
    stage='manual_'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%f')
    result=ex.execute((4,stage,args.count,args.seed,args.layout,args.error,args.profile,variant,True))
    print(json.dumps({k:result[k] for k in ('variant','n','seed','cleared_count','virtual_time_s','average_time_s','valid')},ensure_ascii=False,indent=2))
    print('本地合成场景，非官方成绩。日志：'+str(HERE/f'results/q4_{stage}/{args.seed}_{variant}'))
    return 0 if result['valid'] else 1

if __name__=='__main__':raise SystemExit(main())
