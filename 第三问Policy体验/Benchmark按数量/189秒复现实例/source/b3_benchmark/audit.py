"""Verify every log and replay public actions through a fresh original Session."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import gzip
import hashlib
import json
from pathlib import Path
from .benchmark import atomic_json, digest
from jammer_sim.analysis import summarize_events, verify_evaluation
from jammer_sim.engine import Session
from jammer_sim.scenario import Scenario


def audit_one(job):
    suite, row=job;suite=Path(suite)
    path=suite/'runs'/row['policy']/row['case']/'trace.json.gz'
    try:
        raw=path.read_bytes()
        assert hashlib.sha256(raw).hexdigest()==row['trace_file_sha256'],'trace checksum'
        data=json.loads(gzip.decompress(raw))
        public=summarize_events(data['events'])
        verification=verify_evaluation(public,data['evaluation'])
        assert verification==row['verification'],'saved verification'
        assert verification['matches_truth_accounting'],'accounting mismatch'
        assert public['virtual_time_s']==row['virtual_time_s'],'total time mismatch'
        assert public['failed_clear_count']==row['failed_clear_count'],'failed clear cost mismatch'
        scenario_path=suite/'cases'/(row['case']+'.json')
        assert hashlib.sha256(scenario_path.read_bytes()).hexdigest()==row['scenario_sha256'],'scenario checksum'
        normalized=[{'path':x['path'],'request':{k:v for k,v in x['request'].items() if k in ('position','channel')},
                     'response':{k:v for k,v in x['response'].items() if k not in ('real_timestamp_ms','remaining_real_duration_s')}} for x in data['truth']]
        assert digest(normalized)==row['trace_sha256'],'trace signature'
        replay=Session(Scenario.load(scenario_path))
        # Replay accepted actions, not policy decisions; do not rerun slow planners.
        for i,action in enumerate(data['truth']):
            status,response=replay.dispatch(action['path'],json.dumps(action['request']).encode())
            assert status==200
            observed={k:v for k,v in response.items() if k not in ('real_timestamp_ms','remaining_real_duration_s')}
            assert observed==normalized[i]['response'],f'replay mismatch action {i}'
        expected=data['evaluation'];actual=replay.evaluation()
        for key in ('cleared_count','cleared_channels','virtual_time_s','movement_distance_m','cost_seconds','accepted_actions'):
            assert actual[key]==expected[key],f'replay evaluation {key}'
        derived_passed=bool(data['policy_result'].get('complete') and expected['cleared_fraction']==1 and
                            public['clean_exit'] and public['integrity_ok'] and verification['matches_truth_accounting'])
        assert row['passed']==derived_passed,'completion mismatch'
        return dict(policy=row['policy'],case=row['case'],ok=True,actions=len(data['truth']))
    except Exception as exc:
        return dict(policy=row['policy'],case=row['case'],ok=False,error=f'{type(exc).__name__}: {exc}')


def main():
    parser=argparse.ArgumentParser();parser.add_argument('suite',type=Path);parser.add_argument('--workers',type=int,default=24)
    args=parser.parse_args();rows=json.loads((args.suite/'rows.json').read_text())
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        results=list(pool.map(audit_one,((str(args.suite),r) for r in rows),chunksize=10))
    report=dict(runs=len(results),passed=sum(r['ok'] for r in results),
                actions_replayed=sum(r.get('actions',0) for r in results),failures=[r for r in results if not r['ok']])
    atomic_json(args.suite/'audit.json',report);print(json.dumps(report))
    return 0 if not report['failures'] else 1


if __name__=='__main__':raise SystemExit(main())
