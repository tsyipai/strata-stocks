"""Run with python -m unittest discover -s tests -p test_exit_review.py."""
import unittest
import numpy as np
import pandas as pd

from lab.exit_review import EXITS, reviewed_exits
from lab.features import D
from lab.price_review import reviewed_prices
from lab.realized import market_prices, realized_marks


class ExitReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.market = market_prices(reviewed_prices(pd.read_parquet(D / "quotes.parquet")))
        cls.marks = realized_marks(cls.market)
        cls.after = reviewed_exits(cls.market, cls.marks)

    def test_documented_windows(self):
        for a in EXITS.itertuples():
            before = self.marks[a.ticker]
            converted = self.after[a.ticker]
            outside = (before.index < a.effective) | (before.index >= a.stop_before)
            pd.testing.assert_series_equal(converted[outside], before[outside])
            value = a.per_share
            if a.action == "stock":
                value = a.per_share * a.unadjusted_close + a.cash_component
            self.assertAlmostEqual(converted[a.effective] / converted[a.reference_day],
                                   value / a.last_raw, places=6)
        self.assertTrue(pd.isna(self.marks.at["2013-10-30", "DELL"]))
        self.assertAlmostEqual(self.after.at["2013-10-30", "DELL"], 13.88)
        self.assertAlmostEqual(self.after.at["2018-06-07", "MON"], 128.54)
        self.assertAlmostEqual(self.after.at["2017-09-01", "DOW"] /
                               self.market.at["2017-08-31", "DOW"], 67.18 / 66.65)

    def test_mixed_cash_is_static_and_no_missing_price_fill(self):
        m = self.market[["SNDK", "WDC"]].copy()
        p = m.copy()
        p.at["2016-05-13", "WDC"] = 1.2 * m.at["2016-05-12", "WDC"]
        p.at["2016-05-16", "WDC"] = np.nan
        after = reviewed_exits(m, p)
        self.assertAlmostEqual(after.at["2016-05-13", "SNDK"], 67.5 + 0.2387 * 36.36 * 1.2)
        self.assertTrue(pd.isna(after.at["2016-05-16", "SNDK"]))
        self.assertTrue(pd.notna(after.at["2025-02-24", "SNDK"]))

    def test_scale_change_fails(self):
        for ticker, day in [("TYC", "2016-09-02"), ("JCI", "2016-09-06")]:
            prices = self.market[["TYC", "JCI"]].copy()
            prices.at[day, ticker] *= 2
            with self.assertRaisesRegex(ValueError, "scale changed"):
                reviewed_exits(prices, prices)
