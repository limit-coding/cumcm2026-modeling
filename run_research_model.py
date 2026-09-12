"""Replay the latest evidence-selected Q3/Q4 policy in the existing local engine."""
from pathlib import Path
import argparse,sys,json,importlib.util
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'output/科研迁移稳定性实验'))

def main():
    if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(encoding='utf-8')
    from run_stability import execute,valid
    from released_research import recommendation
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--mode',type=int,choices=[3,4],default=4)
    ap.add_argument('--seed',type=int,default=42)
    ap.add_argument('--count',type=int,choices=range(10,17),default=13)
    ap.add_argument('--layout',choices=['uniform','boundary','clustered','minimum_radius'],default='uniform')
    ap.add_argument('--error',choices=['zero','constant_positive','constant_negative','hashed','smooth'],default='hashed')
    ap.add_argument('--profile',type=int,choices=range(8),default=1)
    ap.add_argument('--baseline',action='store_true')
    args=ap.parse_args()
    result_folder=ROOT/'output/科研迁移稳定性实验/results'
    if args.mode==3 and not args.baseline:
        from released_transfer_model import recommendation as transfer_recommendation
        variant=transfer_recommendation()
        here=ROOT/'output/01_41机制迁移实验'
        sys.path.insert(0,str(here))
        spec=importlib.util.spec_from_file_location('transfer_experiment',here/'experiment.py')
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        execute=module.execute;result_folder=here/'results'
    elif args.mode==4 and not args.baseline:
        from released_q4_redesign import recommendation as redesign_recommendation
        variant=redesign_recommendation()
        here=ROOT/'output/第四问结构优化实验'
        sys.path.insert(0,str(here))
        spec=importlib.util.spec_from_file_location('redesign_experiment',here/'experiment.py')
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        execute=module.execute;result_folder=here/'results'
    else:
        variant=('guarded_all' if args.mode==3 else 'q4_original') if args.baseline else recommendation(args.mode)
    # Count and directional profile configure only the evaluator, not the policy.
    stage='manual_'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%f')
    r=execute((args.mode,stage,args.count,args.seed,args.layout,args.error,args.profile,variant,True))
    print(json.dumps({k:r[k] for k in ('mode','variant','n','seed','cleared_count','virtual_time_s','average_time_s','valid')},ensure_ascii=False,indent=2))
    print('本地合成场景；不是官方成绩。日志：'+str(result_folder/f'q{args.mode}_{stage}/{args.seed}_{variant}'))
    return 0 if valid(r) else 1

if __name__=='__main__':raise SystemExit(main())
