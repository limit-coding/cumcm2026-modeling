"""Read-only audit of completed observations while continuous practice runs."""
import hashlib
import json
from pathlib import Path
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import run_official_batch as batch
from b3_policy_lab import B3
from jammer_sim.analysis import read_jsonl,summarize_events


def main():
    folder = ROOT/'output/官方八策略持续测试'
    db=sqlite3.connect(f'file:{(folder/"observations.sqlite3").as_posix()}?mode=ro',uri=True)
    rows=[json.loads(r[0]) for r in db.execute('SELECT data FROM runs ORDER BY id')]
    passed=[r for r in rows if r.get('passed')]
    seen=set()
    for row in passed:
        assert row['case_code'] not in seen, 'duplicate official case'
        seen.add(row['case_code'])
        out=folder/row['directory']
        public=summarize_events(read_jsonl(out/'events.jsonl'))
        summary=json.loads((out/'summary.json').read_text(encoding='utf-8'))
        state=json.loads((out/'official_ui.json').read_text(encoding='utf-8'))
        total,omni,directional=batch.end_counts(state,row['question'],row['case_code'])
        assert total==row['official_total']==public['cleared_count']==summary['cleared_count']
        assert omni==row['omnidirectional'] and directional==row['directional']
        assert public['integrity_ok'] and public['clean_exit'] and summary['complete']
        assert abs(public['virtual_time_s']/total-row['average_time_s'])<1e-8
        assert public['virtual_time_s']==row['virtual_time_s']==summary['virtual_time_s']
        assert row['program_exit_code']==0
        assert (out/'official_result.png').stat().st_size>0
        assert row.get('encrypted_log'), 'official original log missing'
        assert hashlib.sha256((out/row['encrypted_log']).read_bytes()).hexdigest()==row['encrypted_log_sha256']
    versions={r['version'] for r in rows}
    files=0
    for version in versions:
        target=folder/'versions'/version
        manifest=json.loads((target/'manifest.json').read_text(encoding='utf-8'))
        for name,digest in manifest['files'].items():
            assert hashlib.sha256((target/'source'/name).read_bytes()).hexdigest()==digest,name
            files+=1
    print(json.dumps(dict(passed=True,verified_runs=len(passed),unique_cases=len(seen),
                         candidates=sorted({r['key'] for r in passed}),verified_source_files=files,
                         original_logs_screenshots_counts_and_timing=True),ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
