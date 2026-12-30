"""Reconcile the saved study using purchase-level cash flows, without importing the simulator."""
from hashlib import sha256
from pathlib import Path
import unittest

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "results"
KEY = ["id", "year"]
COUNTS = {"E": 50, "Q": 40, "V": 40, "R": 40, "C": 30, "M": 30, "T": 20}


def check_close(actual, expected):
    """Require label alignment as well as agreement within rounding tolerance."""
    pd.testing.assert_index_equal(actual.index, expected.index, check_names=False)
    if isinstance(actual, pd.DataFrame):
        pd.testing.assert_index_equal(actual.columns, expected.columns, check_names=False)
    np.testing.assert_allclose(actual, expected, atol=2e-12, rtol=1e-12, equal_nan=False)


def settled_orders(picks, rate, write_off):
    """Spend each filled order budget, then liquidate only the remaining shares."""
    budget = picks.weight.where(picks.entry_ok, 0.)
    buy_cost = budget * rate / (1 + rate)
    principal = budget - buy_cost
    proceeds = principal * (1 + picks.net)
    cash = principal * picks.cash_ratio
    if write_off:
        bad = picks.unresolved & picks.entry_ok
        proceeds = proceeds.mask(bad, 0.)
        cash = cash.mask(bad, 0.)
    stock = proceeds - cash
    if (stock < -1e-12).any() or (cash < 0).any():
        raise ValueError("Invalid liquidation value")
    if (stock[picks.successor.eq("")].abs() > 1e-12).any():
        raise ValueError("Unidentified shares charged to the closing book")
    sale_cost = stock * rate
    # Unallocated and unfilled amounts are left in cash for the entire year.
    ledger = picks[KEY].assign(budget=budget, entry_fee=buy_cost, exit_fee=sale_cost,
                               net_cash=cash, net_sale=stock-sale_cost)
    totals = ledger.groupby(KEY).sum()
    totals["return"] = totals.net_cash + totals.net_sale - totals.budget
    totals["fees"] = totals.entry_fee + totals.exit_fee
    return totals


class ReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.trials = pd.read_csv(ROOT/"Trials.csv", index_col="id").sort_index()
        cls.annual = pd.read_csv(OUT/"annual.csv", index_col=KEY).sort_index()
        cls.controls = pd.read_csv(ROOT/"data/controls.csv", index_col="date", parse_dates=["date"])
        cls.paths = {"net": pd.read_parquet(OUT/"daily.parquet"),
                     "stress": pd.read_parquet(OUT/"stress.parquet")}
        raw = pd.read_parquet(OUT/"picks.parquet")
        outcomes = pd.read_parquet(ROOT/"prices/outcomes.parquet")
        inputs = pd.read_parquet(ROOT/"prices/features.parquet",
                                 columns=["year","ticker","date","vol126"])
        financials = pd.read_parquet(ROOT/"finance/panel.parquet",
                                     columns=["date","ticker","issuer_id","security_id","sector","filing_date"])
        dated = inputs.merge(financials,on=["date","ticker"],how="left",validate="1:1")
        cls.picks = (raw.merge(outcomes,on=["year","ticker"],how="left",validate="m:1")
                     .merge(dated,on=["year","ticker"],how="left",validate="m:1"))
        cls.base = settled_orders(cls.picks, .001, False)
        cls.downside = settled_orders(cls.picks, .005, True)

    def test_register_and_positions(self):
        expected = [f"{family}{i:03d}" for family,n in COUNTS.items() for i in range(1,n+1)]
        self.assertEqual(sorted(expected),list(self.trials.index))
        self.assertTrue((self.trials.family==self.trials.index.str[0]).all())
        expected_years = sorted((i,y) for i in expected for y in range(2021 if i[0]=="T" else 2015,2026))
        self.assertEqual(expected_years,list(self.annual.index))
        p = self.picks
        self.assertFalse(p[KEY+["weight","issuer","ticker","security","entry_ok","net","cash_ratio"]].isna().any().any())
        self.assertTrue((p.issuer==p.issuer_id).all() and (p.security==p.security_id).all())
        for field in ["issuer","ticker","security"]:
            self.assertFalse(p.duplicated(KEY+[field]).any())
        counts = p.groupby(KEY).size()
        check_close(counts,self.annual.names)
        self.assertTrue(counts.between(1,20).all())
        self.assertTrue((p.weight>0).all())
        limits = p.id.map(self.trials.names)
        self.assertTrue(limits.isin([10,15,20]).all())
        self.assertTrue((p.groupby(KEY).ticker.transform("size")<=limits).all())
        scheme = p.id.map(self.trials.weight)
        capped = p[scheme=="sector cap"].groupby(KEY+["sector"]).size()
        self.assertLessEqual(capped.max(),4)
        raw_weight = (1/p.vol126.fillna(.30).clip(lower=.10)).where(scheme=="inverse vol",1.)
        relative = raw_weight.groupby([p.id,p.year]).transform("mean")
        check_close(p.weight,raw_weight/relative/limits)
        identity = {v:int.from_bytes(sha256(v.encode()).digest(),"big")%10 for v in p.issuer.unique()}
        bucket = p.issuer.map(identity)
        partitions = bucket.map(lambda k:f"reserve {k}" if k<4 else "main")
        self.assertTrue((partitions==p.id.map(self.trials.partition)).all())

    def test_annual_cash_flows(self):
        p, a = self.picks, self.annual
        flags = p[KEY].assign(unfilled=~p.entry_ok,unresolved=p.unresolved & p.entry_ok,
                              proxy=p.entry_proxy,filing_gap=p.filing_date.isna(),flagged_days=p.missing)
        counts = flags.groupby(KEY).sum()
        check_close(counts,a[counts.columns])
        check_close(1-self.base.budget,a.cash_weight)
        check_close(self.base.fees,a.fees)
        check_close(p.stress,p.net.mask(p.entry_ok & p.unresolved,-1.))
        for name, ledger in [("net",self.base),("stress",self.downside)]:
            check_close(ledger["return"],a[name])
            data = self.paths[name][self.trials.index]
            self.assertTrue(data.index.equals(self.controls.loc["2015":"2025"].index))
            for year, part in data.groupby(data.index.year):
                summary = ledger.xs(year,level="year")
                other = data.columns.difference(summary.index)
                self.assertTrue(part[other].isna().all().all())
                active = part[summary.index]
                self.assertTrue(np.isfinite(active).all().all())
                check_close(-active.iloc[0],summary.entry_fee)
                compounded = np.expm1(np.log1p(active).sum())
                check_close(compounded,summary["return"])
                # Recover both fees independently from terminal gross proceeds and NAV.
                implied_fee = summary.net_cash + summary.net_sale + summary.exit_fee \
                              - (summary.budget-summary.entry_fee) - compounded
                check_close(implied_fee,summary.fees)

    def test_annual_means_and_reported_metrics(self):
        tables = [(2015,2017,pd.read_csv(OUT/"development.csv",index_col="id")),
                  (2018,2020,pd.read_csv(OUT/"validation.csv",index_col="id")),
                  (2021,2025,self.trials)]
        for first,last,table in tables:
            for key,ledger,prefix in [("net",self.base,""),("stress",self.downside,"stress_")]:
                years = self.annual[key].unstack("year").loc[table.index,first:last]
                from_orders = ledger["return"].unstack("year").loc[table.index,first:last]
                check_close(years.mean(axis=1),from_orders.mean(axis=1))
                log_growth = np.log1p(years)
                check_close(np.expm1(log_growth.mean(axis=1)),table[prefix+"cagr"])
                check_close(np.expm1(log_growth.sum(axis=1)),table[prefix+"total"])
                if first==2021 and key=="net":
                    check_close(years[2022],table.y2022)
                daily = self.paths[key].loc[str(first):str(last),table.index]
                excess = daily.to_numpy()-self.controls.loc[daily.index,"RF"].to_numpy()[:,None]
                ratio = np.sqrt(252)*excess.mean(axis=0)/excess.std(axis=0,ddof=1)
                check_close(pd.Series(ratio,index=table.index),table[prefix+"sharpe"])
                curve = np.vstack([np.zeros(len(table)),np.log1p(daily.to_numpy()).cumsum(axis=0)])
                losses = -np.expm1(curve-np.maximum.accumulate(curve,axis=0))
                check_close(pd.Series(losses.max(axis=0),index=table.index),table[prefix+"max_dd"])
            check_close(table[["sharpe","stress_sharpe"]].min(axis=1),table.floor_sharpe)
            target = (table.cagr>=.16) & (table.max_dd<=.20) & (table.sharpe>=.90)
            self.assertTrue((table.target==target).all())


if __name__=="__main__":
    unittest.main()
