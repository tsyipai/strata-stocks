"""Offline checks on the supplied history, portfolio rules and accounting."""
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

import strategy as st


class HistoricalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.px, cls.dow = st.load()
        cls.beta, cls.fit_info = st.train(cls.px, cls.dow)

    def test_sessions_and_benchmarks(self):
        # Counts catch days missing from the entire panel, including hurricane
        # closures in 2012 and presidential days of mourning in 2018 and 2025.
        expected = [252, 252, 250, 252, 252, 252, 252, 251,
                    251, 252, 253, 252, 251, 250, 252, 250]
        frame = self.px.loc["2010":"2025"]
        self.assertEqual(frame.groupby(frame.index.year).size().tolist(), expected)
        self.assertTrue((frame.index.dayofweek < 5).all())
        self.assertTrue((frame[["SPY", "QQQ", *st.ETFS]] > 0).all().all())
        self.assertEqual(frame.index[-1], pd.Timestamp("2025-12-31"))

    def test_rosters_and_legacy_series(self):
        for year in range(2009, 2026):
            tickers = self.dow.loc[self.dow.year == year, "ticker"]
            self.assertEqual(len(tickers), 30)
            self.assertEqual(tickers.nunique(), 30)

        def members(year):
            return set(st.snapshot(self.px, self.dow, year).members.index)

        self.assertTrue({"MDLZ", "HWM", "DD_OLD"} <= members(2011))
        self.assertNotIn("AAPL", members(2015))
        self.assertIn("AAPL", members(2016))
        self.assertEqual(members(2024) - members(2025), {"INTC", "WBA", "DOW"})
        self.assertEqual(members(2025) - members(2024), {"AMZN", "NVDA", "SHW"})
        self.assertEqual(self.px.DD.first_valid_index(), pd.Timestamp("2017-09-01"))
        self.assertEqual(self.px.DOW.first_valid_index(), pd.Timestamp("2019-04-02"))
        self.assertEqual(self.fit_info["omissions"], {2018: ["DD"], 2020: ["DOW"]})

    def test_training_excludes_holdout_including_first_execution_price(self):
        self.assertEqual(self.fit_info["through"], "2020-12-30")
        self.assertAlmostEqual(self.beta.sum(), 1.0)
        self.assertTrue((self.beta >= 0).all())
        changed = self.px.copy()
        future = changed.loc["2020-12-31":]
        changed.loc[future.index] = np.random.default_rng(8).uniform(1, 500, future.shape)
        beta, info = st.train(changed, self.dow)
        self.assertEqual(info, self.fit_info)
        np.testing.assert_array_equal(beta, self.beta)

    def test_validation_fits_only_earlier_years(self):
        fitted_periods = []
        fit = st.fit

        def record_fit(samples, penalty):
            fitted_periods.append((penalty, [snap.year for snap, _ in samples]))
            return fit(samples, penalty)

        with patch.object(st, "fit", record_fit):
            _, report = st.train(self.px, self.dow)
        expected = [(p, list(range(2011, y)))
                    for p in st.PENALTIES for y in range(2015, 2021)]
        self.assertCountEqual(fitted_periods[:-1], expected)
        self.assertEqual(fitted_periods[-1], (report["penalty"], list(range(2011, 2021))))

    def test_future_prices_do_not_change_orders(self):
        for year in range(2021, 2026):
            with self.subTest(year=year):
                snap = st.snapshot(self.px, self.dow, year)
                self.assertEqual(self.px.index.get_loc(snap.trade),
                                 self.px.index.get_loc(snap.asof) + 1)
                changed = self.px.copy()
                changed.loc[snap.trade:] = 1.0
                again = st.snapshot(changed, self.dow, year)
                pd.testing.assert_frame_equal(snap.raw, again.raw)
                pd.testing.assert_frame_equal(snap.factors, again.factors)
                self.assertEqual(st.orders(snap, self.beta)[:2],
                                 st.orders(again, self.beta)[:2])

    def test_holdout_selection_and_execution(self):
        years = [st.evaluate(self.px, self.dow, self.beta, y) for y in range(2021, 2026)]
        for row in years:
            s, picks = row["snap"], row["picks"]
            self.assertEqual(len(set(picks)), len(picks))
            self.assertTrue(1 <= len(picks) <= 20)
            self.assertLessEqual(s.members.loc[picks, "sector"].value_counts().max(), 2)
            self.assertEqual(row["path"].index[0], s.trade)
            self.assertTrue((row["path"].iloc[0] == 1).all())
            self.assertFalse(row["path"].isna().any().any())
            # Recompute the leaders directly using only the eligible stocks.
            stocks = self.dow.loc[self.dow.year == s.year - 1, "ticker"]
            lookback = self.px.loc[:s.asof, stocks].tail(253)
            winners = (lookback.iloc[-1] / lookback.iloc[0]).nlargest(10)
            self.assertEqual(row["leaders"], list(winners.index))
        nav = st.simulate(years)
        pd.testing.assert_index_equal(nav.index, self.px.loc["2020-12-31":"2025-12-31"].index)
        self.assertEqual(nav.iloc[0], 1)
        self.assertTrue((nav > 0).all())

    def test_unexpected_missing_history_or_outcomes_fail_closed(self):
        bad = self.px.copy()
        bad.loc["2020-12-30", "AAPL"] = np.nan
        with self.assertRaises(ValueError):
            st.snapshot(bad, self.dow, 2021)
        bad = self.px.copy()
        bad.loc["2021-06-01", "AAPL"] = np.nan
        with self.assertRaises(ValueError):
            st.evaluate(bad, self.dow, self.beta, 2021)


class PortfolioTests(unittest.TestCase):
    def test_limit_counts_stocks_and_funds_together(self):
        names = [*st.ETFS, *(f"S{i}" for i in range(25))]
        sectors = {t: t for t in names}
        self.assertEqual(st.select(names, sectors, 20), names[:20])
        for bad in [0, -1, 21, True, 3.5]:
            with self.assertRaises(ValueError):
                st.select(names, sectors, bad)
        for bad in [[], names[:21], ["A", "A"]]:
            with self.assertRaises(ValueError):
                st.trade_cost({}, bad)
        self.assertEqual(st.select(["A", "A", "B", "C", "D"],
                                   dict(A=1, B=1, C=1, D=2)), ["A", "B", "D"])

    def test_fees_on_both_sides_and_only_traded_dollars(self):
        f = 0.001
        self.assertAlmostEqual(st.trade_cost({}, ["A"], 10), 1 / (1 + f))
        self.assertAlmostEqual(st.trade_cost({"A": 1}, ["B"], 10), (1 - f) / (1 + f))
        self.assertEqual(st.trade_cost({"A": 1}, ["A"], 10), 1.0)
        self.assertAlmostEqual(st.trade_cost({"A": .7, "B": .3}, ["A", "B"], 10), 1 - .4 * f)
        for invalid in [-1, 101]:
            with self.assertRaises(ValueError):
                st.trade_cost({}, ["A"], invalid)

    def test_drift_rebalance_and_compounding(self):
        dates = pd.date_range("2020-12-31", periods=5)
        first = pd.DataFrame({"A": [1, 2, 3], "B": [1, 1, 1]}, index=dates[:3])
        second = pd.DataFrame({"A": [1, 1, 1], "B": [1, 2, 3]}, index=dates[2:])
        periods = [dict(picks=["A", "B"], path=p) for p in [first, second]]
        nav = st.simulate(periods, bps=0)
        np.testing.assert_allclose(nav, [1, 1.5, 2, 3, 4])
        # First basket ends at 75/25. Restoring equal weights trades half the NAV.
        fees = st.simulate(periods, bps=10)
        np.testing.assert_allclose(fees, [1, 1.5 / 1.001, 2 / 1.001,
                                         3 * .9995 / 1.001, 4 * .9995 / 1.001])


if __name__ == "__main__":
    unittest.main()
