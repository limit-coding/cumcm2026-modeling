"""Regression tests for exported decisions adjacent to tree split thresholds."""
import unittest
import numpy as np
from sklearn.ensemble import ExtraTreesRegressor
from decision_value.policy import FEATURES, predict
from decision_value.train import export_model as old_export
from decision_value.reports.train_exact import export_model


class ExactExportTests(unittest.TestCase):
    def test_adjacent_float32_values_match_sklearn(self):
        x = np.zeros((8, len(FEATURES)))
        x[:, 0] = [-2., -1.5, -1., -.5, .5, 1., 1.5, 2.]
        reg = ExtraTreesRegressor(n_estimators=1, max_depth=1, max_features=1., random_state=20260912).fit(x, np.arange(8.))
        tree = reg.estimators_[0].tree_
        self.assertEqual(tree.feature[0], 0)
        for sign in (1., -1.):
            boundary = np.float32(sign * .1)
            tree.threshold[0] = float(boundary) - 1e-12
            samples = np.zeros((3, len(FEATURES)))
            samples[:, 0] = [np.nextafter(boundary, np.float32(-np.inf)), boundary,
                             np.nextafter(boundary, np.float32(np.inf))]
            expected = reg.predict(samples)
            old = old_export(reg, training_digest="regression-fixture", config={})
            self.assertGreater(np.max(abs(expected - np.array([predict(old, r) for r in samples]))), 0.)
            exported = export_model(reg, training_digest="regression-fixture", config={})
            np.testing.assert_array_equal(expected, [predict(exported, r) for r in samples])


if __name__ == "__main__":
    unittest.main()
