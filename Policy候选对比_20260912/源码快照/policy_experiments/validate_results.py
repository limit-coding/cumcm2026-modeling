"""Evaluator-only trace and paired-equivalence auditing."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import numpy as np
from shapely.geometry import Polygon, Point
from . import HERE
from .runner import save
from jammer_sim.analysis import read_jsonl
from jammer_sim.scenario import Scenario


def validate_suite(out):
    out=Path(out)
    rows=json.loads((out/'rows.json').read_text())
    errors=[]; certificates=0; actions=0
    pairs={}
    for row in rows:
        case=row['case']; policy=row['policy']; run=out/policy/case
        context=policy+'/'+case
        pairs.setdefault(case,[]).append(row)
        scenario=Scenario.load(out/'cases'/(case+'.json'))
        truth={t.channel:t for t in scenario.targets}
        trace=read_jsonl(run/'truth.jsonl')
        decisions=read_jsonl(run/'decisions.jsonl')
        actions+=len(trace)
        if not row['verification']['matches_truth_accounting']:
            errors.append(context+': accounting mismatch')
        for k,v in row['cost_seconds'].items():
            if not math.isclose(sum(s[k] for s in row['stage_cost_seconds'].values()),v,abs_tol=1e-7):
                errors.append(context+': stage sum mismatch '+k)
        if policy.startswith('pdf_'):
            ready={}
            for d in decisions:
                if d['event']=='ready':
                    ch=d['channel']; p=np.array(d['polygon']); q=np.array(d['point'])
                    if ch in ready: errors.append(context+': duplicate ready')
                    ready[ch]=d
                    if float(np.max(np.linalg.norm(p-q,axis=1)))>19.800001:
                        errors.append(context+': invalid full-region certificate')
                    t=truth.get(ch)
                    if t is None or not Polygon(p).buffer(1e-6).covers(Point(t.x,t.y)):
                        errors.append(context+': true target outside ready region')
                    certificates+=1
            for a in trace:
                path=a['path'];ch=a['request'].get('channel');resp=a['response']
                if path=='/clear':
                    if ch not in ready or ready[ch]['virtual_time_s']>resp['virtual_time_s']:
                        errors.append(context+': clear before ready')
            if policy.startswith('pdf_deferred_'):
                paths=[a['path'] for a in trace]
                if '/clear' in paths and '/measure' in paths[paths.index('/clear'):]:
                    errors.append(context+': measurement after deferred batch started')
                batches=[d for d in decisions if d['event']=='batch_route']
                clears=[a for a in trace if a['path']=='/clear']
                if clears and (len(batches)!=1 or batches[0]['channels']!=[a['request']['channel'] for a in clears]):
                    errors.append(context+': batch order mismatch')
                if batches and not math.isclose(batches[0]['length_m'],sum(a['movement_distance_m'] for a in clears),abs_tol=1e-6):
                    errors.append(context+': batch length mismatch')
    expected={r['policy'] for r in rows}
    for case,rs in pairs.items():
        if len(rs)!=len(expected) or {r['policy'] for r in rs}!=expected or len({r['scenario_sha256'] for r in rs})!=1:
            errors.append(case+': unpaired/duplicate/missing scenario')
    result=dict(passed=not errors,errors=errors,runs=len(rows),cases=len(pairs),policies=len(expected),
                ready_certificates_checked=certificates,actions_checked=actions,
                all_runs_successful=all(r['passed'] for r in rows))
    save(out/'trace_validation.json',result)
    return result


def equivalent(left,right):
    a=json.loads(Path(left).read_text());b=json.loads(Path(right).read_text())
    keys=['trace_sha256','scenario_sha256','passed','cleared_count','virtual_time_s','average_time_s',
          'move_m','measure_count','switch_count','clear_success_count','clear_failure_count','cost_seconds']
    mismatches=[k for k in keys if a[k]!=b[k]]
    return dict(passed=not mismatches,mismatches=mismatches,fields=keys,
                left=str(left),right=str(right),trace_sha256=a['trace_sha256'])


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('suite',type=Path)
    args=p.parse_args()
    result=validate_suite(args.suite)
    print(json.dumps(result,indent=2))
    raise SystemExit(0 if result['passed'] else 1)
