"""Paired evaluator: a policy receives only an observation/action callback."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import asdict
import hashlib
import inspect
import json
from pathlib import Path
import platform
import sys
import threading
import time
import traceback

from . import ROOT, HERE, B3
from controller import Controller, Config
from jammer_sim.client import Robot, LocalTransport, HttpTransport, JsonlWriter
from jammer_sim.engine import Session, Limits
from jammer_sim.analysis import summarize_events, verify_evaluation, read_jsonl
from jammer_sim.scenario import Scenario, generate, LAYOUTS, ERROR_MODELS


def save(path, data):
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False)+'\n')


def run_one(scenario_path, policy_name, out, backend='local'):
    check_frozen()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=False)
    scenario = Scenario.load(scenario_path)
    config = json.loads((B3 / 'results/selected_config.json').read_text())
    writers = {k: JsonlWriter(out / (k+'.jsonl')) for k in ('events','decisions','truth','phases')}
    session = Session(scenario, audit=writers['truth'])
    server = thread = None
    if backend == 'http':
        from jammer_sim.server import make_server
        server = make_server(session, port=0)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        transport = HttpTransport(f'http://127.0.0.1:{server.server_port}')
    else:
        transport = LocalTransport(session.dispatch)
    robot = Robot(transport, log=writers['events'], prefix='paired')
    def io(path, fields):
        # Only public action metadata. Baseline code and its run loop stay intact.
        stage = getattr(policy, 'phase', None)
        if stage is None:
            names = set()
            frame = sys._getframe(1)
            while frame:
                names.add(frame.f_code.co_name)
                frame = frame.f_back
            stage = 'clear' if path == '/clear' else ('search' if 'scan' in names else 'localize')
        response = robot.action(path, **fields)
        writers['phases']({'action_index':robot.counter,'stage':stage,'path':path})
        return response
    if policy_name == 'frozen':
        policy = Controller(io, Config(**config), writers['decisions'])
    else:
        from .policies import build_policy
        policy = build_policy(policy_name, io, config, writers['decisions'])
    error = None
    start = time.monotonic()
    try:
        result = policy.run()
    except Exception:
        error = traceback.format_exc()
        session.abort()
        result = {'complete':False, 'stop_reason':error}
    finally:
        if server:
            server.shutdown(); thread.join(); server.server_close()
        for w in writers.values():
            w.close()
    evaluation = session.evaluation()
    public = summarize_events(read_jsonl(out/'events.jsonl'))
    verification = verify_evaluation(public, evaluation)
    passed = (result['complete'] and evaluation['cleared_fraction'] == 1 and
              public['clean_exit'] and public['integrity_ok'] and
              verification['matches_truth_accounting'] and public['failed_clear_count'] == 0)
    truth = read_jsonl(out/'truth.jsonl')
    phases = {x['action_index']:x['stage'] for x in read_jsonl(out/'phases.jsonl')}
    stage_costs = {k:dict(move=0.,measure=0.,switch=0.,optical=0.,laser=0.) for k in ('search','localize','clear')}
    discovery, latency, completion = {}, [], []
    normalized = []
    for action in truth:
        stage = phases.get(action['action_index'], 'search')
        for k,v in action['cost_us'].items():
            stage_costs[stage][k] += v/1e6
        path, req, resp = action['path'], action['request'], action['response']
        ch = req.get('channel')
        if path == '/measure' and resp.get('measure_result') in ('direction','near'):
            discovery.setdefault(ch, resp['virtual_time_s'])
        if path == '/clear' and resp.get('clear_result') == 'success':
            latency.append(resp['virtual_time_s']-discovery[ch])
            completion.append(resp['virtual_time_s'])
        normalized.append({'path':path,'fields':{k:v for k,v in req.items() if k in ('position','channel')},
                           'response':{k:v for k,v in resp.items() if k not in ('real_timestamp_ms','remaining_real_duration_s')}})
    signature = hashlib.sha256(json.dumps(normalized,sort_keys=True).encode()).hexdigest()
    row = dict(policy=policy_name, case=Path(scenario_path).stem, seed=scenario.seed,
               layout=scenario.layout,error_model=scenario.error_model,backend=backend,
               scenario_sha256=hashlib.sha256(Path(scenario_path).read_bytes()).hexdigest(),
               source='synthetic_not_official', passed=passed,error=error,
               total_targets=evaluation['total_targets'], cleared_count=evaluation['cleared_count'],
               clearance_rate=evaluation['cleared_fraction'],
               average_time_s=evaluation['average_clear_time_s'],
               virtual_time_s=evaluation['virtual_time_s'], move_m=evaluation['movement_distance_m'],
               measure_count=public['measurement_count'],switch_count=public['cost_seconds']['switch'],
               clear_success_count=public['cleared_count'],clear_failure_count=public['failed_clear_count'],
               discovery_to_clear_mean_s=sum(latency)/len(latency) if latency else None,
               target_discovery_to_clear_s=latency,target_completion_time_s=completion,
               cost_seconds=evaluation['cost_seconds'],stage_cost_seconds=stage_costs,
               trace_sha256=signature,policy_result=result,evaluation=evaluation,
               public_metrics=public,verification=verification,wall_s=time.monotonic()-start)
    save(out/'summary.json',row)
    return row


def check_frozen():
    manifest=json.loads((HERE/'audit/baseline_manifest.json').read_text())
    for rel,expected in manifest['dependencies'].items():
        if hashlib.sha256((ROOT/rel).read_bytes()).hexdigest()!=expected:
            raise RuntimeError('Frozen dependency changed: '+rel)
    return manifest


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--suite',required=True)
    p.add_argument('--seeds',type=int,nargs='+',default=[9001,9002])
    p.add_argument('--layouts',nargs='+',choices=LAYOUTS,default=list(LAYOUTS))
    p.add_argument('--errors',nargs='+',choices=ERROR_MODELS,default=list(ERROR_MODELS))
    p.add_argument('--policies',nargs='+',default=['frozen'])
    p.add_argument('--workers',type=int,default=2)
    p.add_argument('--backend',choices=['local','http'],default='local')
    args=p.parse_args()
    baseline_manifest=check_frozen()
    from .policies import REGISTRY
    if len(set(args.policies)) != len(args.policies) or any(name!='frozen' and name not in REGISTRY for name in args.policies):
        p.error('Policy names must be unique and registered')
    if args.workers<1:
        p.error('workers must be positive')
    if not args.suite.replace('_','').replace('-','').isalnum():
        p.error('suite must be a simple new directory name')
    out=HERE/'results'/args.suite
    out.mkdir(parents=True,exist_ok=False)
    cases=out/'cases'; cases.mkdir()
    jobs=[]
    for seed in args.seeds:
        for layout in args.layouts:
            for error in args.errors:
                case=cases/f'{seed}_{layout}_{error}.json'
                generate(seed=seed,layout=layout,error_model=error).save(case)
                for policy in args.policies:
                    jobs.append((str(case),policy,str(out/policy/case.stem),args.backend))
    provenance={str(f.relative_to(ROOT)):hashlib.sha256(f.read_bytes()).hexdigest()
                for f in sorted(HERE.glob('*.py'))}
    save(out/'manifest.json',dict(arguments=vars(args),jobs=len(jobs),python=sys.version,
         platform=platform.platform(),limits=asdict(Limits()),experiment_sha256=provenance,
         baseline_dependencies_sha256=baseline_manifest['dependencies'],
         baseline_commit=(HERE/'audit/commit.txt').read_text().strip(),
         config=json.loads((B3/'results/selected_config.json').read_text())))
    rows=[]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        futures={pool.submit(run_one,*job):job for job in jobs}
        for f in as_completed(futures):
            row=f.result(); rows.append(row)
            average = 'N/A' if row['average_time_s'] is None else f"{row['average_time_s']:.3f}"
            print(f"{len(rows)}/{len(jobs)} {row['policy']} {row['case']} passed={row['passed']} avg={average}",flush=True)
    rows.sort(key=lambda r:(r['case'],r['policy']))
    save(out/'rows.json',rows)
    if len(args.policies)>1:
        from .report import report
        report(out)


if __name__=='__main__':
    main()
