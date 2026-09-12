"""Analyze the locked paired holdout without modifying the selected policy."""
import gzip
import json
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent


def main():
    suite = HERE/'holdout'
    rows = json.loads((suite/'rows.json').read_text())
    base = {r['case']:r for r in rows if r['policy']=='guarded_all'}
    new = {r['case']:r for r in rows if r['policy']=='near'}
    assert len(base)==len(new)==400 and set(base)==set(new)
    cases = sorted(base)
    a = np.array([base[c]['average_time_s'] for c in cases])
    b = np.array([new[c]['average_time_s'] for c in cases])
    rng = np.random.default_rng(20260912)
    indices = rng.integers(0,len(cases),(10000,len(cases)))
    gain = (a[indices].mean(axis=1)-b[indices].mean(axis=1))/a[indices].mean(axis=1)*100
    changes = (a-b)/a*100
    traces = {}
    for v in ('guarded_all','near'):
        phases, legs, radii, accepts = [],[],[],[]
        for c in cases:
            data = json.loads(gzip.decompress((suite/'runs'/v/c/'trace.json.gz').read_bytes()))
            policy = data['policy_result']
            phases.append(policy['phase_move_m']['scan'])
            accepts.append(policy.get('compact_accepts',0))
            points = {tuple(e['point']) for e in data['decisions'] if e.get('event')=='fusion_scan_plan'}
            previous = np.zeros(2)
            for action in data['truth']:
                pos = action['request'].get('position')
                if pos is not None:
                    q = np.array([pos['x'],pos['y']]) if isinstance(pos,dict) else np.asarray(pos)
                    if tuple(q) in points and np.linalg.norm(q-previous)>1e-6:
                        legs.append(float(np.linalg.norm(q-previous)))
                        radii.append(float(np.linalg.norm(q)))
                    previous=q
        traces[v]=dict(mean_scan_travel_m=float(np.mean(phases)),
                       scan_leg_mean_m=float(np.mean(legs)),scan_leg_p95_m=float(np.quantile(legs,.95)),
                       scan_radius_mean_m=float(np.mean(radii)),compact_accepts=sum(accepts))
    worst = int(np.argmin(changes)); best = int(np.argmax(changes))
    report = dict(cases=len(cases),baseline_mean_s=float(a.mean()),candidate_mean_s=float(b.mean()),
                  saving_percent=float((a.mean()-b.mean())/a.mean()*100),
                  paired_bootstrap_95_percent=np.quantile(gain,[.025,.975]).tolist(),
                  wins=int(np.sum(a-b>1e-6)),ties=int(np.sum(np.abs(a-b)<=1e-6)),losses=int(np.sum(a-b < -1e-6)),
                  worst=dict(case=cases[worst],saving_percent=float(changes[worst]),baseline_s=float(a[worst]),candidate_s=float(b[worst])),
                  best=dict(case=cases[best],saving_percent=float(changes[best]),baseline_s=float(a[best]),candidate_s=float(b[best])),
                  passed=sum(r['passed'] for r in rows),runs=len(rows),
                  failed_clears=sum(r['failed_clear_count'] for r in rows),traces=traces,
                  strata={})
    for key in ('layout','error_model'):
        report['strata'][key]={}
        for value in sorted({r[key] for r in rows}):
            ix=[i for i,c in enumerate(cases) if base[c][key]==value]
            report['strata'][key][value]=dict(cases=len(ix),saving_percent=float((a[ix].mean()-b[ix].mean())/a[ix].mean()*100))
    (suite/'analysis.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(report,ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
