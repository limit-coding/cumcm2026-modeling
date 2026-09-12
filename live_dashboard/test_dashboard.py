import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile
import io

from server import DEFAULT_SOURCE, Snapshot, excel_time, parse_workbook, read_sheets
from export_snapshot import export


class DashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        paths = [p for p in DEFAULT_SOURCE.glob('*.xlsx') if p.name in (
            '官方策略成绩.xlsx', '官方策略成绩_最新.xlsx')]
        cls.content = max(paths, key=lambda p: p.stat().st_mtime_ns).read_bytes()

    def test_live_workbook_reconciles(self):
        data = parse_workbook(self.content)
        self.assertGreaterEqual(len(data['overview']), 8)
        for item in data['overview']:
            runs = [r for r in data['runs'] if r['name'] == item['name'] and r['question'] == item['question']]
            passed = [r for r in runs if r['passed']]
            self.assertEqual(len(runs), item['attempts'])
            self.assertEqual(len(passed), item['passed'])
            if passed:
                self.assertAlmostEqual(sum(r['mean'] for r in passed)/len(passed), item['mean'], places=8)
                for r in passed:
                    self.assertAlmostEqual(r['total_seconds']/r['count'], r['mean'], places=8)
        self.assertGreater(data['hourly'], 0)

    def test_cache_survives_incomplete_export_and_prefers_newest(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp)
            primary = source/'官方策略成绩.xlsx'
            primary.write_bytes(self.content)
            snap = Snapshot(source)
            first = snap.get()
            primary.write_bytes(b'partial export')
            second = snap.get()
            self.assertEqual(first['runs'], second['runs'])
            self.assertIsNotNone(second['warning'])
            newest = source/'官方策略成绩_最新.xlsx'
            newest.write_bytes(self.content)
            third = snap.get()
            self.assertEqual(third['source'], newest.name)
            self.assertIsNone(third['warning'])
            self.assertEqual(primary.read_bytes(), b'partial export')
            self.assertEqual(newest.read_bytes(), self.content)

    def test_missing_file_is_not_reported_as_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                Snapshot(tmp).get()

    def test_inconsistent_summary_rejected(self):
        sheets = read_sheets(self.content)
        sheets['策略与数量汇总']['C8'] += 1
        with patch('server.read_sheets', return_value=sheets):
            with self.assertRaises(ValueError):
                parse_workbook(self.content)

    def test_excel_time_preserves_china_timezone(self):
        self.assertEqual(excel_time(46277.5), '2026-09-12T20:00:00+08:00')

    def test_offline_export_contains_matching_rows_and_no_private_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp)
            (source/'官方策略成绩.xlsx').write_bytes(self.content)
            output = source/'comparison.html'
            data = export(source, output)
            self.assertEqual(data, json.loads(output.with_suffix('.json').read_text(encoding='utf-8')))
            self.assertEqual(len(data['runs']), len(parse_workbook(self.content)['runs']))
            for row in data['runs']:
                self.assertFalse(set(row) & {'team', 'case_code', 'error', 'directory', 'robot_id'})
            html = output.read_text(encoding='utf-8')
            self.assertNotIn('src="/app.js"', html)
            self.assertNotIn('href="/style.css"', html)
            self.assertIn('globalThis.DASHBOARD_SNAPSHOT=', html)
            self.assertLess(html.index('id="trend"'), html.index('globalThis.DASHBOARD_SNAPSHOT='))
        self.assertTrue(excel_time(46277.15707175926).startswith('2026-09-12T11:46:11'))
        self.assertIsNone(excel_time(None))


if __name__ == '__main__':
    unittest.main()
