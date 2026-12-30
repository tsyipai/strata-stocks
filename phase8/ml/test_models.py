"""Offline forecast audit, independent of allocation or portfolio performance."""
from hashlib import sha256
from pathlib import Path
import unittest

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from .models import MODEL_KEYS, _aligned, _features, _outcomes, _weekly, _year, fit


DATA = Path(__file__).resolve().parents[1] / "data"
INPUTS = {
    "daily.csv": "e005fc2686d2141e4ac9d24d0c17f959f0560cbe42c2c93dae61864348f8101d",
    "industries.csv": "b9a4c9c3391fbc893d573ef2f94454a0d86b2bfcc2c86647b0293b35a350f7e0",
}


def _ece_by_bin(p, actual):
    total = 0
    for k in range(10):
        members = (p >= k / 10) & ((p < (k + 1) / 10) | (k == 9))
        if members.any():
            total += members.mean() * abs(p[members].mean() - actual[members].mean())
    return total


class ForecastTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for filename, expected in INPUTS.items():
            if sha256((DATA / filename).read_bytes()).hexdigest() != expected:
                raise ValueError(f"Source archive mismatch for {filename}")
        cls.r = pd.read_csv(DATA / "daily.csv", index_col="date", parse_dates=["date"]).market
        cls.ind = pd.read_csv(DATA / "industries.csv", index_col="date", parse_dates=["date"])
        cls.pred, cls.folds, cls.metrics = fit(cls.r, cls.ind)

        # Rebuild weekly outcomes using a price series, independent of sliding windows.
        dates = cls.r.index
        prices = (1 + cls.r.to_numpy()).cumprod()
        origins = dates.to_series().loc["1965":].resample("W-FRI").last().dropna()
        records = []
        for signal in origins:
            entry = dates.get_loc(signal) + 1
            end = entry + 42
            if end < len(dates):
                gain = prices[end] > prices[entry]
                survived = prices[entry + 1:end + 1].min() > prices[entry] * 0.92
                records.append((signal, dates[end], int(gain and survived)))
        cls.obs = pd.DataFrame(records, columns=["date", "known", "event"]).set_index("date")

    def test_execution_loss_threshold_and_censoring(self):
        for day, loss, expected in [(1, -0.08, 0), (1, -0.0799, 1), (41, -0.08, 0),
                                    (43, -0.08, 1), (1, 0, 1)]:
            with self.subTest(day=day, loss=loss):
                r = pd.Series(0., index=pd.bdate_range("2020-01-01", periods=60))
                r.iloc[1] = -0.25  # Prior to entry.
                r.iloc[day + 1] = loss
                r.iloc[43] = 0.1
                y = _outcomes(r)
                self.assertEqual(y.event.iloc[0], expected)
                self.assertEqual(y.known.iloc[0], r.index[43])
                self.assertEqual(y.event.isna().sum(), 43)
                self.assertTrue(y.tail(43).isna().all().all())
        r.iloc[:] = 0.
        self.assertEqual(_outcomes(r).event.iloc[0], 0)  # Must finish positive.
        r.iloc[2:4] = [0.2, -0.1]  # A fall from a later high can still pass.
        self.assertEqual(_outcomes(r).event.iloc[0], 1)

    def test_archive_calendar_and_broken_input(self):
        self.assertTrue(self.ind.index.equals(self.r.loc["1960":].index))
        missing = self.ind.index[120]
        for market, ind in [(self.r, self.ind.iloc[::-1]), (self.r, self.ind.drop(missing)),
                            (self.r.drop(missing), self.ind.drop(missing)),
                            (self.r, self.ind.drop(columns="Utils")),
                            (self.r.mask(self.r.index == missing), self.ind),
                            (self.r, self.ind.where(self.ind != self.ind.iloc[0], -99.99))]:
            with self.assertRaises(ValueError):
                _aligned(market, ind)

    def test_industry_information_clock(self):
        r, ind = _aligned(self.r, self.ind)
        x = _features(r, ind)
        at = x.index.get_loc("2020-03-23")
        row = x.iloc[at]
        for n in [21, 63]:
            trailing = (1 + ind.iloc[at - 20 - n:at - 20]).prod() - 1
            self.assertAlmostEqual(row[f"breadth{n}"], (trailing > 0).mean())
        self.assertAlmostEqual(row.dispersion63, trailing.std())
        self.assertAlmostEqual(row.leadership63,
                               trailing[["Durbl", "Manuf", "BusEq"]].mean()
                               - trailing[["NoDur", "Hlth", "Utils"]].mean())
        changed = ind.copy()
        changed.iloc[at - 20:] = -0.2
        x2 = _features(r, changed)
        pd.testing.assert_frame_equal(x.iloc[:at + 1], x2.iloc[:at + 1])
        self.assertNotEqual(x.dispersion63.iloc[at + 1], x2.dispersion63.iloc[at + 1])

    def test_folds_and_daily_coverage(self):
        self.assertEqual(self.pred.shape, (11595, 9))
        self.assertTrue(self.pred.index.equals(self.r.loc["1980":].index))
        self.assertEqual(tuple(self.pred), (*MODEL_KEYS, "base"))
        self.assertTrue(((self.pred >= 0) & (self.pred <= 1)).all().all())
        self.assertEqual(len(self.folds), 368)
        self.assertEqual(self.folds.fitted.sum(), 276)
        for group in ("basic", "rich"):
            votes = self.pred[[f"{family}_{group}" for family in ("logit", "rf", "gb")]]
            np.testing.assert_allclose(votes.mean(axis=1), self.pred[f"avg_{group}"])
        for year, rows in self.folds.groupby("year"):
            self.assertEqual(tuple(rows.model), MODEL_KEYS)
            cutoff = pd.Timestamp(year, 1, 1)
            train = self.obs.loc[(self.obs.index.year >= year - 15) & (self.obs.known < cutoff)]
            self.assertTrue((rows.cutoff == cutoff).all())
            self.assertTrue((rows["first"] == train.index.min()).all())
            self.assertTrue((rows["last"] == train.index.max()).all())
            self.assertTrue((rows.known == train.known.max()).all())
            self.assertTrue((rows.n == len(train)).all())
            self.assertTrue((rows.events == train.event.sum()).all())
            np.testing.assert_allclose(self.pred.loc[str(year), "base"], train.event.mean())

    def test_year_end_purge_and_future_changes(self):
        r, ind = _aligned(self.r, self.ind)
        with threadpool_limits(limits=1):
            for date in ("2025-01-02", "2025-06-13"):
                new_r, new_ind = r.copy(), ind.copy()
                new_r.loc[r.index > date] *= -0.7
                new_ind.loc[ind.index > date] *= -0.7
                pred, _ = _year(_features(new_r, new_ind), _weekly(new_r), 2025)
                pd.testing.assert_frame_equal(pred.loc[:date], self.pred.loc["2025":date],
                                              rtol=0, atol=1e-13)
            with self.assertRaises(ValueError):
                _year(_features(r, ind), _weekly(r).tail(100), 2025)

    def test_weekly_scores(self):
        self.assertEqual(len(self.metrics), 24)
        for row in self.metrics.itertuples():
            start, end = ("2011", "2025") if row.period == "2011-2025" else (row.period,) * 2
            obs = self.obs.loc[start:end]
            y = obs.event.to_numpy()
            p = self.pred.loc[obs.index, row.model].to_numpy()
            b = self.pred.loc[obs.index, "base"].to_numpy()
            self.assertEqual((row.n, row.events), (len(y), y.sum()))
            self.assertAlmostEqual(row.event_rate, y.mean())
            self.assertAlmostEqual(row.bias, (p - y).mean())
            self.assertAlmostEqual(row.brier, np.mean((p - y) ** 2))
            self.assertAlmostEqual(row.base_brier, np.mean((b - y) ** 2))
            self.assertAlmostEqual(row.brier_skill, 1 - row.brier / row.base_brier)
            self.assertAlmostEqual(row.ece10, _ece_by_bin(p, y))
            self.assertAlmostEqual(row.base_ece10, _ece_by_bin(b, y))


if __name__ == "__main__":
    unittest.main()
