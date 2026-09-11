"""Tests for refusing incorrect session evidence and incomplete result states."""
import unittest
from run_official_batch import end_counts, session_case, button


def state(problem=3, status='测试已结束', total=10, omni=10, directional=0):
    texts = [f'问题{problem} 演练 测试', status, 'ABCD-EFGH-IJKL-MNOP',
             '本次演练测试干扰源数量', '共', str(total), '个， 全向', str(omni),
             '个， 定向', str(directional), '个', '行为日志已保存']
    return {'Rows': [dict(Name=x, Type='ControlType.Text', Enabled=True) for x in texts]}


class EvidenceTests(unittest.TestCase):
    def test_end_counts_both_problems(self):
        self.assertEqual(end_counts(state(), 3, 'ABCD-EFGH-IJKL-MNOP'), [10, 10, 0])
        self.assertEqual(end_counts(state(4, omni=6, directional=4), 4, 'ABCD-EFGH-IJKL-MNOP'), [10, 6, 4])

    def test_reject_wrong_problem_and_case(self):
        for problem, case in [(4, 'ABCD-EFGH-IJKL-MNOP'), (3, 'ZZZZ-EFGH-IJKL-MNOP')]:
            with self.assertRaises(RuntimeError):
                end_counts(state(), problem, case)

    def test_reject_formal_and_unfinished(self):
        formal = state()
        formal['Rows'][0]['Name'] = '问题3 正式 测试'
        for value in [formal, state(status='等待机器狗进入')]:
            with self.assertRaises(RuntimeError):
                end_counts(value, 3, 'ABCD-EFGH-IJKL-MNOP')

    def test_reject_inconsistent_counts(self):
        for value in [state(total=11), state(omni=9, directional=1), state(total=0, omni=0)]:
            with self.assertRaises(RuntimeError):
                end_counts(value, 3, 'ABCD-EFGH-IJKL-MNOP')

    def test_reject_multiple_cases(self):
        value = state()
        value['Rows'].append(dict(Name='ZZZZ-EFGH-IJKL-MNOP', Type='ControlType.Text'))
        with self.assertRaises(RuntimeError):
            session_case(value, 3, '测试已结束')

    def test_disabled_or_text_is_not_button(self):
        value = state()
        self.assertFalse(button(value, '测试已结束'))
        value['Rows'].append(dict(Name='开始问题3演练测试', Type='ControlType.Button', Enabled=False))
        self.assertFalse(button(value, '开始问题3演练测试'))


if __name__ == '__main__':
    unittest.main()
