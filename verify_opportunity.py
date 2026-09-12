"""Baseline identity and independent budget reconstruction from public logs."""
from pathlib import Path
import sys,json,argparse,importlib.util,collections
import numpy as np
ROOT=Path(__file__).resolve().parent;HERE=ROOT/'output/观测机会成本实验';OUT=HERE/'results'
sys.path.insert(0,str(HERE))

def identity():
    spec=importlib.util.spec_from_file_location('opportunity_identity',HERE/'experiment.py')
    ex=importlib.util.module_from_spec(spec);spec.loader.exec_module(ex)
    from transfer_policy import Hybrid
    ex.old.Research3=Hybrid
    rows=[json.loads(s) for s in (OUT/'smoke.jsonl').read_text(encoding='utf-8').splitlines()];checks=[]
    for r in rows:
        if r['variant']!=ex.BASELINE:continue
        b=ex.old.execute((3,'identity',r['n'],r['seed'],r['layout'],r['error'],r['profile'],'bounded',False))
        assert b['valid'] and r['valid'] and b['action_trace_sha256']==r['action_trace_sha256'] and b['virtual_time_s']==r['virtual_time_s']
        checks.append(dict(n=r['n'],seed=r['seed'],valid=True))
    assert len(checks)==7
    (OUT/'identity.json').write_text(json.dumps(dict(valid=True,additional_runs=7,cases=checks),indent=2),encoding='utf-8')
    print('Baseline identity with current bounded:',len(checks),'/7')

def budgets():
    audits=[]
    for path in OUT.glob('q3_*/*/events.jsonl'):
        summary=json.loads((path.parent/'summary.json').read_text(encoding='utf-8'))
        decisions=[json.loads(s) for s in (path.parent/'decisions.jsonl').read_text(encoding='utf-8').splitlines()]
        events=[json.loads(s) for s in path.read_text(encoding='utf-8').splitlines()]
        serial=0;xy=(0.,0.);measurements=collections.Counter();pending={}
        for e in events:
            if e['kind']=='request':pending[e['request']['request_id']]=e
            if e['kind']!='response':continue
            assert e['http_status']==200 and e['response']['accepted']
            request=pending[e['request_id']]['request']
            if 'position' not in request:continue
            point=request['position'];q=(point['x'],point['y'])
            if q!=xy:serial+=1;xy=q
            if e['path']=='/measure':measurements[(serial,request['channel'],q)]+=1
        used=collections.Counter();actual=0
        for d in decisions:
            if d.get('event')!='optional_sensing_budget':continue
            key=(d['stop_serial'],d['channel'],tuple(d['point']))
            assert measurements[key]>0;measurements[key]-=1
            used[d['stop_serial']]+=1;actual+=1
            assert used[d['stop_serial']]==d['used']<=d['limit']
        assert serial==summary['scheduling']['physical_stops']
        if summary['variant']!='legacy_all':
            assert actual==summary['scheduling']['optional_executed']==summary['mechanisms']['extra_measurements']
            assert max(used.values(),default=0)==summary['scheduling']['max_optional_at_stop']
        audits.append(dict(path=path.relative_to(HERE).as_posix(),optional_measurements=actual,actual_stops=serial,valid=True))
    result=dict(valid=True,scope='Saved full public logs and decisions; stage-wide result counters checked by analyzer',files=len(audits),
                optional_measurements=sum(r['optional_measurements'] for r in audits),audits=audits)
    (OUT/'budget_audit.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print('Budget audit files',result['files'],'optional measurements',result['optional_measurements'])

def delivery():
    import hashlib,zipfile
    manifest=json.loads((HERE/'delivery_manifest.json').read_text(encoding='utf-8'))
    for name,want in manifest.items():assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==want,name
    frozen=json.loads((OUT/'frozen.json').read_text(encoding='utf-8'))
    with zipfile.ZipFile(HERE/'source_snapshot.zip') as z:
        assert set(z.namelist())==set(frozen)
        for name,want in frozen.items():assert hashlib.sha256(z.read(name)).hexdigest()==want,name
    test=[json.loads(s) for s in (OUT/'test.jsonl').read_text(encoding='utf-8').splitlines()]
    manual=list(OUT.glob('q3_manual_*/*/summary.json'));assert len(manual)==2
    for path in manual:
        r=json.loads(path.read_text(encoding='utf-8'))
        ref=next(x for x in test if x['seed']==r['seed'] and x['variant']==r['variant'])
        assert r['valid'] and r['action_trace_sha256']==ref['action_trace_sha256'] and r['virtual_time_s']==ref['virtual_time_s']
    print('Delivery hashes:',len(manifest),'Frozen archive:',len(frozen),'CLI exact replays:',len(manual))

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('action',choices=['identity','budgets','delivery']);a=ap.parse_args()
    {'identity':identity,'budgets':budgets,'delivery':delivery}[a.action]()
