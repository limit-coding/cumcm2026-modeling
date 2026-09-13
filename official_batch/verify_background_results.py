"""Audit recent background practice and export only anonymous aggregate evidence."""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from official_batch.measure_throughput import measure
import run_official_batch as batch
from b3_policy_lab import B3
from jammer_sim.analysis import read_jsonl, summarize_events


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--since', required=True, type=int)
    args = parser.parse_args()
    folder = ROOT/'output/官方八策略持续测试'
    with closing(sqlite3.connect((folder/'observations.sqlite3').as_uri()+'?mode=ro', uri=True)) as db:
        rows = [json.loads(r[0]) for r in db.execute('SELECT data FROM runs WHERE id>=? ORDER BY id', (args.since,))]
    rows = [r for r in rows if r.get('finished')]
    seen = set()
    for row in rows:
        assert row['passed'], f"Run {row['index']} did not pass"
        assert row['case_code'] not in seen
        seen.add(row['case_code'])
        out = folder/row['directory']
        public = summarize_events(read_jsonl(out/'events.jsonl'))
        summary = json.loads((out/'summary.json').read_text(encoding='utf-8'))
        state = json.loads((out/'official_ui.json').read_text(encoding='utf-8'))
        total, omni, directional = batch.end_counts(state, row['question'], row['case_code'])
        assert total == row['official_total'] == public['cleared_count'] == summary['cleared_count']
        assert public['integrity_ok'] and public['clean_exit'] and summary['complete']
        assert abs(public['virtual_time_s']/total-row['average_time_s']) < 1e-8
        assert row['program_time_s'] == summary['program_time_s']
        assert row['program_exit_code'] == 0
        assert (out/'official_result.png').stat().st_size > 1000
        assert hashlib.sha256((out/row['encrypted_log']).read_bytes()).hexdigest() == row['encrypted_log_sha256']
    payload = dict(throughput=measure(rows), audited=len(rows),
                   official_counts_and_logs_verified=True,
                   foreground_monitor=json.loads((ROOT/'tmp/background_check/isolated_focus.json').read_text()),
                   actual_desktop=json.loads((folder/'desktop_verified.json').read_text())['actual_desktop'])
    (ROOT/'official_batch/BACKGROUND_VALIDATION.json').write_text(json.dumps(payload, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(dict(audited=len(rows), last=rows[-1]['index'] if rows else None,
                         policies=len(set(r['key'] for r in rows)), actual_desktop=payload['actual_desktop'])))


if __name__ == '__main__':
    main()
