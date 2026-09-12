"""Counterfactual prefix, legal action and exported model contracts."""
import ast
from pathlib import Path
import tempfile
import unittest
import numpy as np
from adaptive_learning.evaluate import run_case as original_run
from adaptive_learning.policy_factory import DEFAULTS
from .evaluate import run_case
from .collect import choices
from .policy import FEATURES, predict


class ValueContracts(unittest.TestCase):
    def test_public_inputs(self):
        tree = ast.parse(Path(__file__).with_name("policy.py").read_text())
        forbidden = {"scenario", "evaluation", "total_targets", "seed"}
        self.assertFalse(any(isinstance(n, ast.Attribute) and n.attr in forbidden for n in ast.walk(tree)))
        self.assertFalse(any(isinstance(n, ast.ImportFrom) and n.module and "jammer_sim" in n.module for n in ast.walk(tree)))

    def test_matched_prefix_and_one_intervention(self):
        from jammer_sim.scenario import generate
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            scene = path / "scenario.json"
            generate(seed=9121701, count=13).save(scene)
            old = original_run(scene, {**DEFAULTS, "future_weight": .5})
            ref = run_case(scene, dict(mode="reference"), log_directory=path / "reference")
            self.assertTrue(ref["valid"])
            self.assertEqual(ref["action_trace_sha256"], old["action_trace_sha256"])
            row = next(r for r in choices(path / "reference/decisions.jsonl.gz") if len(r["candidates"]) > 1)
            spec = dict(mode="intervention", intervention=dict(step=row["step"], action=row["candidates"][1]["action"], state_signature=row["state_signature"]))
            result = run_case(scene, spec)
            self.assertTrue(result["valid"], result.get("error"))
            self.assertEqual(result["policy"]["value_stats"]["interventions"], 1)
            self.assertNotEqual(result["action_trace_sha256"], ref["action_trace_sha256"])
            spec["intervention"]["state_signature"] = "wrong-prefix"
            bad = run_case(scene, spec)
            self.assertFalse(bad["valid"])

    def test_tree_export(self):
        try:
            from sklearn.ensemble import ExtraTreesRegressor
        except ImportError:
            self.skipTest("Tree fitting is tested in the isolated server dependency environment")
        from .train import export_model
        rng = np.random.default_rng(120)
        x = rng.normal(size=(80, len(FEATURES)))
        reg = ExtraTreesRegressor(n_estimators=4, min_samples_leaf=2, random_state=1).fit(x, x[:, 0]**2 - 3*x[:, 3])
        model = export_model(reg, training_digest="test", config={})
        test = np.vstack([x, rng.normal(size=(100, len(FEATURES)))])
        actual = np.array([predict(model, row) for row in test])
        np.testing.assert_allclose(actual, reg.predict(test), rtol=0, atol=1e-10)


if __name__ == "__main__":
    unittest.main()
