"""Replay frozen research candidates; does not change the released default."""
from pathlib import Path
from datetime import datetime,timezone
import argparse,sys,json
ROOT=Path(__file__).resolve().parent;HERE=ROOT/'output/局部续策价值实验'
sys.path.insert(0,str(HERE))
import experiment as ex

def main():
    if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(encoding='utf-8')
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--strategy',choices=ex.VARIANTS,default=ex.BASELINE)
    ap.add_argument('--seed',type=int,default=42)
    ap.add_argument('--count',type=int,choices=range(10,17),default=13)
    ap.add_argument('--layout',choices=ex.old.LAYOUTS,default='uniform')
    ap.add_argument('--error',choices=ex.old.ERRORS,default='hashed')
    a=ap.parse_args()
    frozen=json.loads((HERE/'results/frozen.json').read_text(encoding='utf-8'))
    if frozen!=ex.hashes():raise RuntimeError('Frozen source changed')
    stage='manual_'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%f')
    r=ex.execute((3,stage,a.count,a.seed,a.layout,a.error,0,a.strategy,True))
    print(json.dumps({k:r[k] for k in ('variant','n','seed','cleared_count','virtual_time_s','average_time_s','valid')},indent=2))
    print('Local synthetic evaluation, not official score. Logs: '+str(HERE/'results'/f'q3_{stage}'))
    return 0 if r['valid'] else 1

if __name__=='__main__':raise SystemExit(main())
