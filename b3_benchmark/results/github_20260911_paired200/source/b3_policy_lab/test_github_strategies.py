"""Ensure upstream adapters preserve the engine and restore mutable geometry."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from .catalog import entries, get, build
from .github_strategies import imports
from b3_benchmark.benchmark import run_one
from b3_benchmark.audit import audit_one
from jammer_sim.scenario import generate
import jammer_sim.engine
import controller


class AdapterTests(unittest.TestCase):
    def test_existing_recipes_unchanged(self):
        old = json.loads(subprocess.check_output(['git', 'show', 'c12b1b10:b3_policy_lab/catalog.json']))
        self.assertEqual(entries()[:43], old)
        self.assertEqual(len(entries()), 72)

    def test_density_restores_geometry_and_engine_after_failure(self):
        original = controller.stations, controller.sectors, controller.flexible_route
        engine = jammer_sim.engine
        with imports():
            import density
        policy = build(get('github_free8'), None, None)
        with patch.object(density.Instrumented, 'run', side_effect=RuntimeError('injected')):
            with self.assertRaisesRegex(RuntimeError, 'injected'):
                policy.run()
        self.assertEqual((controller.stations, controller.sectors, controller.flexible_route), original)
        self.assertIs(jammer_sim.engine, engine)
        self.assertIn('simulator_v2', engine.__file__)

    def test_failed_construction_is_saved_and_auditable(self):
        with tempfile.TemporaryDirectory() as td:
            suite=Path(td); (suite/'cases').mkdir()
            generate(seed=811899).save(suite/'cases/case.json')
            with patch('b3_benchmark.benchmark.build', side_effect=RuntimeError('bad adapter')):
                row=run_one(suite,get('github_guarded_all'),'case')
            self.assertFalse(row['passed'])
            self.assertIn('bad adapter',row['error'])
            self.assertTrue(audit_one((str(suite),row))['ok'])


if __name__ == '__main__':
    unittest.main()
