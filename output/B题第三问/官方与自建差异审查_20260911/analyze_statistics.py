import json, statistics, math
from collections import defaultdict
from pathlib import Path
ROOT = next(p for p in Path(__file__).resolve().parents if (p/'b3_policy_lab/catalog.json').is_file())
rows=json.loads((ROOT/'output/B题第三问/官方与自建差异审查_20260911/evidence/official_rows.json').read_text(encoding='utf-8'))
bench=json.loads((ROOT/'b3_benchmark/results/github_20260911_paired200/rows.json').read_text(encoding='utf-8'))
policies=['frozen','active_b_cost','github_guarded_all']
bench=[r for r in bench if r['policy'] in policies]
result={}
for key in ['layout','error_model','total_targets']:
    groups={}
    for value in sorted({r[key] for r in bench}):
        subset=[r for r in bench if r[key]==value]
        means={p:statistics.mean(r['average_time_s'] for r in subset if r['policy']==p) for p in policies}
        groups[value]=means
    result[key]=groups
    print(key,json.dumps(groups,ensure_ascii=False))
latest=[r for r in rows if r['policy'] in policies and r['first_ms']>=1789134600000]
result['recent_official']={}
for p in policies:
    rr=[r for r in latest if r['policy']==p]
    stats=dict(n=len(rr), counts=[r['cleared'] for r in rr], mean=statistics.mean(r['average'] for r in rr),
        total_time_mean=statistics.mean(r['virtual'] for r in rr), move_time_mean=statistics.mean(r['cost']['move'] for r in rr))
    result['recent_official'][p]=stats
    print(p,json.dumps(stats))
diameters=[]
for row in rows:
    events=[json.loads(l) for l in (ROOT/row['path']/'events.jsonl').read_text(encoding='utf-8').splitlines()]
    req={e['request']['request_id']:e['request'] for e in events if e['kind']=='request'}
    points=[]
    for e in events:
        if e['kind']=='response' and e['response'].get('clear_result')=='success':
            q=req[e['request_id']]['position'];points.append((q['x'],q['y']))
    diameter=max(math.dist(a,b) for a in points for b in points)
    diameters.append(dict(path=row['path'],clear_position_diameter_m=diameter,target_diameter_lower_bound_m=diameter-40))
result['diameters']=diameters
result['accounting']=dict(runs=len(rows), passed=sum(r['passed_accounting'] for r in rows),
    exact_final_times=sum(r['virtual']==r['official_virtual'] for r in rows))
print('ACCOUNTING',result['accounting'])
print('DIAMETER_RANGE',min(r['target_diameter_lower_bound_m'] for r in diameters),max(r['target_diameter_lower_bound_m'] for r in diameters))
(ROOT/'output/B题第三问/官方与自建差异审查_20260911/evidence/statistics.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
