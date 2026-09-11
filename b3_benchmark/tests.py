"""Failure eligibility, paired identity, resume checks, and transport equivalence."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

from .benchmark import run_one, read_completed
from .report import summarize
from .audit import audit_one
from b3_policy_lab.catalog import entries
from jammer_sim.scenario import generate


class IntegrationTests(unittest.TestCase):
    def test_transports_accounting_and_resume(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);(root/'cases').mkdir()
            name='sample';generate(seed=731000,count=16).save(root/'cases'/f'{name}.json')
            recipes=entries()
            first=deepcopy(recipes[0]);second=deepcopy(first);second['id']='test_http'
            a=run_one(root,first,name)
            b=run_one(root,second,name,'http')
            self.assertTrue(a['passed'] and b['passed'])
            self.assertEqual(a['trace_sha256'],b['trace_sha256'])
            self.assertTrue(audit_one((str(root),a))['ok'])
            self.assertEqual(len(read_completed(root,[first],[name],{name:a['scenario_sha256']})),1)
            with self.assertRaises(FileExistsError):run_one(root,first,name)
            trace=root/'runs'/first['id']/name/'trace.json.gz'
            trace.write_bytes(b'corruption')
            with self.assertRaises(AssertionError):read_completed(root,[first],[name],{name:a['scenario_sha256']})
            self.assertFalse(audit_one((str(root),a))['ok'])
            rows=[]
            for seed in [1,2]:
                for i in [1,2]:
                    x=deepcopy(a);x.update(seed=seed,case=f'{seed}_{i}',policy='frozen',average_time_s=100.)
                    y=deepcopy(x);y.update(policy='candidate',average_time_s=90.)
                    rows.extend([x,y])
            recipes=[dict(id='frozen',number=1,title='baseline',kind='controller'),dict(id='candidate',number=2,title='candidate',kind='controller')]
            good=summarize(rows,recipes,4)
            self.assertEqual(good['winners']['mean'],'candidate')
            p=good['policies'][0]
            self.assertAlmostEqual(p['vs_frozen']['improvement_pct'],10)
            self.assertEqual(p['vs_frozen']['wins'],4)
            self.assertEqual(good['seed_clusters'],2)
            bad=deepcopy(rows);bad[1].update(passed=False,cleared_count=0,average_time_s=None)
            self.assertEqual(summarize(bad,recipes,4)['winners']['mean'],'frozen')
            wrong=deepcopy(rows);wrong[1]['scenario_sha256']='wrong'
            with self.assertRaises(AssertionError):summarize(wrong,recipes,4)
            with self.assertRaises(AssertionError):summarize(rows[:-1],recipes,4)


if __name__=='__main__':unittest.main()
