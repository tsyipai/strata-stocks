"""Offline checks of the two US market risk forecasts."""
from pathlib import Path
import unittest

import numpy as np
import pandas as pd

from .learn import _outcomes, fit


class ForecastTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).parent / "data" / "daily.csv"
        cls.r = pd.read_csv(path, index_col="date", parse_dates=["date"]).market
        cls.pred, cls.folds, cls.metrics = fit(cls.r)

        # Independent audit using actual first crossing times from each execution.
        dates = cls.r.index
        weeks = dates.to_series().loc["1965":].resample("W-FRI").last().dropna()
        weekly = []
        returns = cls.r.to_numpy()
        for origin in weeks:
            execution = dates.get_loc(origin) + 1
            path = (1 + returns[execution + 1:execution + 64]).cumprod()
            hits = np.flatnonzero(path <= 0.92)
            first = 1 + hits[0] if len(hits) else np.inf
            if len(path) >= 10:
                weekly.append((origin, "fast", dates[execution + 10], first <= 10))
            if len(path) == 63:
                weekly.append((origin, "slow", dates[execution + 63], 10 < first <= 63))
        cls.weekly = pd.DataFrame(weekly, columns=["date", "target", "known", "hit"])

    def test_execution_first_hit_and_censoring(self):
        for day, expected in [(1, (1, 0)), (10, (1, 0)), (11, (0, 1)),
                              (63, (0, 1)), (64, (0, 0))]:
            with self.subTest(day=day):
                r = pd.Series(0., index=pd.bdate_range("2000-01-03", periods=80))
                r.iloc[1] = -0.2  # Execution-day return must be ignored.
                r.iloc[1 + day] = -0.08
                y = _outcomes(r)
                self.assertEqual((y.fast.iloc[0], y.slow.iloc[0]), expected)
                self.assertEqual(y.known_fast.iloc[0], r.index[11])
                self.assertEqual(y.known_slow.iloc[0], r.index[64])
                self.assertEqual(y.fast.isna().sum(), 11)
                self.assertEqual(y.slow.isna().sum(), 64)
                self.assertTrue(y.fast.tail(11).isna().all())
                self.assertTrue(y.slow.tail(64).isna().all())

    def test_forecast_coverage_and_clocks(self):
        self.assertTrue(self.pred.index.equals(self.r.loc["1980":"2025"].index))
        self.assertEqual(list(self.pred), ["fast", "slow", "base_fast", "base_slow"])
        self.assertTrue(((self.pred > 0) & (self.pred < 1)).all().all())
        self.assertEqual(len(self.folds), 92)
        for row in self.folds.itertuples():
            cutoff = pd.Timestamp(row.year, 1, 1)
            w = self.weekly
            train = w.loc[(w.target == row.target) & (w.date.dt.year >= row.year - 15)
                          & (w.known < cutoff)]
            self.assertEqual(row.cutoff, cutoff)
            self.assertEqual((row.first, row.last, row.known),
                             (train.date.min(), train.date.max(), train.known.max()))
            self.assertEqual((row.n, row.events), (len(train), train.hit.sum()))
            self.assertAlmostEqual(row.rate, train.hit.mean())
            base = self.pred.loc[str(row.year), "base_" + row.target]
            np.testing.assert_allclose(base, train.hit.mean(), rtol=0, atol=1e-15)

    def test_future_returns_do_not_affect_forecasts(self):
        # Change both a year boundary and a midyear path within the last fold.
        for date in ("2025-01-02", "2025-06-13"):
            changed = self.r.copy()
            changed.loc[changed.index > date] *= -0.7
            pred, _, _ = fit(changed)
            pd.testing.assert_frame_equal(pred.loc[:date], self.pred.loc[:date],
                                          rtol=0, atol=1e-13)

    def test_weekly_scores(self):
        self.assertEqual(len(self.metrics), 6)
        for row in self.metrics.itertuples():
            w = self.weekly
            years = range(2011, 2026) if row.period == "2011-25" else [int(row.period)]
            obs = w.loc[(w.target == row.target) & w.date.dt.year.isin(years)]
            p = self.pred.loc[obs.date, row.target].to_numpy()
            base = self.pred.loc[obs.date, "base_" + row.target].to_numpy()
            actual = obs.hit.to_numpy(dtype=float)
            brier = np.mean(np.square(actual - p))
            baseline = np.mean(np.square(actual - base))
            self.assertEqual((row.n, row.events), (len(obs), actual.sum()))
            self.assertAlmostEqual(row.brier, brier)
            self.assertAlmostEqual(row.base_brier, baseline)
            self.assertAlmostEqual(row.skill, 1 - brier / baseline)


if __name__ == "__main__":
    unittest.main()
