"""Independent arithmetic, time alignment and data integrity checks for market states."""
import math
import statistics
import unittest
import numpy as np
import pandas as pd

from .market import HERE, QUOTES, SIGNALS, build, encode, panel, state


class MarketState(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spy = pd.read_parquet(QUOTES, columns=['SPY']).SPY
        cls.data = pd.read_csv(HERE/'market.csv')

    def test_verified_replay(self):
        body, meta = build()
        self.assertEqual(body, (HERE/'market.csv').read_bytes())
        self.assertEqual(encode(meta), (HERE/'market.json').read_bytes())

    def test_windows(self):
        signals = sorted(pd.read_parquet(SIGNALS, columns=['date']).date.unique())
        self.assertEqual(len(signals), 192)
        self.assertEqual(self.data.date.tolist(), signals)
        for row in self.data.itertuples():
            p = self.spy[self.spy.index < row.date]
            self.assertEqual(row.asof, p.index[-1])
            high = max(p.tail(252))
            ma = statistics.mean(p.tail(200))
            latest = p.iloc[-1]
            logs = [math.log(b/a) for a,b in zip(p.tail(22),p.tail(21))]
            vol = math.sqrt(252)*statistics.stdev(logs)
            self.assertAlmostEqual(row.close, latest)
            self.assertAlmostEqual(row.ma200, ma)
            self.assertAlmostEqual(row.trend, latest/ma - 1)
            self.assertAlmostEqual(row.drawdown, latest/high - 1)
            self.assertAlmostEqual(row.ret63, latest/p.iloc[-64] - 1)
            self.assertAlmostEqual(row.vol21, vol)
            self.assertEqual(row.stress, int(latest < ma or latest <= .90*high or vol >= .25))

    def test_no_signal_day_or_future_prices(self):
        cutoff = '2022-06-29'
        dates = self.data.date[self.data.date<=cutoff]
        self.assertEqual(dates.iloc[-1], cutoff)
        expected = panel(self.spy, dates)
        # A same-day shock and all later invalid observations must leave history unchanged.
        shocked = self.spy.copy()
        shocked.loc[cutoff] *= .02
        shocked.loc[shocked.index>cutoff] = np.nan
        pd.testing.assert_frame_equal(panel(shocked, dates), expected, check_exact=True)

    def test_boundary_and_obsolete_observations(self):
        p = np.full(252, 90.)
        self.assertEqual(state(p)['stress'], 0)
        p[0] = 100.
        self.assertEqual(state(p)['stress'], 1)
        p[0] = 99.
        self.assertEqual(state(p)['stress'], 0)
        p[-30] = 91.
        self.assertEqual(state(p)['stress'], 1)
        p = np.full(252, 90.)
        p[-10] = 99.
        p[-1] = 99.
        r = state(p)
        self.assertGreater(r['vol21'], .25)
        self.assertGreater(r['trend'], 0)
        self.assertEqual(r['drawdown'], 0.)
        self.assertEqual(r['stress'], 1)
        p = self.spy.copy()
        signal = self.data.date.iloc[-1]
        p.iloc[p.index.get_loc(signal)-253] = 1e6
        pd.testing.assert_frame_equal(panel(p,[signal]), panel(self.spy,[signal]), check_exact=True)

    def test_price_scale(self):
        # Complete-window rescaling (e.g. from a later distribution) preserves all signals.
        p = self.spy.iloc[:252]
        x, y = state(p), state(p*3.1)
        for k in ('trend','drawdown','ret63','vol21','stress'):
            self.assertAlmostEqual(x[k],y[k],places=12)

    def test_invalid_values_and_clocks(self):
        p = self.spy.iloc[:253].copy()
        with self.assertRaises(ValueError):
            panel(p,p.index[:1])
        with self.assertRaises(ValueError):
            panel(p,['2030-01-01'])
        with self.assertRaises(ValueError):
            panel(p[::-1],p.index[-1:])
        with self.assertRaises(ValueError):
            panel(p,[p.index[-1]]*2)
        for bad in [np.nan, 0., -1., np.inf]:
            p.iloc[-2] = bad
            with self.assertRaises(ValueError):
                panel(p,p.index[-1:])


if __name__ == '__main__':
    unittest.main()
