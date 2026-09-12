"""Re-account and replay every accepted action; rebuild coverage mutations."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import gzip
import hashlib
import itertools
import json
from pathlib import Path
import numpy as np
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union
from .benchmark import atomic_json, digest, normalized_actions
from .backend import DirectionalV2, decode_case, summarize_events, verify_evaluation
from geometry4 import ring_plan, DOMAIN

def full_cover(points):
    points=list(points)
    disks=[Point(*q).buffer(999.8,quad_segs=64) for q in points]
    parts=[]
    for i,j,k in itertools.combinations(range(len(points)),3):
        if any(np.linalg.norm(points[a]-points[b])>1999.5 for a,b in ((i,j),(i,k),(j,k))):continue
        part=Polygon([points[i],points[j],points[k]])
        if part.area<1e-6:continue
        part=part.intersection(disks[i]).intersection(disks[j]).intersection(disks[k])
        if not part.is_empty:parts.append(part)
    return unary_union(parts)

def audit_one(job):
    suite,row=job;suite=Path(suite)
    try:
        path=suite/'runs'/row['policy']/row['case']/'trace.json.gz'
        raw=path.read_bytes()
        assert hashlib.sha256(raw).hexdigest()==row['trace_file_sha256'],'trace checksum'
        data=json.loads(gzip.decompress(raw))
        public=summarize_events(data['events'])
        verification=verify_evaluation(public,data['evaluation'])
        assert verification==row['verification'] and verification['matches_truth_accounting'],'accounting mismatch'
        assert public['virtual_time_s']==row['virtual_time_s'] and public['failed_clear_count']==row['failed_clear_count']
        raw_case=(suite/'cases'/(row['case']+'.json')).read_bytes()
        assert hashlib.sha256(raw_case).hexdigest()==row['scenario_sha256'],'scenario checksum'
        normalized=normalized_actions(data['truth'])
        assert digest(normalized)==row['trace_sha256'],'action signature'
        scenario,directions=decode_case(json.loads(raw_case))
        replay=DirectionalV2(scenario,directions)
        for i,action in enumerate(data['truth']):
            status,response=replay.dispatch(action['path'],json.dumps(action['request']).encode())
            assert status==200,f'replay rejected action {i}'
            observed={k:v for k,v in response.items() if k not in ('real_timestamp_ms','remaining_real_duration_s')}
            assert observed==normalized[i]['response'],f'replay mismatch action {i}'
        expected=data['evaluation'];actual=replay.evaluation()
        for k in ('cleared_count','cleared_channels','virtual_time_s','movement_distance_m','cost_seconds','accepted_actions'):
            assert actual[k]==expected[k],f'replay metric {k}'
        derived=bool(data['policy_result'].get('complete') and expected['cleared_fraction']==1 and public['clean_exit']
                     and public['integrity_ok'] and verification['matches_truth_accounting'] and row['max_inclusion_violation_m']<=1e-6)
        assert row['passed']==derived,'eligibility mismatch'
        mutations=row['certificate_mutations'];checks=0
        if mutations:
            cfg=data['policy_result']['config']
            pts=ring_plan(cfg['inner_n'],cfg['outer_n'],cfg['inner_radius'],cfg['outer_radius'],cfg['rotation'])[0]
            points={i:q.copy() for i,q in enumerate(pts)}
            for m in mutations:
                if m['point'] is None:points.pop(m['key'])
                else:points[m['key']]=np.asarray(m['point'])
                assert full_cover(points.values()).covers(DOMAIN),'coverage mutation failed independent reconstruction'
                checks+=1
        return dict(policy=row['policy'],case=row['case'],ok=True,actions=len(data['truth']),coverage_checks=checks)
    except Exception as exc:
        return dict(policy=row['policy'],case=row['case'],ok=False,error=f'{type(exc).__name__}: {exc}')

def main():
    p=argparse.ArgumentParser();p.add_argument('suite',type=Path);p.add_argument('--workers',type=int,default=12);a=p.parse_args()
    rows=json.loads((a.suite/'rows.json').read_text())
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        results=list(pool.map(audit_one,((str(a.suite),r) for r in rows),chunksize=5))
    report=dict(runs=len(results),passed=sum(r['ok'] for r in results),actions_replayed=sum(r.get('actions',0) for r in results),
                coverage_mutations_rebuilt=sum(r.get('coverage_checks',0) for r in results),failures=[r for r in results if not r['ok']],
                by_policy={p:dict(runs=sum(r['policy']==p for r in results),passed=sum(r['policy']==p and r['ok'] for r in results)) for p in sorted({r['policy'] for r in results})})
    atomic_json(a.suite/'audit.json',report);print(json.dumps({k:v for k,v in report.items() if k!='by_policy'}),flush=True)
    return 0 if not report['failures'] else 1

if __name__=='__main__':raise SystemExit(main())
