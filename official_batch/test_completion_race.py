import sys
import unittest
from unittest.mock import patch

from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run_official_batch as batch


def state(case='AAAA-BBBB-CCCC-DDDD', dialog=True, problem=3, status='测试已结束'):
    rows = [dict(Name=name, Type='ControlType.Text', Enabled=True)
            for name in (f'问题{problem} 演练 测试', status, case)]
    if dialog:
        rows.append(dict(Name=f'问题{problem}演练测试完成', Type='ControlType.Window', Enabled=True))
    return dict(Rows=rows)


class CompletionRaceTests(unittest.TestCase):
    def test_confirmation_captures_same_followup_inspection(self):
        end = state(dialog=False)
        image = Path('result.png')
        with patch.object(batch, 'ui', side_effect=[{'ok': True}, end]) as ui:
            self.assertEqual(batch.dismiss_completion(state(), screenshot=image), end)
            self.assertEqual(ui.call_count, 2)
            self.assertEqual(ui.call_args_list[1].kwargs, {'screenshot': image})

    def test_normal_confirmation(self):
        end = state(dialog=False)
        with patch.object(batch, 'ui', side_effect=[{'ok': True}, end]) as ui:
            self.assertEqual(batch.dismiss_completion(state()), end)
            self.assertEqual(ui.call_args_list[0].args, ('confirm', 3))

    def test_disappeared_dialog_same_case(self):
        for problem in (3, 4):
            end = state(problem=problem, dialog=False)
            with patch.object(batch, 'ui', side_effect=[RuntimeError('dialog missing'), end]):
                self.assertEqual(batch.dismiss_completion(state(problem=problem)), end)

    def test_changed_case_is_rejected(self):
        with patch.object(batch, 'ui', side_effect=[RuntimeError('dialog missing'), state(case='EEEE-FFFF-GGGG-HHHH', dialog=False)]):
            with self.assertRaises(RuntimeError):
                batch.dismiss_completion(state())

    def test_persistent_dialog_failure_is_not_hidden(self):
        with patch.object(batch, 'ui', side_effect=[RuntimeError('invoke failed'), state()]):
            with self.assertRaisesRegex(RuntimeError, 'invoke failed'):
                batch.dismiss_completion(state())

    def test_running_session_is_rejected(self):
        with patch.object(batch, 'ui', side_effect=[RuntimeError('dialog missing'), state(dialog=False, status='等待机器狗进入')]):
            with self.assertRaises(RuntimeError):
                batch.dismiss_completion(state())


if __name__ == '__main__':
    unittest.main()
