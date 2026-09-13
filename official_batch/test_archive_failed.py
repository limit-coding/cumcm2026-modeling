from contextlib import closing
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from official_batch.archive_failed import archive, known_cases


class ArchiveTests(unittest.TestCase):
    def test_archive_retains_original_failure_and_leaves_passed_and_running(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            rows=[dict(index=1,passed=True,finished='done',case_code='passed'),
                  dict(index=2,passed=False,finished='done',case_code='failed'),
                  dict(index=3,passed=False,case_code='running')]
            with closing(sqlite3.connect(folder/'observations.sqlite3')) as db:
                with db:
                    db.execute('CREATE TABLE runs(id INTEGER PRIMARY KEY AUTOINCREMENT,version TEXT,data TEXT)')
                    db.executemany('INSERT INTO runs VALUES(?,?,?)',[(r['index'],'v1',json.dumps(r)) for r in rows])
            self.assertEqual(archive(folder)['eligible_ids'],[2])
            self.assertEqual(archive(folder,True)['archived_now'],[2])
            with closing(sqlite3.connect(folder/'observations.sqlite3')) as db:
                self.assertEqual([r[0] for r in db.execute('SELECT id FROM runs')],[1,3])
                self.assertEqual(json.loads(db.execute('SELECT data FROM archived_runs').fetchone()[0]),rows[1])
                self.assertEqual(known_cases(db,[rows[0],rows[2]]),{'passed','failed','running'})
            self.assertEqual(archive(folder,True)['archived_now'],[])
            self.assertEqual(json.loads((folder/'archive_summary.json').read_text(encoding='utf-8'))['archived_failed_runs'],1)


if __name__=='__main__': unittest.main()
