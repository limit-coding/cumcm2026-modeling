"""Archive completed failed records transactionally; keep all raw evidence files."""
import argparse
from contextlib import closing
from datetime import datetime
import json
from pathlib import Path
import sqlite3

ROOT=Path(__file__).resolve().parents[1]
DEFAULT=ROOT/'output/官方八策略持续测试'


def archive(source, apply=False):
    source=Path(source)
    stamp=datetime.now().astimezone().isoformat(timespec='seconds')
    with closing(sqlite3.connect(source/'observations.sqlite3', timeout=30)) as db:
        with db:
            db.execute('BEGIN IMMEDIATE')
            eligible=[]
            for index,version,payload in db.execute('SELECT id,version,data FROM runs ORDER BY id'):
                row=json.loads(payload)
                if row.get('finished') and row.get('passed') is False:
                    eligible.append((index,version,payload))
            if not apply:
                return {'eligible_ids':[r[0] for r in eligible]}
            db.execute('CREATE TABLE IF NOT EXISTS archived_runs(id INTEGER PRIMARY KEY,version TEXT NOT NULL,data TEXT NOT NULL,archived_at TEXT NOT NULL,reason TEXT NOT NULL)')
            for index,version,payload in eligible:
                db.execute('INSERT INTO archived_runs VALUES(?,?,?,?,?)',
                           (index,version,payload,stamp,'user_requested_remove_failed_from_dashboard'))
                db.execute('DELETE FROM runs WHERE id=?',(index,))
        ids=[r[0] for r in db.execute('SELECT id FROM archived_runs ORDER BY id')]
    summary={'archived_failed_runs':len(ids),'archived_ids':ids,'updated':stamp,
             'note':'已归档的异常记录不计入当前榜单；原始记录与日志保留。'}
    path=source/'archive_summary.json'
    temporary=path.with_suffix('.json.tmp')
    temporary.write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    temporary.replace(path)
    return {'archived_now':[r[0] for r in eligible],**summary}


def known_cases(db, active_rows):
    cases={r['case_code'] for r in active_rows if r.get('case_code')}
    if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='archived_runs'").fetchone():
        cases.update(row['case_code'] for (payload,) in db.execute('SELECT data FROM archived_runs')
                     if (row:=json.loads(payload)).get('case_code'))
    return cases


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,default=DEFAULT)
    parser.add_argument('--apply',action='store_true')
    args=parser.parse_args()
    print(json.dumps(archive(args.source,args.apply),ensure_ascii=False,indent=2))
