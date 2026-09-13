from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from official_batch.background_excel import BackgroundExcel


class BackgroundExcelTests(unittest.TestCase):
    def test_export_never_overlaps_or_waits_in_request(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'official_batch').mkdir()
            (root/'official_batch/export_eight_xlsx.mjs').touch()
            exporter = BackgroundExcel(root, root)
            process = Mock(returncode=0)
            process.poll.return_value = None
            with patch('official_batch.background_excel.subprocess.Popen', return_value=process) as popen:
                exporter.request()
                exporter.request()
                self.assertEqual(popen.call_count, 1)
                process.wait.assert_not_called()
                process.poll.return_value = 0
                exporter.finish()
                self.assertIsNone(exporter.process)

    def test_launch_failure_can_retry_without_leaking_writer(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'official_batch').mkdir()
            (root/'official_batch/export_eight_xlsx.mjs').touch()
            exporter = BackgroundExcel(root, root)
            with patch('official_batch.background_excel.subprocess.Popen', side_effect=OSError('unavailable')):
                exporter.request()
                self.assertIsNone(exporter.process)
                self.assertIsNone(exporter.log)
