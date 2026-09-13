import io
import json
import queue
import unittest
from unittest.mock import Mock, patch

from official_batch.ui_bridge import UIBridge
import run_official_batch as batch


class BridgeTests(unittest.TestCase):
    def bridge(self, response):
        bridge = UIBridge()
        bridge.process = Mock(stdin=io.StringIO())
        bridge.process.poll.return_value = None
        bridge.responses = queue.Queue()
        if response is not None:
            bridge.responses.put(json.dumps(response))
        self.addCleanup(lambda: setattr(bridge, 'process', None))
        return bridge

    def test_remote_error_does_not_repeat_action(self):
        bridge = self.bridge({'error': '当前不是演练选择页'})
        with self.assertRaisesRegex(RuntimeError, '当前不是演练选择页'):
            bridge.call('start', 3)
        self.assertEqual(len(bridge.process.stdin.getvalue().splitlines()), 1)

    def test_timeout_closes_connection_without_replaying(self):
        bridge = self.bridge(None)
        process = bridge.process
        with patch.object(bridge, 'close') as close:
            with self.assertRaisesRegex(RuntimeError, '重新检查状态'):
                bridge.call('start', 4, timeout=0)
            close.assert_called_once()
        self.assertEqual(len(process.stdin.getvalue().splitlines()), 1)

    def test_success_reuses_process(self):
        bridge = self.bridge({'state': {'Rows': []}})
        with patch.object(bridge, '_start') as start:
            self.assertEqual(bridge.call('inspect', 3), {'Rows': []})
            start.assert_not_called()

    def test_prepared_menu_still_rejects_wrong_team_or_formal(self):
        for menu in ({'Rows': []}, {'Rows': [dict(Name='开始问题3正式测试',
                                                    Type='ControlType.Button', Enabled=True)]}):
            with patch.object(batch, 'ui') as ui:
                with self.assertRaises(RuntimeError):
                    batch.start(3, 'test-team', set(), prepared_state=menu)
                ui.assert_not_called()
