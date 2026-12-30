"""Deterministic sell-rule tests. No archived holdings or account output needed."""
from math import sqrt
from types import SimpleNamespace
import unittest

import pandas as pd

from phase2.engine import orders, trigger
from phase2.plan import spec


def stock(i=0, **overrides):
    row = dict(security=f"id{i}", ticker=f"T{i}", issuer=f"firm{i}", sector=f"sector{i//2}",
               momentum=1-i/100, vol21=.12, vol63=.12, vol126=.12, beta=1., downvol=.09,
               x_f_roa=.5, x_v_book_float=.5, x_worst=.5, x_f_cashflow_assets=.5,
               x_market=.02, x_breadth=.6, x_vix=.2, x_spydd=-.01, ma200=.05, cross=.03,
               rel63=.03, ind21=.02, x_mom=.75, f_sales_yoy=.05, f_earnings_yoy=.02,
               f_sales_accel=.01, f_earnings_accel=.01, x_f_leverage=.5, f_cashflow_assets=.05,
               x_v_earnings_float=.6, ret63=.07, x_n_tone=.5, ret21=.01)
    return SimpleNamespace(**{**row, **overrides})


def fixture(months=13, size=4):
    schedule = []
    for day in pd.date_range("2010-12-01", periods=months, freq="MS"):
        rows = [stock(i) for i in range(size)]
        close = day + pd.offsets.BMonthEnd()
        signal = close - pd.offsets.BDay()
        schedule.append(SimpleNamespace(day=str(signal.date()), entry=str(close.date()),
            rows=rows, ranking={}, byid={r.security:r for r in rows}))
    sessions = [d for m in schedule for d in (m.day, m.entry)]
    prices = pd.DataFrame(100., index=sessions, columns=[r.ticker for r in rows])
    return schedule, prices


def names(review):
    return [r.ticker for r, weight in review.targets]


class TestSellRules(unittest.TestCase):
    def test_price_thresholds(self):
        r = stock()
        self.assertTrue(trigger("basis", r, .85, 1., 1))
        self.assertFalse(trigger("basis", r, .8501, 1., 1))
        self.assertTrue(trigger("trail", r, 1.02, 1.2, 2))
        self.assertFalse(trigger("trail", r, 1.021, 1.2, 2))
        self.assertTrue(trigger("profit", r, 1.125, 1.25, 3))
        self.assertFalse(trigger("profit", r, 1., 1.249, 3))
        self.assertTrue(trigger("harvest", r, 1.5, 1.5, 2))
        self.assertFalse(trigger("harvest", r, 1.499, 1.499, 2))
        self.assertFalse(trigger("failed", r, .96, 1., 2))
        self.assertTrue(trigger("failed", r, .96, 1., 3))
        self.assertFalse(trigger("failed", r, 1., 1., 3))
        self.assertFalse(trigger("atr", r, .921, 1., 2))
        self.assertTrue(trigger("atr", r, .919, 1., 2))
        self.assertFalse(trigger("atr", stock(vol63=.1*sqrt(12)), .85, 1., 2))

    def test_signal_thresholds(self):
        cases = {
            "ma": (dict(ma200=0.), dict(ma200=-.01)),
            "cross": (dict(cross=0.), dict(cross=-.01)),
            "lag": (dict(rel63=-.10), dict(rel63=-.101)),
            "sector": (dict(ind21=-.08), dict(ind21=-.081)),
            "rank": (dict(x_mom=.5), dict(x_mom=.499)),
            "shock": (dict(vol21=.24), dict(vol21=.241)),
            "sales": (dict(f_sales_yoy=float("nan")), dict(f_sales_yoy=-.001)),
            "earn": (dict(f_earnings_yoy=0.), dict(f_earnings_yoy=-.001)),
            "decel": (dict(f_sales_accel=-1.), dict(f_sales_accel=-1., f_earnings_accel=-1.)),
            "leverage": (dict(x_f_leverage=.9), dict(x_f_leverage=.9, x_f_roa=.39)),
            "cash": (dict(f_cashflow_assets=0.), dict(f_cashflow_assets=-.01)),
            "expensive": (dict(x_v_earnings_float=.1), dict(x_v_earnings_float=.1, ret63=-.01)),
            "tone": (dict(x_n_tone=.05), dict(x_n_tone=.05, ret21=-.01)),
            "vote": (dict(ma200=-.01), dict(ma200=-.01, rel63=-.01))}
        for code, (safe, sell) in cases.items():
            with self.subTest(rule=code):
                self.assertFalse(trigger(code, stock(**safe), 1., 1., 1))
                self.assertTrue(trigger(code, stock(**sell), 1., 1., 1))

    def test_model_delays_and_ties(self):
        for i in range(1, 21):
            if 6 <= i <= 10:  # These are buy signals only.
                continue
            model = f"ml{i:02}"
            lag = {17:3, 18:6, 20:3}.get(i, 1)
            threshold = .4 if i <= 5 else .3 if i <= 15 else .5
            with self.subTest(model=model):
                def sell(score, age):
                    return trigger(model, stock(**{model:score}), 1., 1., age)
                self.assertFalse(sell(.01, lag-1))
                self.assertTrue(sell(threshold-.001, lag))
                self.assertEqual(sell(threshold, lag), i >= 16)
                self.assertFalse(sell(threshold+.001, lag))

    def test_sold_names_stay_out_until_annual_reset(self):
        m, px = fixture()
        px.at[m[1].day, "T0"] = 80.
        for mode in ("hold", "replace"):
            with self.subTest(method=mode):
                rows = orders(m, px, **spec(freq=12, method=mode, exit="basis", size=2))
                self.assertEqual(names(rows[0]), ["T0", "T1"])
                self.assertEqual(rows[1].exits, [{"ticker":"T0", "reason":"Entry loss"}])
                self.assertEqual(names(rows[1]), ["T1"] if mode == "hold" else ["T1", "T2"])
                self.assertFalse(any("T0" in names(r) for r in rows[1:12]))
                self.assertEqual(names(rows[12]), ["T0", "T1"])

    def test_replacement_budget_includes_exited_names(self):
        m, px = fixture(size=40)
        for month in m[1:12]:
            for r in month.rows:
                r.ma200 = -.01
        rows = orders(m, px, **spec(freq=12, method="replace", exit="ma"))
        seen = set()
        for j, row in enumerate(rows[:12]):
            picks = set(names(row))
            self.assertTrue(picks.isdisjoint(seen))
            seen.update(picks)
            self.assertEqual(len(seen), 12+8*j//11)
            self.assertEqual(row.used, len(seen))
        self.assertEqual(names(rows[1]), [])  # Liquidated before the first extra slot opens.
        self.assertEqual(names(rows[12]), names(rows[0]))

    def test_renames_also_consume_annual_budget(self):
        m, px = fixture(size=16)
        for month in m[1:]:
            month.rows[0].ticker = "NEW"
        px["NEW"] = 100.
        rows = orders(m, px, **spec(freq=12, method="hold"))
        self.assertNotIn("NEW", names(rows[1]))
        self.assertIn("NEW", names(rows[2]))
        self.assertEqual(rows[2].used, 13)

    def test_signal_peak_and_fill_basis(self):
        m, px = fixture()
        px.at[m[0].day, "T0"] = 10.
        px.at[m[1].day, "T0"] = 120.
        px.at[m[1].entry, "T0"] = 250.
        px.at[m[2].day, "T0"] = 108.
        px.at[m[3].day, "T0"] = 101.
        rows = orders(m, px, **spec(freq=12, method="hold", exit="trail", size=2))
        self.assertIn("T0", names(rows[2]))
        self.assertNotIn("T0", names(rows[3]))
        rows = orders(m, px, **spec(freq=12, method="hold", exit="basis", size=2))
        self.assertIn("T0", names(rows[3]))

    def test_no_access_to_current_fill_or_future_prices(self):
        m, px = fixture()
        px.at[m[2].day, "T0"] = 80.
        rule = spec(freq=12, method="hold", exit="basis", size=2)
        full = orders(m, px, **rule)
        # Every truncated replay lacks today's fill and every later observation.
        for j in range(len(m)):
            with self.subTest(review=j):
                past = px.loc[:m[j].day]
                current = orders(m[:j+1], past, **rule)[-1]
                self.assertEqual(names(full[j]), names(current))
                self.assertEqual(full[j].exits, current.exits)


if __name__ == "__main__":
    unittest.main()
