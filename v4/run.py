from pathlib import Path
import argparse,hashlib,json,sys,uuid
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'core'))

def main():
    ap=argparse.ArgumentParser(description='Run this package fixed new algorithm on the existing local engine')
    ap.add_argument('--check',action='store_true')
    ap.add_argument('--seed',type=int,default=42)
    ap.add_argument('--count',type=int,choices=range(10,17),default=13)
    ap.add_argument('--layout',choices=['uniform','boundary','clustered','minimum_radius'],default='uniform')
    ap.add_argument('--error',choices=['zero','constant_positive','constant_negative','hashed','smooth'],default='hashed')
    ap.add_argument('--profile',type=int,choices=range(8),default=None)
    a=ap.parse_args()
    manifest=json.loads((ROOT/'MANIFEST.json').read_text(encoding='utf-8'))
    for name,expected in manifest['files'].items():
        if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=expected:
            raise RuntimeError('Package file missing or modified: '+name)
    from policy import MODE,STRATEGY,Policy,Config
    assert MODE==manifest['mode'] and STRATEGY==manifest['strategy']
    ctl=Policy(lambda *args: (_ for _ in ()).throw(RuntimeError('Unexpected action during check')),
               Config(**json.loads((ROOT/'config.json').read_text(encoding='utf-8'))),research_variant=STRATEGY)
    actual=getattr(ctl,'history_variant',getattr(ctl,'cross_variant',None))
    assert actual==STRATEGY
    if a.check:
        print(json.dumps(dict(checked=True,version=manifest['version'],mode=MODE,algorithm=actual)))
        return 0
    from local_engine import execute
    stage=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%f')+'_'+uuid.uuid4().hex[:8]
    profile=(0 if MODE==3 else 1) if a.profile is None else a.profile
    result=execute((MODE,stage,a.count,a.seed,a.layout,a.error,profile,STRATEGY,True))
    print(json.dumps({k:result[k] for k in ('mode','variant','n','seed','cleared_count','virtual_time_s','valid','action_trace_sha256')},ensure_ascii=False,indent=2))
    print('Logs:',ROOT/'runs'/stage)
    return 0 if result['valid'] else 1

if __name__=='__main__':raise SystemExit(main())
