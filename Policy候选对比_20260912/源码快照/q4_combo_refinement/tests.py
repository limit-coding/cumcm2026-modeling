"""Check certified pair invariants and the exact locked-fraction fallback."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from b4_policy_benchmark.backend import Config, recipes
from q4_combo_refinement import policy as module


class PairSafety(unittest.TestCase):
    def make_policy(self, replies):
        config = Config(**recipes()[0]['config'])
        config.share = False
        p = module.ComboCandidate(lambda *args: self.fail('Unexpected transport'),
                                  config, refinement='fraction35')
        p.known[1] = np.array([[30., -.4], [1499., -25.], [1499., 25.], [30., .4]])
        p.anchors[1] = (np.zeros(2), 0.)
        self.visits = []
        replies = iter(replies)
        def measure(ch, q):
            self.visits.append(q.copy())
            return next(replies)
        p.measure = measure
        return p

    def test_single_silence_never_cuts(self):
        p = self.make_policy(['no_signal', 'direction'])
        before = p.known[1].copy()
        p.localize(1)
        np.testing.assert_array_equal(p.known[1], before)
        self.assertEqual(p.pair_negative_cuts, 0)
        self.assertEqual(len(self.visits), 2)

    def test_two_silences_use_certified_pair(self):
        p = self.make_policy(['no_signal', 'no_signal'])
        before = p.known[1].copy()
        _, e, cut, bound = module.pair_probes(before, np.zeros(2), 0., .35)
        self.assertLessEqual(bound, 999.5)
        p.localize(1)
        self.assertEqual(p.pair_negative_cuts, 1)
        # clip deliberately expands its half-plane by 1e-7 m.
        self.assertTrue(np.all(p.known[1] @ e <= cut + 1.1e-7))
        self.assertGreater(len(p.known[1]), 0)
        self.assertEqual(len(self.visits), 2)

    def test_invalid_proposal_falls_back_to_locked_fraction(self):
        p = self.make_policy(['direction'])
        original = module.pair_probes
        fractions = []
        def guarded(poly, anchor, angle, fraction):
            fractions.append(fraction)
            if fraction == .35:
                raise RuntimeError('Injected certificate rejection')
            return original(poly, anchor, angle, fraction)
        with patch.object(module, 'pair_probes', guarded):
            p.localize(1)
        self.assertEqual(fractions, [.35, .4])
        self.assertEqual(p.probe_fallbacks, 1)
        self.assertEqual(len(self.visits), 1)


if __name__ == '__main__':
    unittest.main()
