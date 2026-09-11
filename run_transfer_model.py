"""Replay local, 01, 41, or the evidence-selected Q3 transfer on one fixed scene."""
from pathlib import Path
from datetime import datetime,timezone
import argparse,importlib.util,sys,json
ROOT=Path(__file__).resolve().parent;HERE=ROOT/'output/01_41机制迁移实验'
sys.path.insert(0,str(HERE))

def main():
    if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(encoding='utf-8')
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--strategy',choices=['recommended','local','01','41','candidate'],default='recommended')
    ap.add_argument('--seed',type=int,default=42);ap.add_argument('--count',type=int,choices=range(10,17),default=13)
    ap.add_argument('--layout',choices=['uniform','boundary','clustered','minimum_radius'],default='uniform')
    ap.add_argument('--error',choices=['zero','constant_positive','constant_negative','hashed','smooth'],default='hashed')
    args=ap.parse_args()
    from released_transfer_model import recommendation
    recommended=recommendation()
    chosen=json.loads((HERE/'results/selected.json').read_text())['selected']
    variant={'recommended':recommended,'local':'h000','01':'ref01','41':'ref41','candidate':chosen}[args.strategy]
    spec=importlib.util.spec_from_file_location('transfer_experiment',HERE/'experiment.py')
    ex=importlib.util.module_from_spec(spec);spec.loader.exec_module(ex)
    stage='manual_'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%f')
    row=ex.execute((3,stage,args.count,args.seed,args.layout,args.error,0,variant,True))
    print(json.dumps({k:row[k] for k in ['variant','n','seed','cleared_count','virtual_time_s','average_time_s','valid']},ensure_ascii=False,indent=2))
    print('推荐版本：'+recommended+'；本地合成场景，不是官方成绩。')
    print(str(HERE/f'results/q3_{stage}/{args.seed}_{variant}'))
    return 0 if row['valid'] else 1
if __name__=='__main__':raise SystemExit(main())
