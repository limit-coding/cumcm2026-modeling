"""Meaningful contracts: frozen identity, public state and full-episode safety."""
import ast
from pathlib import Path
import tempfile
import unittest
from adaptive_learning.common import save, read
from adaptive_learning.evaluate import run_case as old_run_case
from adaptive_learning.policy_factory import DEFAULTS as OLD_DEFAULTS
from .evaluate import run_case
from .policy import parameters, DecisionPolicy
from .search import fitness


class DecisionContracts(unittest.TestCase):
    def test_parameter_bounds(self):
        for values in ({"local_future": float("nan")}, {"macro_guard": -1},
                       {"bundle_radius": True}, {"unknown": 1}):
            with self.assertRaises(ValueError):
                parameters(values)

    def test_policy_import_boundary(self):
        tree = ast.parse(Path(__file__).with_name("policy.py").read_text())
        imports = [n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)]
        self.assertFalse(any(s and ("jammer_sim" in s or "evaluate" in s or "scenario" in s) for s in imports))
        forbidden = {"evaluation", "targets", "scenario", "seed", "total_targets"}
        self.assertFalse(any(isinstance(n, ast.Attribute) and n.attr in forbidden for n in ast.walk(tree)))

    def test_frozen_identity_and_expanded_actions(self):
        from jammer_sim.scenario import generate
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "scene.json"
            generate(seed=9121701, count=13).save(path)
            old = old_run_case(path, original=True)
            identity = run_case(path, {"mode": "identity", "weights": {"bundle_weight": 1.}})
            self.assertTrue(old["valid"] and identity["valid"])
            self.assertEqual(old["action_trace_sha256"], identity["action_trace_sha256"])
            learned = old_run_case(path, {**OLD_DEFAULTS, "future_weight": .5})
            identity = run_case(path, {"mode": "identity"})
            self.assertTrue(learned["valid"] and identity["valid"])
            self.assertEqual(learned["action_trace_sha256"], identity["action_trace_sha256"])
            active = run_case(path, {"mode": "joint", "weights": {"local_future": .3, "macro_guard": 0.}})
            self.assertTrue(active["valid"], active["policy"]["stop_reason"])
            self.assertGreater(active["policy"]["decision_stats"]["candidate_plans"], 0)
            self.assertGreater(active["policy"]["decision_stats"]["local_changed"], 0)
            self.assertNotEqual(active["action_trace_sha256"], identity["action_trace_sha256"])

    def test_failed_episode_cannot_win(self):
        case = dict(id="fixture", scenario_sha256="same")
        good = dict(case=case, valid=True, seconds_per_target=100.)
        bad = dict(case=case, valid=False, seconds_per_target=0.)
        self.assertGreater(fitness([bad], [good]), 1e5)
        with self.assertRaises(RuntimeError):
            fitness([good], [bad])


if __name__ == "__main__":
    unittest.main()
