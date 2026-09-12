"""All-scene exact-lane action dominance audit, isolated from policy inputs."""
from analyze_q4_redesign import ex,HERE,OUT,load
from q4_redesign import Redesign4
from research_policy4 import Research4
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import json,argparse,time,hashlib
import numpy as np

def identity():
    rows,_=load('smoke');cases=[]
    for r in rows:
        if r['variant']!='base':continue
        ex.old.Research4=Research4
        b=ex.old.execute((4,'identity',r['n'],r['seed'],r['layout'],r['error'],r['profile'],'q4_combo',False))
        assert b['valid'] and r['valid']
        assert all(b[k]==r[k] for k in ('scenario_sha256','action_trace_sha256','virtual_time_s','cleared_count'))
        cases.append(dict(n=r['n'],seed=r['seed'],action_trace_sha256=b['action_trace_sha256']))
    assert len(cases)==7
    (OUT/'identity.json').write_text(json.dumps(dict(valid=True,additional_runs=7,cases=cases),indent=2),encoding='utf-8')
    print('Baseline identical: 7/7 complete action traces')

def capture(ref):
    requests={};events=[];decisions=[];observed=set()
    robot_original=ex.old.Robot;parent_original=ex.old.Research4
    def robot_factory(*args,log=None,**kwargs):
        def record(event):
            events.append(event)
            if event['kind']=='request':requests[event['request']['request_id']]=event['request']
            if event['kind']=='response' and event['path']=='/measure' and event['response'].get('measure_result') in ('direction','near'):
                observed.add(requests[event['request_id']]['channel'])
            if log:log(event)
        return robot_original(*args,log=record,**kwargs)
    class AuditParent(Redesign4):
        def __init__(self,transport,config,decision_log,**kwargs):
            def record(event):
                if event.get('event')=='certified_snapshot_stop':
                    assert len(observed)==16 and sorted(observed)==event['observed']
                    assert not observed.intersection(event['skipped'])
                if event.get('event')=='same_endpoint_channel_order':
                    before,after=event['before'],event['after'];initial=event['initial_channel']
                    assert Counter(before)==Counter(after) and before[-1]==after[-1] and after[0]==initial
                    switches=lambda seq:sum(a!=b for a,b in zip([initial]+seq,seq))
                    assert switches(before)-switches(after)==1
                decisions.append(event);decision_log(event)
            super().__init__(transport,config,record,**kwargs)
    ex.old.Robot=robot_factory;ex.old.Research4=AuditParent
    try:result=ex.old.execute((4,'dominance',ref['n'],ref['seed'],ref['layout'],ref['error'],ref['profile'],ref['variant'],False))
    finally:ex.old.Robot=robot_original;ex.old.Research4=parent_original
    assert result['valid'] and result['action_trace_sha256']==ref['action_trace_sha256'] and result['virtual_time_s']==ref['virtual_time_s']
    blocks=[]
    for e in events:
        if e['kind']!='response':continue
        assert e['http_status']==200 and e['response']['accepted']
        req=requests[e['request_id']]
        if 'position' not in req:continue
        p=req['position'];q=(p['x'],p['y']);response=e['response']
        action=(e['path'],req['channel'],response.get('measure_result',response.get('clear_result')),response.get('svd_deg'))
        if not blocks or blocks[-1][0]!=q:blocks.append((q,Counter()))
        blocks[-1][1][action]+=1
    return result,blocks,decisions

def pair_job(refs):
    seed=refs[0]['seed']
    try:
        a,aa,da=capture(refs[0]);b,bb,db=capture(refs[1])
        assert len(aa)==len(bb)
        assert b['virtual_time_s']<=a['virtual_time_s']+1e-7 and abs(a['move_m']-b['move_m'])<=1e-6
        removed=Counter();kept=0
        for (qa,ca),(qb,cb) in zip(aa,bb):
            assert qa==qb,'Motion block locations changed'
            assert not cb-ca,'Added or changed retained observation/action'
            kept+=sum(cb.values())
            for action,count in (ca-cb).items():
                assert action[0]=='/measure' and action[2]=='no_signal'
                removed[(qa,action[1])]+=count
        stopped=Counter()
        for event in db:
            if event.get('event')=='certified_snapshot_stop':
                for ch in event['skipped']:stopped[(tuple(event['point']),ch)]+=1
        assert removed==stopped,'A removed measurement lacked its public count certificate'
        record=dict(seed=seed,n=a['n'],valid=True,additional_runs=2,baseline_time_s=a['virtual_time_s'],exact_time_s=b['virtual_time_s'],
            position_blocks=len(aa),retained_actions=kept,deleted_certified_absent=sum(removed.values()),
            reordered_batches=sum(event.get('event')=='same_endpoint_channel_order' for event in db),
            baseline_action_sha256=a['action_trace_sha256'],exact_action_sha256=b['action_trace_sha256'])
        return record
    except Exception as exc:
        return dict(seed=seed,valid=False,error=repr(exc),additional_runs=2)

def dominance(workers):
    rows,_=load('test');seeds=sorted({r['seed'] for r in rows});assert len(seeds)==700
    jobs=[[next(r for r in rows if r['seed']==seed and r['variant']==v) for v in ('base','exact')] for seed in seeds]
    path=OUT/'dominance_cases.jsonl'
    if path.exists():raise FileExistsError('Preserve audit evidence')
    start=time.monotonic();records=[]
    with path.open('x',encoding='utf-8') as f,ProcessPoolExecutor(max_workers=workers) as pool:
        for i,r in enumerate(pool.map(pair_job,jobs),1):
            records.append(r);f.write(json.dumps(r)+'\n');f.flush()
            if not r['valid']:print('AUDIT FAIL',r,flush=True)
            if i%100==0 or i==len(jobs):print('dominance',i,'/700','seconds',round(time.monotonic()-start,1),flush=True)
    result=dict(valid=all(r['valid'] for r in records),cases=len(records),additional_runs=2*len(records),
        source_hashes=ex.hashes(),audited_retained_actions=sum(r.get('retained_actions',0) for r in records),
        certified_deleted=sum(r.get('deleted_certified_absent',0) for r in records),reordered_batches=sum(r.get('reordered_batches',0) for r in records),
        evidence_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    (OUT/'dominance_audit.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k!='source_hashes'},indent=2))

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('action',choices=['identity','dominance']);ap.add_argument('--workers',type=int,default=6)
    a=ap.parse_args();identity() if a.action=='identity' else dominance(a.workers)
