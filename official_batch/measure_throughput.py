"""Read-only throughput measurement, including failures and between-case waits."""
import argparse
from collections import Counter
from datetime import datetime
import json
from pathlib import Path
import sqlite3
import statistics

ROOT = Path(__file__).resolve().parents[1]


def measure(rows):
    rows = [r for r in rows if r.get('finished')]
    if not rows:
        return dict(completed=0)
    stamp = lambda row, field: datetime.fromisoformat(row[field]).timestamp()
    gaps = [stamp(b, 'started')-stamp(a, 'finished') for a, b in zip(rows, rows[1:])]
    elapsed = stamp(rows[-1], 'finished')-stamp(rows[0], 'started')
    def stats(values):
        return dict(mean=statistics.mean(values), median=statistics.median(values),
                    minimum=min(values), maximum=max(values)) if values else None
    return dict(completed=len(rows), passed=sum(r['passed'] for r in rows),
                first=rows[0]['index'], last=rows[-1]['index'], elapsed_s=elapsed,
                observed_per_hour=len(rows)*3600/elapsed if elapsed else None,
                policy_counts=dict(Counter(r['key'] for r in rows)), gap_s=stats(gaps),
                run_s=stats([r['wall_time_s'] for r in rows]),
                phases={k:stats([r['timings'][k] for r in rows if k in r.get('timings', {})])
                        for k in ('menu_s', 'open_s', 'worker_s', 'verify_s', 'report_s')})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--since', type=int, required=True)
    parser.add_argument('--through', type=int)
    args = parser.parse_args()
    source = ROOT/'output/官方八策略持续测试/observations.sqlite3'
    with sqlite3.connect(source.as_uri()+'?mode=ro', uri=True) as db:
        rows = [json.loads(r[0]) for r in db.execute('SELECT data FROM runs WHERE id>=? ORDER BY id', (args.since,))]
    if args.through is not None:
        rows = [r for r in rows if r['index'] <= args.through]
    print(json.dumps(measure(rows), ensure_ascii=False, indent=2))
