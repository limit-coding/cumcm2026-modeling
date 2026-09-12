"""Replay frozen continuous-orientation candidates in the existing local evaluator."""
from pathlib import Path
from datetime import datetime,timezone
import argparse,hashlib,json,sys
ROOT=Path(__file__).resolve().parent;HERE=ROOT/'output/跨频道探针实验'
sys.path.insert(0,str(HERE))
import experiment as ex

def check_sources():
    frozen=json.loads((HERE/'results/frozen.json').read_text(encoding='utf-8'))
    canonical_path=HERE/'canonical_source_hashes.json'
    canonical=json.loads(canonical_path.read_text(encoding='utf-8')) if canonical_path.exists() else {}
    for path,expected in frozen.items():
        data=(ROOT/path).read_bytes()
        if hashlib.sha256(data).hexdigest()!=expected and hashlib.sha256(data.replace(b'\r\n',b'\n')).hexdigest()!=canonical.get(path):
            raise RuntimeError('Frozen source changed: '+path)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--strategy',choices=(*ex.VARIANTS,'recommended'),default='recommended')
    ap.add_argument('--seed',type=int,default=42)
    ap.add_argument('--count',type=int,choices=range(10,17),default=13)
    ap.add_argument('--layout',choices=ex.old.LAYOUTS,default='uniform')
    ap.add_argument('--error',choices=ex.old.ERRORS,default='hashed')
    ap.add_argument('--profile',type=int,choices=range(8),default=0)
    ap.add_argument('--check',action='store_true');a=ap.parse_args();check_sources()
    decision=json.loads((HERE/'results/decision.json').read_text(encoding='utf-8'))
    v=(decision['selected'] if decision['adopt'] and all(decision['gates'].values()) else ex.BASELINE) if a.strategy=='recommended' else a.strategy
    if a.check:
        print('Cross-channel experiment recommendation:',v);return 0
    stage='manual_'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%f')
    r=ex.execute((4,stage,a.count,a.seed,a.layout,a.error,a.profile,v,True))
    print(json.dumps({k:r[k] for k in ('variant','n','seed','cleared_count','virtual_time_s','program_time_s','valid','action_trace_sha256')},indent=2))
    print('Existing local synthetic engine, not official score. Logs:',HERE/'results'/f'q4_{stage}')
    return 0 if r['valid'] else 1

if __name__=='__main__':raise SystemExit(main())
