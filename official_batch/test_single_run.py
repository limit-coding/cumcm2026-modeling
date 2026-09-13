import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import run_official_single as single
from official_batch.single_support import session, guarded_send


def state(question=3, mode='formal', phase='等待机器狗进入', case='AAAA-BBBB-CCCC-DDDD', team='test-team'):
    word = '正式' if mode == 'formal' else '演练'
    return {'Rows':[{'Name':t,'Type':'ControlType.Text','Enabled':True}
                    for t in (f'问题{question} {word} 测试',phase,case,'队号 '+team)]}


class SingleRunTests(unittest.TestCase):
    def test_final_selection_does_not_depend_on_registry_order(self):
        entries = [dict(key='unrelated',question=3),
                   dict(key='q4_rl6_b447ed93',question=4),
                   dict(key='q3_learned_b447ed93',question=3)]
        self.assertEqual([c['key'] for c in single.selected_candidates(entries)],
                         ['q3_learned_b447ed93','q4_rl6_b447ed93'])
        with self.assertRaises(RuntimeError): single.selected_candidates(entries[:2])
        with self.assertRaises(RuntimeError): single.selected_candidates(entries+[entries[-1]])

    def test_question_launcher_selects_exact_policy_without_menu(self):
        for question, key in single.SELECTED_POLICIES.items():
            with patch('sys.argv',['run_official_single.py','--mode','formal','--question',str(question)]), \
                 patch.object(single,'execute',return_value=0) as execute, \
                 patch('builtins.input',side_effect=AssertionError('Fixed entry must not open a policy menu')):
                self.assertEqual(single.main(),0)
            self.assertEqual(execute.call_args.args[0]['key'],key)
            self.assertEqual(execute.call_args.args[1],'formal')
            self.assertFalse(execute.call_args.args[2])

    def test_check_selected_never_reads_ui_or_executes_policy(self):
        with patch('sys.argv',['run_official_single.py','--check-selected']), \
             patch.object(single,'spec_for',side_effect=lambda c:c), \
             patch.object(single.batch,'save'), \
             patch.object(single.subprocess,'run') as run, \
             patch.object(single.batch,'ui',side_effect=AssertionError('Preflight touched simulator')), \
             patch.object(single,'execute',side_effect=AssertionError('Preflight started policy')):
            self.assertEqual(single.main(),0)
        self.assertEqual(run.call_count,2)
        self.assertTrue(all(c.args[0][-1]=='--check' for c in run.call_args_list))

    def test_practice_waits_for_count_panel_without_repeating_actions(self):
        spec=dict(question=4,test_mode='practice',case='AAAA-BBBB-CCCC-DDDD',team='test-team')
        end=state(question=4,mode='practice',phase='测试已结束')
        with patch.object(single.batch,'ui',return_value=end) as ui, \
             patch.object(single.batch,'end_counts',side_effect=[ValueError('panel not rendered'),(12,10,2)]), \
             patch.object(single.time,'sleep'):
            self.assertEqual(single.wait_for_end(spec),end)
        self.assertEqual(ui.call_count,2)
        self.assertTrue(all(not c.args and not c.kwargs for c in ui.call_args_list))

    def test_exact_type_question_phase_and_identity(self):
        self.assertEqual(session(state(),3,'formal'),('AAAA-BBBB-CCCC-DDDD','test-team'))
        for current in [state(mode='practice'),state(question=4),state(phase='测试已结束')]:
            with self.assertRaises(RuntimeError): session(current,3,'formal')
        for expected in ({'case':'EEEE-FFFF-GGGG-HHHH'},{'team':'another-team'}):
            with self.assertRaises(RuntimeError): session(state(),3,'formal',**expected)

    def test_navigation_labels_do_not_count_as_session_heading(self):
        current=state()
        current['Rows'][0]['Name']='问题3正式测试'
        with self.assertRaises(RuntimeError): session(current,3,'formal')

    def test_worker_rechecks_before_enter_and_rejects_reentry(self):
        spec={'question':3,'test_mode':'formal','case':'AAAA-BBBB-CCCC-DDDD','team':'test-team'}
        robot=Mock()
        send=guarded_send(spec,robot)
        with patch('official_batch.single_support.batch.ui',return_value=state(mode='practice')):
            with self.assertRaises(RuntimeError): send('/enter',{})
        robot.action.assert_not_called()
        with patch('official_batch.single_support.batch.ui',return_value=state()): send('/enter',{})
        with self.assertRaises(RuntimeError): send('/enter',{})
        robot.action.assert_called_once_with('/enter')

    def test_duplicate_claim_does_not_overwrite_original(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            single.claim_case(folder,'formal',3,'AAAA-BBBB-CCCC-DDDD',{'policy':'first'})
            with self.assertRaises(RuntimeError):
                single.claim_case(folder,'formal',3,'AAAA-BBBB-CCCC-DDDD',{'policy':'second'})
            self.assertEqual(json.loads(next((folder/'claims').iterdir()).read_text())['policy'],'first')

    def test_formal_completion_does_not_claim_known_total_or_upload(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)
            summary=dict(policy='selected',source='official_windows_formal',complete=True,
                         public_metrics={'integrity_ok':True,'clean_exit':True},cleared_count=12,
                         virtual_time_s=2400,program_time_s=3)
            (out/'summary.json').write_text(json.dumps(summary))
            spec=dict(key='selected',version='v1',test_mode='formal',question=3,
                      case='AAAA-BBBB-CCCC-DDDD',team='test-team')
            with patch.object(single.batch,'end_counts',side_effect=AssertionError('Formal has no truth count')):
                result=single.finish_record(spec,out,state(phase='测试已结束'),0)
            self.assertTrue(result['program_completed'])
            self.assertIsNone(result['official_total'])
            self.assertIsNone(result['official_full_clear_verified'])
            self.assertNotEqual(result['upload_status'],'uploaded')


if __name__=='__main__': unittest.main()
