"""Behavioral checks for identity, leakage prevention, checkpoints and frozen validation."""
import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from .common import digest, read, save
from .evaluate import run_case
from .make_splits import audit_splits, make_splits
from .optimizer import propose
from .policy_factory import DEFAULTS, check_baseline, parameters
from .statistics import objective, paired
from .train import train
from .validate import freeze, load_candidate, validate


def fake_evaluate(study, phase, values=None, *, workers=1, original=False):
    values = DEFAULTS if values is None else values
    change = 0. if original else ((values["max_detour_m"] - 15.) ** 2 - 225.) / 225. + (values["min_saving_s"] - 2.) ** 2
    return [{"valid": True, "case": record, "seconds_per_target": 200. + record["count"] + change,
             "action_trace_sha256": digest(DEFAULTS if original else values)}
            for record in read(Path(study) / "splits.json")[phase]]


class Contracts(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.study = Path(self.temp.name) / "study"
        make_splits(self.study, seed=73, train_per_count=1, development_per_count=1,
                    test_per_count=1, stress_per_count=1)

    def test_full_scenes_disjoint_and_tampering_rejected(self):
        self.assertEqual(audit_splits(self.study)["cases"], 28)
        split = read(self.study / "splits.json")
        first = split["train"][0]
        data = read(self.study / first["path"])
        data["targets"][0]["x"] += 1.
        save(self.study / first["path"], data)
        with self.assertRaisesRegex(ValueError, "integrity"):
            audit_splits(self.study)

    def test_duplicate_scene_rejected_even_with_matching_hash(self):
        splits = read(self.study / "splits.json")
        splits["test"][0] = copy.deepcopy(splits["train"][0])
        save(self.study / "splits.json", splits)
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            audit_splits(self.study)

    def test_failed_runs_cannot_win_on_short_elapsed_time(self):
        baseline = fake_evaluate(self.study, "train", original=True)
        candidate = copy.deepcopy(baseline)
        candidate[0].update(valid=False, seconds_per_target=0.)
        summary = paired(candidate, baseline)
        self.assertNotIn("gain_pct", summary)
        self.assertGreater(objective(summary), 1e6)

    def test_pairing_requires_same_scene_hash(self):
        baseline = fake_evaluate(self.study, "train", original=True)
        candidate = copy.deepcopy(baseline)
        candidate[0]["case"]["scenario_sha256"] = "different"
        with self.assertRaisesRegex(ValueError, "same map"):
            paired(candidate, baseline)

    def test_checkpoint_resume_learns_and_freeze_blocks_updates(self):
        kwargs = dict(trials=7, initial=6, learner_seed=83, workers=1)
        with patch("adaptive_learning.train.evaluate_phase", side_effect=fake_evaluate):
            before = train(self.study, until=6, **kwargs)
            expected, _ = propose(before["trials"], seed=83, initial=6)
            after = train(self.study, **kwargs)
        self.assertEqual(after["trials"][-1]["parameters"], expected)
        self.assertEqual(after["trials"][-1]["proposal"]["method"], "gp_expected_improvement")
        self.assertEqual(after["status"], "trained")
        self.assertNotEqual(expected, DEFAULTS)
        with patch("adaptive_learning.validate.evaluate_phase", side_effect=fake_evaluate):
            frozen = freeze(self.study)
            state_hash = digest(read(self.study / "optimizer_state.json"))
            result = validate(self.study)
        self.assertEqual(state_hash, digest(read(self.study / "optimizer_state.json")))
        self.assertFalse(result["adopted"])
        self.assertEqual(frozen, load_candidate(self.study))
        with self.assertRaisesRegex(RuntimeError, "frozen"):
            train(self.study, **kwargs)
        frozen["parameters"]["min_saving_s"] = 3.
        save(self.study / "candidate.json", frozen)
        with self.assertRaisesRegex(RuntimeError, "modified"):
            load_candidate(self.study)

    def test_pending_trial_survives_interruption(self):
        calls = [0]

        def interrupted(*args, **kwargs):
            calls[0] += 1
            if calls[0] == 2:
                raise RuntimeError("simulated interruption after proposal checkpoint")
            return fake_evaluate(*args, **kwargs)

        with patch("adaptive_learning.train.evaluate_phase", side_effect=interrupted):
            with self.assertRaisesRegex(RuntimeError, "simulated interruption"):
                train(self.study, trials=6, initial=6, until=1)
        checkpoint = read(self.study / "optimizer_state.json")
        self.assertEqual(checkpoint["trials"], [])
        self.assertEqual(checkpoint["pending"]["parameters"], DEFAULTS)
        with patch("adaptive_learning.train.evaluate_phase", side_effect=fake_evaluate):
            resumed = train(self.study, trials=6, initial=6, until=1)
        self.assertEqual(len(resumed["trials"]), 1)
        self.assertEqual(resumed["trials"][0]["parameters"], DEFAULTS)

    def test_parameters_reject_hidden_inputs_and_nonfinite_values(self):
        for values in ({**DEFAULTS, "seed": 42}, {**DEFAULTS, "max_detour_m": 31.},
                       {**DEFAULTS, "min_saving_s": float("nan")}, {**DEFAULTS, "future_weight": True}):
            with self.assertRaises(ValueError):
                parameters(values)


class RealPolicy(unittest.TestCase):
    def test_default_factory_reproduces_release_and_geometry(self):
        check_baseline()
        from jammer_sim.scenario import generate
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "scenario.json"
            generate(seed=42, count=13, layout="uniform", error_model="hashed").save(path)
            original = run_case(path, original=True)
            candidate = run_case(path)
        self.assertTrue(original["valid"], original["audit"])
        self.assertTrue(candidate["valid"], candidate["audit"])
        self.assertEqual(original["action_trace_sha256"], candidate["action_trace_sha256"])
        self.assertEqual(original["virtual_time_s"], candidate["virtual_time_s"])
        self.assertGreater(candidate["audit"]["inclusion_checks"], 0)


if __name__ == "__main__":
    unittest.main()
