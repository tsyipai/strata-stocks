"""Offline replay of all signal windows, daily outcomes and event conventions."""
from hashlib import sha256
import json
import unittest

import numpy as np
import pandas as pd

from .signals import HERE, LAGS, YEARS, features
from .paths import load_year, outcomes, FAILURES


class PriceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.calendar = pd.read_csv(HERE/"source/calendar.csv",index_col="date").spy
        cls.o = pd.read_parquet(HERE/"outcomes.parquet").set_index(["year","ticker"])

    def test_manifest(self):
        for name, expected in json.loads((HERE/"manifest.json").read_text())["retained"].items():
            self.assertEqual(sha256((HERE/name).read_bytes()).hexdigest(), expected, name)

    def test_signals(self):
        f = pd.read_parquet(HERE/"features.parquet")
        pd.testing.assert_frame_equal(f, features(), check_exact=True)
        self.assertEqual((len(f), f.gain252.count()), (8045,7772))
        self.assertTrue(f.set_index(["year","ticker"]).index.equals(self.o.index))
        for y, g in f.groupby("year"):
            self.assertEqual(g.date.unique().item(),self.calendar.loc[str(y-1):f"{y-1}-12-31"].index[-2])
        win = pd.read_parquet(HERE/"windows.parquet")
        for signal, rows in win.groupby("date"):
            self.assertEqual(rows["first"].unique().item(), self.calendar.loc[:signal].index[-253])
        p = win[LAGS].T
        for n in (21,63,126,252):
            complete = p.tail(n+1).count()==n+1
            np.testing.assert_allclose(f[f"gain{n}"], (p.iloc[-1]/p.iloc[-1-n]-1).where(complete))
            if n in (63,126):
                sd = p.tail(n+1).pct_change(fill_method=None).std()*np.sqrt(252)
                np.testing.assert_allclose(f[f"vol{n}"],sd.where(complete))
        np.testing.assert_allclose(f.skip21,(p.iloc[-22]/p.iloc[0]-1).where(complete))
        np.testing.assert_allclose(f.drawdown,(p.iloc[-1]/p.max()-1).where(complete))

    def test_daily_paths(self):
        pd.testing.assert_frame_equal(outcomes().set_index(["year","ticker"]), self.o, check_exact=True)
        with np.load(HERE/"marks.npz", allow_pickle=False) as data:
            for y in YEARS:
                spy = self.calendar.loc[str(y):f"{y}-12-31"]
                o = self.o.loc[y]
                r, gap = load_year(y)
                low, other = load_year(y, stress=True)
                self.assertTrue(gap.equals(other))
                self.assertTrue(r.index.equals(spy.index[1:]) and r.columns.equals(o.index))
                self.assertEqual(spy.index[0],o.entry.unique().item())
                self.assertAlmostEqual(o.spy.unique().item(),(1+spy.iloc[1:]).prod()-1,places=12)
                self.assertTrue((o.available<str(y+1)+"-12-01").all())
                q = data[str(y)]
                np.testing.assert_array_equal(gap,np.isnan(q[1:]))
                np.testing.assert_array_equal(gap.sum(),o.missing)
                # Independent last-observation carry, with dated failure overrides.
                v = np.ones(len(o))
                reconstructed = np.empty(r.shape)
                for i, day in enumerate(r.index):
                    v = np.where(np.isfinite(q[i+1]), q[i+1]/q[0], v)
                    for t, event in FAILURES.items():
                        if y==2023 and day>=event:
                            v[o.index.get_loc(t)] = 0.
                    reconstructed[i] = v
                np.testing.assert_allclose((1+r).cumprod(), reconstructed, atol=1e-12)
                np.testing.assert_allclose(v-1,o.net,atol=1e-12)
                np.testing.assert_allclose((1+low).prod()-1,o.stress,atol=1e-12)
                self.assertTrue((o.stress<=o.net).all())
                self.assertTrue((o.stress[o.unresolved & o.entry_ok]==-1).all())
                self.assertTrue((o.cash_ratio[o.successor==""]==v[o.successor==""]).all())
                self.assertTrue((r.loc[:,~o.entry_ok]==0).all().all())

    def test_exceptions(self):
        o=self.o
        self.assertEqual(set(o[o.entry_proxy].index),{(2017,"XRX"),(2023,"FRC"),(2023,"SBNY")})
        self.assertTrue(o.loc[o.entry_proxy,"unresolved"].all())
        self.assertFalse(o.at[(2018,"BCR"),"entry_ok"])
        self.assertEqual((~o.entry_ok).sum(),196)
        self.assertEqual((o.unresolved&o.entry_ok).sum(),37)
        self.assertEqual(o.loc[o.entry_ok,"missing"].sum(),4342)
        self.assertEqual(o.at[(2020,"ARNC"),"successor"],"bundle:HWM+0.25ARNC")
        self.assertEqual(o.at[(2017,"DD"),"successor"],o.at[(2017,"DOW"),"successor"])
        self.assertTrue(o.at[(2020,"IR"),"unresolved"])
        for t, date in FAILURES.items():
            r, _ = load_year(2023)
            self.assertEqual(r.at[date,t],-1.)
            self.assertTrue((r.loc[r.index>date,t]==0).all())

    def test_archive_links(self):
        q = pd.read_parquet(HERE/"bridges.parquet")
        for row in pd.read_csv(HERE/"bridges.csv").itertuples():
            self.assertGreater(row.correlation,.96)
            self.assertLess(abs(row.original-row.close),.011)
            block = q[q.symbol==row.ticker].set_index("date").loc[row.anchor:]
            desired = (block.close+block.dividend)/block.close.shift()-1
            r,_ = load_year(int(row.anchor[:4]))
            np.testing.assert_allclose(r.loc[block.index[1:],row.ticker], desired.iloc[1:],atol=1e-12)


if __name__=="__main__":
    unittest.main()
