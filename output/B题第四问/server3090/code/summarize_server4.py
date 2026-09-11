from pathlib import Path
import json,statistics
ROOT=Path(__file__).resolve().parents[1]
B4=ROOT.parent
remote=ROOT/'validation'
summary=json.loads((remote/'summary.json').read_text())
old=json.loads((B4/'results/validation.json').read_text())
comparisons={}
for i,name in enumerate(('selected','ring_baseline','mesh_baseline')):
    new=json.loads((remote/(name+'.json')).read_text());reference=old[i*400:(i+1)*400]
    delta=[n['virtual_time_s']-o['virtual_time_s'] for n,o in zip(new,reference)]
    changed=[dict(seed=n['seed'],layout=n['layout'],error_model=n['error_model'],delta_s=d) for n,d in zip(new,delta) if abs(d)>1e-6]
    comparisons[name]=dict(exact_time_cases=sum(abs(d)<=1e-6 for d in delta),changed_cases=len(changed),max_abs_delta_s=max(map(abs,delta)),by_error={e:sum(r['error_model']==e for r in changed) for e in ('zero','constant_positive','constant_negative','hashed','smooth')},changed=changed)
bench={}
for key,folder in [('local','local_benchmark'),('server','benchmark')]:
    rows=json.loads((ROOT/folder/'benchmark.json').read_text())
    bench[key]={str(w):dict(median_wall_s=statistics.median(r['wall_s'] for r in rows if r['workers']==w),runs=[r['wall_s'] for r in rows if r['workers']==w]) for w in (1,4,8)}
local=json.loads((ROOT/'local_smoke/rows.json').read_text())
new=json.loads((remote/'selected.json').read_text())[:20]
bench['cross_host_20_case_max_delta_s']=max(abs(a['virtual_time_s']-b['virtual_time_s']) for a,b in zip(local,new))
bench['server_best_workers']=min((1,4,8),key=lambda w:bench['server'][str(w)]['median_wall_s'])
bench['local_best_workers']=min((1,4,8),key=lambda w:bench['local'][str(w)]['median_wall_s'])
result=dict(source='synthetic_not_official',summary=summary,comparison= comparisons,benchmark=bench,improvement_vs_ring=1-summary['selected']['mean_average_s']/summary['ring_baseline']['mean_average_s'])
if (ROOT/'backend_equivalence.json').exists():result['same_runtime_backend_equivalence_cases']=len(json.loads((ROOT/'backend_equivalence.json').read_text()))
(ROOT/'analysis.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
print(json.dumps({k:v for k,v in result.items() if k!='comparison'},indent=2))
