import unittest
from types import SimpleNamespace
from unittest.mock import patch
import run_eight_official_forever as runner


class ReadinessTests(unittest.TestCase):
    def test_ready_practice_menu(self):
        menu = {'Rows': [{'Type':'ControlType.Button', 'Name':'开始问题4演练测试', 'Enabled':True}]}
        with patch.object(runner, 'ensure_ready', return_value=menu), patch.object(runner.batch, 'prepare_menu', return_value=menu):
            self.assertIs(runner.ensure_startable(SimpleNamespace(), 4), menu)

    def test_missing_or_disabled_menu_waits(self):
        for rows in ([], [{'Type':'ControlType.Button', 'Name':'开始问题4演练测试', 'Enabled':False}],
                     [{'Type':'ControlType.Button', 'Name':'问题4正式测试', 'Enabled':True}]):
            menu = {'Rows':rows}
            with patch.object(runner, 'ensure_ready', return_value=menu), patch.object(runner.batch, 'prepare_menu', return_value=menu), patch.object(runner.time, 'monotonic', side_effect=[0, 13]):
                with self.assertRaisesRegex(RuntimeError, '不新增成绩记录'):
                    runner.ensure_startable(SimpleNamespace(), 4)

    def test_delayed_return_waits_without_reinvoking_button(self):
        ended = {'Rows': [{'Type':'ControlType.Text', 'Name':'测试已结束', 'Enabled':True}]}
        ready = {'Rows': [{'Type':'ControlType.Button', 'Name':'开始问题4演练测试', 'Enabled':True}]}
        with patch.object(runner, 'ensure_ready', return_value=ended), \
             patch.object(runner.batch, 'prepare_menu', return_value=ended) as prepare, \
             patch.object(runner.batch, 'ui', side_effect=[ended, ready]) as inspect, \
             patch.object(runner.time, 'sleep') as sleep:
            self.assertIs(runner.ensure_startable(SimpleNamespace(), 4), ready)
            self.assertEqual(prepare.call_count, 1)
            self.assertEqual(inspect.call_count, 2)
            self.assertEqual(sleep.call_count, 2)

    def test_connection_error_propagates(self):
        with patch.object(runner, 'ensure_ready', side_effect=RuntimeError('offline')):
            with self.assertRaisesRegex(RuntimeError, 'offline'):
                runner.ensure_startable(SimpleNamespace(), 4)


if __name__ == '__main__':
    unittest.main()
