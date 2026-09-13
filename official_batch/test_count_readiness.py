import unittest
from unittest.mock import patch

import run_official_batch as batch
from official_batch.test_batch import state


class CountReadinessTests(unittest.TestCase):
    def test_wait_for_counts_after_ended_badge(self):
        ready = state(problem=4, omni=6, directional=4)
        early = dict(Rows=ready['Rows'][:3])
        with patch.object(batch, 'ui', side_effect=[early, ready]) as ui, patch.object(batch.time, 'sleep') as sleep:
            self.assertEqual(batch.completed_state(4, 'ABCD-EFGH-IJKL-MNOP'), ready)
            self.assertEqual(ui.call_count, 2)
            sleep.assert_called_once_with(0.25)

    def test_changed_case_is_rejected_immediately(self):
        with patch.object(batch, 'ui', return_value=state()) as ui:
            with self.assertRaisesRegex(RuntimeError, '案例与本局不一致'):
                batch.completed_state(3, 'ZZZZ-EFGH-IJKL-MNOP')
            self.assertEqual(ui.call_count, 1)

    def test_partial_or_inconsistent_counts_time_out(self):
        for page in (dict(Rows=state()['Rows'][:3]), state(total=11)):
            with patch.object(batch, 'ui', return_value=page), patch.object(batch.time, 'monotonic', side_effect=[0,21]):
                with self.assertRaisesRegex(RuntimeError, '完整的官方结束页'):
                    batch.completed_state(3, 'ABCD-EFGH-IJKL-MNOP')
