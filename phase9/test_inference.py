"""Synthetic checks for annual log growth and the 230-way search correction."""

import unittest

import numpy as np
import pandas as pd

from .inference import compare


IDS = [f"P{i:03d}" for i in range(1, 231)]
CONTROLS = ["SPY", "J", "139S"]


def _fixture():
    rng = np.random.default_rng(17)
    months = pd.date_range("2021-01-01", periods=60, freq="MS")
    dates = months.union(months + pd.Timedelta(days=14))
    common = rng.normal(0.003, 0.03, len(dates))
    logs = pd.DataFrame(np.tile(common[:, None], (1, 230)), index=dates, columns=IDS)
    logs["SPY"] = common
    logs["J"] = common + rng.normal(0, 0.005, len(dates))
    logs["139S"] = common * 0.6
    logs["P002"] += 0.001
    logs["P003"] += 0.05
    # Only the last candidate creates a variable centered null against SPY.
    logs["P230"] += np.repeat([-0.02, -0.01, 0, 0.01, 0.02], 24)
    # This extra transfer series should never enter the maximum statistic.
    logs["T001"] = rng.normal(0, 2, len(dates))
    return np.expm1(logs), logs


class InferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.daily, cls.logs = _fixture()
        cls.report = compare(cls.daily, IDS, CONTROLS)
        cls.rows = cls.report.set_index(["id", "control"])

    def test_population_and_exact_matches(self):
        self.assertEqual(self.rows.shape, (690, 5))
        self.assertTrue(self.rows.index.is_unique)
        self.assertTrue(pd.api.types.is_bool_dtype(self.report.support))
        tie = self.rows.loc[("P001", "SPY")]
        self.assertEqual([tie.logAdvantage, tie.low, tie.high, tie.adjustedP], [0, 0, 0, 1])
        self.assertFalse(tie.support)

    def test_explicit_paired_month_draws(self):
        # Enumerate all 60 months per draw instead of precomputing block sums.
        starts = np.random.default_rng(9122026).integers(60, size=(10000, 5))
        ix = ((starts[:, :, None] + np.arange(12)) % 60).reshape(10000, 60)
        self.assertTrue((np.diff(ix[:, :12], axis=1) == -59).any())
        # All other policies are duplicates of P001 and cannot change a maximum.
        unique = ["P001", "P002", "P003", "P230"]
        for control in CONTROLS:
            delta = self.logs[unique].sub(self.logs[control], axis=0).to_numpy()
            monthly = delta.reshape(60, 2, len(unique)).sum(axis=1)
            point = delta.sum(axis=0) / 5
            draws = monthly[ix].sum(axis=1) / 5
            maxima = (draws - point).max(axis=1)
            for j, key in enumerate(unique):
                row = self.rows.loc[(key, control)]
                self.assertAlmostEqual(row.logAdvantage, point[j], places=12)
                limits = np.quantile(draws[:, j], [0.025, 0.975])
                np.testing.assert_allclose([row.low, row.high], limits, atol=1e-12, rtol=0)
                expected = (1 + np.count_nonzero(maxima >= point[j] - 1e-12)) / 10001
                self.assertEqual(row.adjustedP, expected)

    def test_final_policy_affects_adjustment(self):
        modest = self.rows.loc[("P002", "SPY")]
        self.assertGreater(modest.low, 0)
        self.assertGreater(modest.adjustedP, 0.05)
        self.assertFalse(modest.support)
        large = self.rows.loc[("P003", "SPY")]
        self.assertEqual(large.adjustedP, 1 / 10001)
        self.assertTrue(large.support)

    def test_duplicate_and_incomplete_inputs(self):
        for ids in (IDS[:-1], IDS[:-1] + [IDS[0]]):
            with self.assertRaisesRegex(ValueError, "230"):
                compare(self.daily, ids)
        with self.assertRaisesRegex(ValueError, "60 months"):
            compare(self.daily.iloc[2:], IDS)
        with self.assertRaisesRegex(ValueError, "increasing"):
            compare(self.daily.iloc[::-1], IDS)
        with self.assertRaisesRegex(ValueError, "Missing"):
            compare(self.daily.drop(columns="P230"), IDS)

    def test_invalid_log_returns_rejected(self):
        daily = self.daily.copy()
        for invalid in (np.nan, np.inf, -1, -1.01):
            daily.iloc[0, 0] = invalid
            with self.assertRaisesRegex(ValueError, "finite"):
                compare(daily, IDS)


if __name__ == "__main__":
    unittest.main()
