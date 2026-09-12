"""Read-only audit of a finished four-policy official batch."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'output/B题第三问/simulator'))
from jammer_sim.analysis import read_jsonl, summarize_events


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    args = parser.parse_args()
    folder = args.folder.resolve()
    plan = json.loads((folder/'plan.json').read_text(encoding='utf-8'))
    results = json.loads((folder/'results.json').read_text(encoding='utf-8'))
    assert results['status']=='completed', results['status']
    expected = Counter(policy for _, _, policy in plan['schedule'])
    observed = Counter(row['policy'] for row in results['runs'])
    assert expected == observed, (expected, observed)
    assert len({r['case_code'] for r in results['runs']}) == len(results['runs'])
    for name, digest in plan['code_sha256'].items():
        assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest() == digest, name
    checked = []
    for row in results['runs']:
        out = folder/row['directory']
        events = read_jsonl(out/'events.jsonl')
        metrics = summarize_events(events)
        metadata = json.loads((out/'run.json').read_text(encoding='utf-8'))
        summary = json.loads((out/'summary.json').read_text(encoding='utf-8'))
        ui = json.loads((out/'official_ui.json').read_text(encoding='utf-8'))
        texts = [r['Name'] for r in ui['Rows'] if r['Type']=='ControlType.Text']
        assert f"问题{row['problem']} 演练 测试" in texts and '测试已结束' in texts
        assert row['case_code'] in texts
        offset = texts.index('本次演练测试干扰源数量')
        counts = [int(s) for s in texts[offset+1:offset+9] if s.isdigit()]
        assert counts == [row['official_total'], row['omnidirectional'], row['directional']]
        assert metrics['cleared_count'] == row['official_total'] == summary['cleared_count']
        assert metrics['virtual_time_s'] == row['virtual_time_s'] == summary['virtual_time_s']
        assert abs(row['average_time_s'] - metrics['virtual_time_s']/metrics['cleared_count'])<1e-8
        assert metrics['integrity_ok'] and metrics['clean_exit'] and row['passed']
        assert row['program_exit_code']==0
        assert metadata['policy']==summary['policy']==row['policy']
        if row['problem']==3:
            assert summary['policy_result']['release_variant']=='compact_near'
        else:
            assert metadata['config']==plan['q4_configs'][row['policy']]
            if row['policy']=='q4_combo':
                assert summary['research_variant']=='q4_combo'
        responses = [r['response'] for r in events if r['kind']=='response' and r['response'].get('accepted')]
        assert responses[-1]['virtual_time_s']==row['virtual_time_s']
        assert (out/'official_result.png').stat().st_size>0
        assert row.get('encrypted_log'), 'Missing original official log'
        assert hashlib.sha256((out/row['encrypted_log']).read_bytes()).hexdigest()==row['encrypted_log_sha256']
        checked.append(dict(index=row['index'], policy=row['policy'], official_total=row['official_total'],
                            actions=metrics['accepted_actions'], passed=True))
    print(json.dumps(dict(passed=True, runs=len(checked), policies=dict(observed),
                         unique_cases=True, source_unchanged=True,
                         official_totals_and_response_timing_verified=True,
                         original_logs_and_screenshots_verified=True,
                         accepted_actions=sum(r['actions'] for r in checked)), ensure_ascii=False, indent=2))


if __name__=='__main__':
    main()
