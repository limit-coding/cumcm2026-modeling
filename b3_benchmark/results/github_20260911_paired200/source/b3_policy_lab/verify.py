"""Integration checks for every recipe and both transports (official endpoint mocked)."""
from dataclasses import asdict
import argparse
import json
from pathlib import Path
import tempfile
import threading
from unittest import mock

from . import ROOT, B3
from .catalog import entries
from .run import execute, save
from controller import Config
from jammer_sim.analysis import read_jsonl, summarize_events, verify_evaluation
from jammer_sim.engine import Session
from jammer_sim.scenario import generate
from jammer_sim.server import make_server


def signature(path):
    events=read_jsonl(path/'events.jsonl')
    return [dict(path=r['path'], request={k:v for k,v in r['request'].items() if k not in ('robot_id','request_id','arena_id')})
            for r in events if r['kind']=='request'], [
        {k:v for k,v in r['response'].items() if k not in ('real_timestamp_ms','remaining_real_duration_s')}
        for r in events if r['kind']=='response']


def main():
    dest=ROOT/'第三问Policy体验/验证'
    dest.mkdir(exist_ok=True)
    parser=argparse.ArgumentParser()
    parser.add_argument('--policies', nargs='+')
    parser.add_argument('--output', type=Path, help='Save new check evidence without replacing earlier reports')
    args=parser.parse_args()
    rows=[]
    policies=entries()
    aliases={alias: row for row in policies for alias in row['aliases']}
    for filename in ('ranking.json','ranking_advanced.json','ranking_final.json'):
        for row in json.loads((B3/'results'/filename).read_text(encoding='utf-8')):
            assert aliases[f'output/B题第三问/results/{filename}#{row["name"]}']['config']==asdict(Config(**row['config']))
    assert len(policies)==len({row['id'] for row in policies})
    for entry in policies:
        stem=f"{entry['number']:02d}_{entry['id']}"
        for platform,suffix in [('Mac','.command'),('Windows','.cmd')]:
            path=ROOT/'第三问Policy体验'/platform/(stem+suffix)
            assert '--policy '+entry['id'] in path.read_text(encoding='utf-8')
    if args.policies:
        unknown=set(args.policies)-{p['id'] for p in policies}
        if unknown: parser.error('Unknown policies: '+str(unknown))
        policies=[p for p in policies if p['id'] in args.policies]
    with tempfile.TemporaryDirectory(prefix='b3_policy_verify_') as temp:
        temp=Path(temp)
        scenario=generate(seed=42)
        for entry in policies:
            local_out=temp/entry['id']/'local'
            local=execute(entry,local_out,scenario=scenario,progress=False)
            assert local['passed'], (entry['id'],local['stop_reason'])
            session=Session(scenario,robot_id='test-team')
            server=make_server(session,port=0)
            thread=threading.Thread(target=server.serve_forever,daemon=True)
            thread.start()
            try:
                official_out=temp/entry['id']/'official_mock'
                official=execute(entry,official_out,base_url=f'http://127.0.0.1:{server.server_port}',robot_id='test-team',progress=False)
            finally:
                server.shutdown(); thread.join(); server.server_close()
            assert official['passed'], (entry['id'],official['stop_reason'])
            assert official['official_total'] is None and official['clearance_rate'] is None
            assert not (official_out/'truth.jsonl').exists()
            assert not (official_out/'scenario.json').exists()
            assert signature(local_out)==signature(official_out), entry['id']
            public=summarize_events(read_jsonl(official_out/'events.jsonl'))
            assert verify_evaluation(public,session.evaluation())['matches_truth_accounting']
            assert session.evaluation()['cleared_fraction']==1
            rows.append(dict(policy=entry['id'],local_passed=local['passed'],official_mock_passed=official['passed'],
                             equivalent_actions_and_observations=True,cleared_count=local['cleared_count'],
                             average_time_s=local['average_time_s'],failed_clear_count=local['public_metrics']['failed_clear_count']))
            # Keep compact proof for replay QA without committing all raw smoke runs.
            if entry['id'] in ('frozen','pdf_deferred_gain','grid_baseline'):
                import shutil
                shutil.copyfile(local_out/'replay.html',dest/(entry['id']+'_replay.html'))
            print(f"{len(rows)}/{len(policies)} {entry['id']} local + official_mock OK",flush=True)
        first=policies[0]
        with mock.patch('jammer_sim.client.HttpTransport.post', side_effect=OSError('injected disconnected endpoint')):
            failure=execute(first,temp/'network_failure',base_url='http://127.0.0.1:1',progress=False)
        assert not failure['passed'] and failure['cleared_count']==0 and failure['average_time_s'] is None
        assert (temp/'network_failure/error.txt').exists()
        try:
            execute(first,temp/'network_failure',scenario=scenario,progress=False)
        except FileExistsError:
            pass
        else:
            raise AssertionError('Existing run must never be overwritten')
    save(args.output or dest/('checks_additional.json' if args.policies else 'checks.json'),dict(scope='integration_smoke_not_benchmark',seed=42,layout='uniform',error_model='smooth',
         policies=rows,historical_aliases_checked=29,network_failure_logging=True,no_overwrite=True,
         official_mode_tested='mock_http_only_not_native_windows_or_official_app'))
    print('All integration checks passed. Windows .cmd requires native verification by the user.')


if __name__=='__main__':
    main()
