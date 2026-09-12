"""Resumable, paired count suites; policy code and recipes are frozen."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import replace, asdict
from datetime import datetime, timezone
import fcntl
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import random
import signal
import time
import traceback
from shapely.geometry import Point, Polygon
from . import ROOT, HERE
from .backend import (V2, B4, recipes, policy_class, decode_case, generate,
                      DirectionalV2, Robot, LocalTransport, HttpTransport,
                      Config, engine, summarize_events, verify_evaluation, make_server)

def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()).hexdigest()

def atomic_json(path, value):
    path = Path(path)
    temp = path.with_name(path.name + f'.tmp.{os.getpid()}')
    temp.write_text(json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(',', ':'))+'\n')
    temp.replace(path)

def fingerprint():
    paths = [HERE/n for n in ('__init__.py','backend.py','benchmark.py','pre_registration.json')]
    paths += list((V2/'jammer_sim').glob('*.py'))
    paths += list((ROOT/'b4_optimization_lab/snapshot').rglob('*.py'))
    paths += [B4/'results/selected_config.json', ROOT/'b4_optimization_lab/prototype.py',
              ROOT/'b4_optimization_lab/policy_collection/candidate_inventory.json',
              ROOT/'output/B题第四问/server3090/code/validate_server4.py']
    return {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(paths)}

def make_case(seed, layout, error, beam, count):
    full = generate(seed=seed, count=16, layout=layout, error_model=error)
    rng = random.Random(seed+190571)
    directed = set(rng.sample([t.channel for t in full.targets], 8))
    directions = {}
    for t in full.targets:
        a = math.atan2(t.y,t.x)
        directions[t.channel] = (a if beam=='outward' else a+math.pi if beam=='inward'
                                else a+math.pi/2 if beam=='tangent' else rng.uniform(0,2*math.pi)) if t.channel in directed else None
    order = list(full.targets)
    random.Random(seed+802119).shuffle(order)
    selected = {t.channel for t in order[:count]}
    scenario = replace(full, targets=tuple(t for t in full.targets if t.channel in selected))
    directions = {ch:a for ch,a in directions.items() if ch in selected}
    return dict(scenario=scenario.to_dict(), directions=directions, count=count, beam=beam)

def cases(count, seed_start):
    spec = json.loads((HERE/'pre_registration.json').read_text())
    return {f'{seed_start+i}_{l}_{e}_{b}':make_case(seed_start+i,l,e,b,count)
            for i,(l,b) in enumerate((l,b) for l in spec['layouts'] for b in spec['beams'])
            for e in spec['error_models']}

class HardTimeout(BaseException):
    pass

def timed_out(signum, frame):
    raise HardTimeout('Original real time limit plus cleanup allowance exceeded')

def normalized_actions(actions):
    return [dict(path=a['path'],request={k:v for k,v in a['request'].items() if k in ('position','channel')},
                 response={k:v for k,v in a['response'].items() if k not in ('real_timestamp_ms','remaining_real_duration_s')}) for a in actions]

def run_one(suite, recipe, case_name, backend='local'):
    suite=Path(suite)
    out=suite/'runs'/recipe['id']/case_name
    out.mkdir(parents=True,exist_ok=True)
    if (out/'summary.json').exists():
        raise FileExistsError(f'Cannot overwrite completed episode: {out}')
    raw=(suite/'cases'/(case_name+'.json')).read_bytes()
    data=json.loads(raw);scenario,directions=decode_case(data)
    events,truth,decisions,inclusion=[],[],[],[]
    session=DirectionalV2(scenario,directions,audit=truth.append)
    server=thread=None
    if backend=='http':
        import threading
        server=make_server(session,port=0)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        transport=HttpTransport(f'http://127.0.0.1:{server.server_address[1]}')
    else:
        transport=LocalTransport(session.dispatch)
    robot=Robot(transport,log=events.append,prefix='q4-benchmark')
    # This evaluator-only check records geometry after updates; it cannot alter choices.
    def audit_inclusion(ch):
        if ch in policy.known:
            target=next(t for t in scenario.targets if t.channel==ch)
            inclusion.append(Polygon(policy.known[ch]).distance(Point(target.x,target.y)))
    class Checked(policy_class(recipe)):
        def measure(self,ch,q):
            result=super().measure(ch,q)
            audit_inclusion(ch)
            return result
    def log(event):
        decisions.append(event)
        if event.get('event')=='local':audit_inclusion(event['channel'])
    policy=Checked(lambda path,fields:robot.action(path,**fields),Config(**recipe['config']),log)
    started=time.monotonic();error=None
    result={'complete':False,'stop_reason':'not_started'}
    previous=signal.signal(signal.SIGALRM,timed_out)
    signal.setitimer(signal.ITIMER_REAL,engine.Limits().real_s+30)
    try:
        result=policy.run()
    except (Exception,HardTimeout) as exc:
        error=traceback.format_exc()
        result={'complete':False,'stop_reason':f'{type(exc).__name__}: {exc}'}
        session.abort()
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
        signal.signal(signal.SIGALRM,previous)
        wall=time.monotonic()-started
        if server:
            server.shutdown();thread.join();server.server_close()
    evaluation=session.evaluation()
    public=summarize_events(events)
    verification=verify_evaluation(public,evaluation)
    violation=max(inclusion,default=0.)
    passed=bool(result.get('complete') and evaluation['cleared_fraction']==1 and public['clean_exit']
                and public['integrity_ok'] and verification['matches_truth_accounting'] and violation<=1e-6)
    clears=[a['response']['virtual_time_s'] for a in truth if a['path']=='/clear' and a['response'].get('clear_result')=='success']
    row=dict(policy=recipe['id'],number=recipe['number'],case=case_name,seed=scenario.seed,
             count=data['count'],layout=scenario.layout,error_model=scenario.error_model,beam=data['beam'],
             directed_count=sum(a is not None for a in directions.values()),backend='v2_directional_'+backend,
             source='user_v2_synthetic_not_official',scenario_sha256=hashlib.sha256(raw).hexdigest(),recipe_sha256=digest(recipe),
             passed=passed,complete=bool(result.get('complete')),stop_reason=result.get('stop_reason'),error=error,
             total_targets=evaluation['total_targets'],cleared_count=evaluation['cleared_count'],clearance_rate=evaluation['cleared_fraction'],
             average_time_s=evaluation['average_clear_time_s'],virtual_time_s=evaluation['virtual_time_s'],
             move_m=evaluation['movement_distance_m'],measure_count=public['measurement_count'],
             switch_count=public['cost_seconds']['switch'],failed_clear_count=public['failed_clear_count'],
             cost_seconds=public['cost_seconds'],clean_exit=public['clean_exit'],integrity_ok=public['integrity_ok'],verification=verification,
             max_inclusion_violation_m=violation,inclusion_checks=len(inclusion),policy_wall_s=wall,
             last_clear_time_s=clears[-1] if passed else None,
             post_last_clear_s=evaluation['virtual_time_s']-clears[-1] if passed else None,
             scan_count=result.get('scan_count'),optimization_errors=result.get('optimization_errors'),
             trace_sha256=digest(normalized_actions(truth)))
    for k in ('certificate_mutations','pruned_search_points','relocated_search_points','pair_reorders','share_skips'):
        row[k]=result.get(k,[] if k=='certificate_mutations' else 0)
    temp=out/f'trace.json.gz.tmp.{os.getpid()}'
    with gzip.open(temp,'wt',encoding='utf-8',compresslevel=1) as f:
        json.dump(dict(events=events,truth=truth,decisions=decisions,policy_result=result,evaluation=evaluation),f,ensure_ascii=False,allow_nan=False,separators=(',',':'))
    dest=out/'trace.json.gz';temp.replace(dest)
    row['trace_file_sha256']=hashlib.sha256(dest.read_bytes()).hexdigest()
    atomic_json(out/'summary.json',row)
    return row

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--suite',type=Path,required=True)
    p.add_argument('--count',type=int,choices=range(10,17),required=True)
    p.add_argument('--workers',type=int,default=12)
    p.add_argument('--seed-start',type=int,default=760000)
    p.add_argument('--case-limit',type=int)
    p.add_argument('--policies',nargs='+')
    p.add_argument('--backend',choices=['local','http'],default='local')
    a=p.parse_args();suite=a.suite;suite.mkdir(parents=True,exist_ok=True)
    lock=(suite/'.lock').open('w');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    rs=recipes()
    if a.policies:
        assert set(a.policies)<=set(r['id'] for r in rs)
        rs=[r for r in rs if r['id'] in a.policies]
    data=cases(a.count,a.seed_start)
    if a.case_limit:data=dict(list(data.items())[:a.case_limit])
    spec=dict(count=a.count,seed_start=a.seed_start,case_limit=a.case_limit,backend=a.backend,recipes=rs,
              runtime_sha256=fingerprint(),limits=asdict(engine.Limits()))
    manifest_path=suite/'manifest.json'
    if manifest_path.exists():
        assert json.loads(manifest_path.read_text())['spec']==spec,'Resume specification changed'
    else:
        import numpy,scipy,shapely
        atomic_json(manifest_path,dict(spec=spec,created_at=datetime.now(timezone.utc).isoformat(),host=platform.node(),
                    python=platform.python_version(),versions={m.__name__:m.__version__ for m in (numpy,scipy,shapely)},
                    engine_file=engine.__file__,directional_layer=str(ROOT/'output/B题第四问/server3090/code/validate_server4.py')))
        for rel in spec['runtime_sha256']:
            dest=suite/'source'/rel;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/rel).read_bytes())
    (suite/'cases').mkdir(exist_ok=True)
    for name,case in data.items():
        path=suite/'cases'/(name+'.json')
        if path.exists():assert json.loads(path.read_text())==json.loads(json.dumps(case))
        else:atomic_json(path,case)
    hashes={name:hashlib.sha256((suite/'cases'/(name+'.json')).read_bytes()).hexdigest() for name in data}
    atomic_json(suite/'case_manifest.json',hashes)
    completed={};work=[]
    for name in data:
        for r in rs:
            dest=suite/'runs'/r['id']/name/'summary.json'
            if not dest.exists():work.append((str(suite),r,name,a.backend));continue
            row=json.loads(dest.read_text())
            assert row['scenario_sha256']==hashes[name] and row['recipe_sha256']==digest(r)
            assert hashlib.sha256((dest.parent/'trace.json.gz').read_bytes()).hexdigest()==row['trace_file_sha256']
            completed[(r['id'],name)]=row
    total=len(data)*len(rs);start=time.monotonic()
    def progress():
        atomic_json(suite/'progress.json',dict(count=a.count,completed=len(completed),total=total,
            failed=sum(not r['passed'] for r in completed.values()),elapsed_this_launch_s=time.monotonic()-start,
            workers=a.workers,updated_at=datetime.now(timezone.utc).isoformat()))
    progress()
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        futures=[pool.submit(run_one,*job) for job in work]
        for future in as_completed(futures):
            row=future.result();completed[(row['policy'],row['case'])]=row
            if not row['passed']:print('POLICY_FAILURE',row['policy'],row['case'],row['stop_reason'],flush=True)
            if len(completed)%100==0 or len(completed)==total:
                progress();print(f'N={a.count} {len(completed)}/{total} elapsed={time.monotonic()-start:.1f}s',flush=True)
    assert fingerprint()==spec['runtime_sha256'],'Runtime changed during suite'
    atomic_json(suite/'rows.json',list(completed.values()));progress()
    print('SUITE_COMPLETE',str(suite),flush=True)

if __name__=='__main__':main()
