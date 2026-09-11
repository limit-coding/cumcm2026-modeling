"""Resume-safe, observation-only paired runs with original simulator limits."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import asdict
from datetime import datetime, timezone
import gzip
import hashlib
import json
import multiprocessing
import os
from pathlib import Path
import platform
import signal
import sys
import time
import traceback

from . import ROOT, B3
from b3_policy_lab.catalog import entries, build
from jammer_sim.analysis import summarize_events, verify_evaluation
from jammer_sim.client import Robot, LocalTransport, HttpTransport
from jammer_sim.engine import Session, Limits
from jammer_sim.scenario import Scenario, generate, LAYOUTS, ERROR_MODELS


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def atomic_json(path, data):
    path=Path(path)
    temp=path.with_name(path.name+f'.tmp.{os.getpid()}')
    temp.write_text(json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n',encoding='utf-8')
    temp.replace(path)


def source_files():
    from b3_policy_lab.github_strategies import source_files as github_sources
    paths=[]
    for folder in ('b3_benchmark','b3_policy_lab','policy_experiments','output/B题第三问/simulator_v2/jammer_sim'):
        paths.extend((ROOT/folder).glob('*.py'))
    paths += [ROOT/'b3_benchmark/pre_registration.json', ROOT/'b3_policy_lab/catalog.json', B3/'code/controller.py', B3/'code/geometry3.py',ROOT/'output/B题第一问/code/geometry.py']
    paths += github_sources()
    paths += list((ROOT/'output/B题第四问/code').glob('*.py'))
    return sorted(set(paths))


def fingerprint():
    return {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in source_files()}


class HardTimeout(BaseException):
    pass


def timeout_handler(signum, frame):
    raise HardTimeout('Worker exceeded original 1200-second policy limit plus 30-second cleanup allowance')


def run_one(suite, recipe, case_name, backend='local'):
    """No truth/case getter is supplied to the policy; only Robot's public actions."""
    suite=Path(suite)
    out=suite/'runs'/recipe['id']/case_name
    out.mkdir(parents=True,exist_ok=True)
    if (out/'summary.json').exists():
        raise FileExistsError('Completed run must not be overwritten: '+str(out))
    case_path=suite/'cases'/(case_name+'.json')
    case_bytes=case_path.read_bytes()
    scenario=Scenario.load(case_path)
    events,truth,decisions=[],[],[]
    session=Session(scenario,audit=truth.append)
    server=thread=None
    if backend=='http':
        import threading
        from jammer_sim.server import make_server
        server=make_server(session,port=0)
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        transport=HttpTransport(f'http://127.0.0.1:{server.server_port}')
    else:
        transport=LocalTransport(session.dispatch)
    robot=Robot(transport,log=events.append,prefix='benchmark')
    started=time.monotonic()
    result={'complete':False,'stop_reason':'not_started'}
    error=None
    old_signal=signal.signal(signal.SIGALRM,timeout_handler)
    signal.setitimer(signal.ITIMER_REAL,Limits().real_s+30)
    try:
        policy=build(recipe,robot,decisions.append)
        result=policy.run()
    except (Exception,HardTimeout) as exc:
        error=traceback.format_exc()
        result={'complete':False,'stop_reason':f'{type(exc).__name__}: {exc}'}
        session.abort()
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
        signal.signal(signal.SIGALRM,old_signal)
        policy_wall=time.monotonic()-started
        if server:
            server.shutdown();thread.join();server.server_close()
    evaluation=session.evaluation()
    public=summarize_events(events)
    verification=verify_evaluation(public,evaluation)
    passed=bool(result.get('complete') and evaluation['cleared_fraction']==1 and
                public['clean_exit'] and public['integrity_ok'] and verification['matches_truth_accounting'])
    # Grid baselines intentionally make failed clear attempts; count their costs.
    normalized=[{'path':x['path'],
                 'request':{k:v for k,v in x['request'].items() if k in ('position','channel')},
                 'response':{k:v for k,v in x['response'].items() if k not in ('real_timestamp_ms','remaining_real_duration_s')}} for x in truth]
    row=dict(policy=recipe['id'],number=recipe['number'],case=case_name,seed=scenario.seed,
             layout=scenario.layout,error_model=scenario.error_model,backend=backend,
             scenario_sha256=hashlib.sha256(case_bytes).hexdigest(),recipe_sha256=digest(recipe),
             passed=passed,complete=bool(result.get('complete')),stop_reason=result.get('stop_reason'),error=error,
             total_targets=evaluation['total_targets'],cleared_count=evaluation['cleared_count'],
             clearance_rate=evaluation['cleared_fraction'],average_time_s=evaluation['average_clear_time_s'],
             virtual_time_s=evaluation['virtual_time_s'],move_m=evaluation['movement_distance_m'],
             measure_count=public['measurement_count'],switch_count=public['cost_seconds']['switch'],
             failed_clear_count=public['failed_clear_count'],cost_seconds=public['cost_seconds'],
             clean_exit=public['clean_exit'],integrity_ok=public['integrity_ok'],verification=verification,
             policy_wall_s=policy_wall,trace_sha256=digest(normalized))
    logs=out/'trace.json.gz'
    temp=out/f'trace.json.gz.tmp.{os.getpid()}'
    with gzip.open(temp,'wt',encoding='utf-8',compresslevel=1) as f:
        json.dump(dict(events=events,truth=truth,decisions=decisions,policy_result=result,evaluation=evaluation),f,ensure_ascii=False,allow_nan=False,separators=(',',':'))
    temp.replace(logs)
    row['trace_file_sha256']=hashlib.sha256(logs.read_bytes()).hexdigest()
    row['worker_wall_s']=time.monotonic()-started
    # Commit marker comes last: a crash cannot mark an incomplete log as complete.
    atomic_json(out/'summary.json',row)
    return row


def read_completed(suite,recipes,case_names,case_hashes):
    completed={}
    valid={p['id']:digest(p) for p in recipes}
    for policy in valid:
        for case in case_names:
            path=suite/'runs'/policy/case/'summary.json'
            if not path.exists():continue
            row=json.loads(path.read_text(encoding='utf-8'))
            assert row['policy']==policy and row['case']==case
            assert row['scenario_sha256']==case_hashes[case] and row['recipe_sha256']==valid[policy]
            trace=path.parent/'trace.json.gz'
            assert trace.exists() and hashlib.sha256(trace.read_bytes()).hexdigest()==row['trace_file_sha256'],str(trace)
            completed[(policy,case)]=row
    return completed


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--suite',type=Path,required=True)
    parser.add_argument('--seed-start',type=int,default=731001)
    parser.add_argument('--seed-count',type=int,default=50)
    parser.add_argument('--layouts',nargs='+',choices=LAYOUTS,default=list(LAYOUTS))
    parser.add_argument('--errors',nargs='+',choices=ERROR_MODELS,default=list(ERROR_MODELS))
    parser.add_argument('--policies',nargs='+')
    parser.add_argument('--target-count',type=int)
    parser.add_argument('--workers',type=int,default=24)
    parser.add_argument('--backend',choices=['local','http'],default='local')
    args=parser.parse_args()
    if args.workers<1 or args.seed_count<1:parser.error('positive worker and seed counts required')
    recipes=entries()
    if args.policies:
        unknown=set(args.policies)-{r['id'] for r in recipes}
        if unknown:parser.error('unknown policies: '+str(unknown))
        recipes=[r for r in recipes if r['id'] in args.policies]
    # Canonical order is independent of command-line ordering.
    layouts=sorted(set(args.layouts)); errors=sorted(set(args.errors))
    suite=args.suite.resolve()
    suite.mkdir(parents=True,exist_ok=True)
    import fcntl
    lock=(suite/'run.lock').open('a')
    try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:raise RuntimeError('Another runner owns this suite')
    spec=dict(seed_start=args.seed_start,seed_count=args.seed_count,layouts=layouts,errors=errors,
              target_count=args.target_count,recipes=recipes,backend=args.backend,limits=asdict(Limits()),
              source_sha256=fingerprint())
    manifest=suite/'manifest.json'
    import numpy,scipy,shapely
    environment=dict(python=sys.version,platform=platform.platform(),hostname=platform.node(),
                     numpy=numpy.__version__,scipy=scipy.__version__,shapely=shapely.__version__,workers=args.workers,
                     thread_env={k:os.environ.get(k) for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS')})
    if manifest.exists():
        original=json.loads(manifest.read_text(encoding='utf-8'))
        assert original['spec']==spec,'Cannot resume with different policy/source/scenario specification'
        assert {k:v for k,v in original['environment'].items() if k!='workers'}=={k:v for k,v in environment.items() if k!='workers'},'Environment changed'
    else:
        atomic_json(manifest,dict(spec=spec,environment=environment,started_at=datetime.now(timezone.utc).isoformat(),
                                  source='synthetic_not_official',case_weighting='equal',incomplete_policies_ineligible=True))
        snap=suite/'source'
        for src in source_files():
            dest=snap/src.relative_to(ROOT);dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(src.read_bytes())
    cases=suite/'cases';cases.mkdir(exist_ok=True)
    case_names=[];case_hashes={}
    for seed in range(args.seed_start,args.seed_start+args.seed_count):
        for layout in layouts:
            for error in errors:
                name=f'{seed}_{layout}_{error}'
                scenario=generate(seed=seed,layout=layout,error_model=error,count=args.target_count)
                data=scenario.to_dict();path=cases/(name+'.json')
                if path.exists():assert json.loads(path.read_text(encoding='utf-8'))==data
                else:scenario.save(path)
                case_names.append(name);case_hashes[name]=hashlib.sha256(path.read_bytes()).hexdigest()
    completed=read_completed(suite,recipes,case_names,case_hashes)
    atomic_json(suite/'case_manifest.json',case_hashes)
    total=len(recipes)*len(case_names)
    # Start expensive policies early; keep deterministic case order and all jobs.
    order=sorted(recipes,key=lambda r:(r['kind']!='active',r['kind']!='experiment',r['number']))
    jobs=[(str(suite),r,c,args.backend) for c in case_names for r in order if (r['id'],c) not in completed]
    started=time.monotonic();done_before=len(completed);last_update=0
    print(json.dumps(dict(status='starting',total=total,completed=done_before,workers=args.workers,suite=str(suite))),flush=True)
    def checkpoint(status):
        elapsed=time.monotonic()-started
        counts={r['id']:sum(p==r['id'] for p,c in completed) for r in recipes}
        atomic_json(suite/'progress.json',dict(status=status,total=total,completed=len(completed),
          passed=sum(r['passed'] for r in completed.values()),failed=sum(not r['passed'] for r in completed.values()),
          completed_by_policy=counts,elapsed_this_launch_s=elapsed,workers=args.workers,
          updated_at=datetime.now(timezone.utc).isoformat(),jobs_this_launch=len(completed)-done_before))
    checkpoint('running')
    try:
        with ProcessPoolExecutor(max_workers=args.workers,mp_context=multiprocessing.get_context('spawn')) as pool:
            futures={pool.submit(run_one,*job):(job[1]['id'],job[2]) for job in jobs}
            for future in as_completed(futures):
                row=future.result()
                completed[(row['policy'],row['case'])]=row
                if not row['passed']:
                    print(json.dumps(dict(failed=futures[future],reason=row['stop_reason'])),flush=True)
                if len(completed)%100==0 or time.monotonic()-last_update>10:
                    checkpoint('running');last_update=time.monotonic()
                    print(json.dumps(dict(done=len(completed),total=total,elapsed_s=round(time.monotonic()-started,1),
                                          failed=sum(not x['passed'] for x in completed.values()))),flush=True)
    except BaseException:
        checkpoint('interrupted');raise
    rows=sorted(completed.values(),key=lambda r:(r['number'],r['case']))
    atomic_json(suite/'rows.json',rows)
    checkpoint('complete')
    print(json.dumps(dict(status='complete',total=total,elapsed_s=time.monotonic()-started)),flush=True)


if __name__=='__main__':
    main()
