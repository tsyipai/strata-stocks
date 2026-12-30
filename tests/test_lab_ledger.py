"""USD accounting and archive reconciliation, independent of fitted models."""
import unittest

import numpy as np
import pandas as pd

from lab.ledger import ROOT, RESULTS, reconstruct


def orders(year, trade, symbols):
    return pd.DataFrame(dict(model="audit", year=year, trade=trade, ticker=symbols))


class DollarLedger(unittest.TestCase):
    def test_rebalance_nets_surviving_holdings(self):
        quotes = pd.DataFrame({"A": [1., 3., 3.], "B": [1., 1., 1.]},
                              index=["2020-12-31", "2021-12-31", "2022-01-03"])
        picks = pd.concat([orders(2021, quotes.index[0], ["A", "B"]),
                           orders(2022, quotes.index[1], ["A", "B"])])
        ledger, check, nav = reconstruct(quotes, picks, capital=1001., bps=10.)
        # Buy $500 per name plus $1 fee, then rebalance $1500/$500 to
        # $999.50 each by selling $500.50 of A and buying $499.50 of B.
        np.testing.assert_allclose(ledger.traded, [500., 500., -500.5, 499.5])
        np.testing.assert_allclose(ledger.fee, [.5, .5, .5005, .4995])
        np.testing.assert_allclose(ledger.units, [500., 500., 999.5/3, 999.5])
        np.testing.assert_allclose(nav.audit, [1001., 2000., 1999.])
        np.testing.assert_allclose(check.turnover, [1000/1001, .5])

    def test_dropped_name_pays_exit_cost_and_replacement_pays_entry_cost(self):
        quotes = pd.DataFrame({"A": [10., 10., 1.], "B": [1., 10., 20.]},
                              index=["2021-12-31", "2022-12-30", "2023-01-03"])
        picks = pd.concat([orders(2022, quotes.index[0], ["A"]),
                           orders(2023, quotes.index[1], ["B"])])
        ledger, check, nav = reconstruct(quotes, picks.rename(columns={"trade": "entry"}),
                                         capital=1001.)
        exit_row = ledger[~ledger.selected].iloc[0]
        self.assertEqual(exit_row.ticker, "A")
        self.assertAlmostEqual(exit_row.traded, -1000.)
        self.assertAlmostEqual(exit_row.fee, 1.)
        self.assertAlmostEqual(check.iloc[-1].fees, 1 + .999/1.001)
        self.assertAlmostEqual(nav.audit.iloc[-1], 2*999/1.001)

    def test_unfilled_order_reserves_cash_and_never_buys_later(self):
        quotes = pd.DataFrame({"A": [np.nan, 5., 50.], "B": [20., 20., 22.]},
                              index=["2022-12-30", "2023-01-03", "2023-01-04"])
        ledger, check, nav = reconstruct(quotes, orders(2023, quotes.index[0], ["A", "B"]),
                                         capital=2001.)
        np.testing.assert_allclose(nav.audit, [2001., 2000., 2100.])
        np.testing.assert_allclose(ledger.reserved_cash, [1000., 0.])
        np.testing.assert_allclose(ledger.fee, [0., 1.])
        self.assertEqual(check.iloc[0].filled, 1)
        self.assertAlmostEqual(check.iloc[0].cash_after, 1000.)

    def test_gap_carry_failure_and_terminal_exit(self):
        quotes = pd.DataFrame({"A": [10., np.nan, 13., np.nan, np.nan],
                               "SIVB": [10., 8., np.nan, np.nan, np.nan],
                               "B": [1.] * 5},
                              index=["2022-12-30", "2023-03-09", "2023-03-10",
                                     "2023-12-29", "2024-01-02"])
        picks = pd.concat([orders(2023, quotes.index[0], ["A", "SIVB"]),
                           orders(2024, quotes.index[3], ["B"])])
        ledger, check, nav = reconstruct(quotes, picks, capital=200., bps=0)
        np.testing.assert_allclose(nav.audit, [200., 180., 130., 130., 130.])
        self.assertEqual(check.iloc[0].missing_days, 3)
        self.assertEqual(check.iloc[0].missing_quotes, 4)
        self.assertIn("bank failure", ledger.iloc[1].status)
        self.assertIn("interior quote gap", ledger.iloc[0].status)
        self.assertIn("last mark held flat", ledger.iloc[0].status)
        stale = ledger[ledger.status.str.contains("stale sale")]
        self.assertEqual(stale.ticker.tolist(), ["A"])
        self.assertAlmostEqual(stale.traded.item(), -130.)

    def test_reject_bad_inputs_and_mismatched_references(self):
        quotes = pd.DataFrame({"A": [10., 11.]}, index=["2024-12-31", "2025-01-02"])
        picks = orders(2025, quotes.index[0], ["A"])
        for invalid in [pd.concat([picks, picks]), picks.assign(weight=.8),
                        picks.assign(signal=picks.trade), picks.assign(trade="2024-12-30")]:
            with self.assertRaises(ValueError):
                reconstruct(quotes, invalid)
        with self.assertRaises(ValueError):
            reconstruct(quotes.assign(A=0), picks)
        many = pd.concat([quotes.rename(columns={"A": f"A{i}"}) for i in range(21)], axis=1)
        with self.assertRaises(ValueError):
            reconstruct(many, orders(2025, many.index[0], many.columns))
        daily = pd.DataFrame({"audit": [10000., 11000.]}, index=quotes.index)
        with self.assertRaisesRegex(ValueError, "NAV mismatch"):
            reconstruct(quotes, picks, daily)
        with self.assertRaisesRegex(ValueError, "calendar"):
            reconstruct(quotes, picks, daily.iloc[:1])

    def test_new_walk_forward_orders_and_datetimes(self):
        quotes = pd.DataFrame({"A": [1., 2., 2.], "B": [np.nan, 2., 4.]},
                              index=pd.to_datetime(["2020-12-31", "2021-12-31", "2022-01-03"]))
        a = orders(2021, quotes.index[0], ["A", "B"])
        b = orders(2022, quotes.index[1], ["B"])
        picks = pd.concat([a, b, b.assign(model="later")])
        _, check, nav = reconstruct(quotes, picks, capital=100., bps=0)
        np.testing.assert_allclose(nav.audit, [100., 150., 300.])
        np.testing.assert_allclose(nav.later.iloc[1:], [100., 200.])
        self.assertTrue(pd.isna(nav.later.iloc[0]))
        self.assertEqual(nav.index[-1], "2022-01-03")
        self.assertTrue(check.max_error.isna().all())
        self.assertEqual(check.iloc[1].cash_before, 50.)
        self.assertEqual(check.iloc[1].cash_after, 0.)

    def test_all_archived_models(self):
        quotes = pd.read_parquet(ROOT / "data" / "quotes.parquet")
        picks = pd.read_csv(RESULTS / "picks.csv")
        reference = pd.read_csv(RESULTS / "daily.csv", index_col="date")
        ledger, check, nav = reconstruct(quotes, picks, reference)
        self.assertEqual(set(nav.columns), set(picks.model))
        self.assertEqual(set(check.year), set(range(2021, 2027)))
        self.assertEqual(len(check), picks.model.nunique() * 6)
        np.testing.assert_allclose(nav, reference[nav.columns], rtol=0, atol=1e-6)
        self.assertTrue((check.max_error <= 1e-6).all())
        self.assertEqual(ledger.selected.sum(), len(picks))
        chosen = ledger.loc[ledger.selected]
        self.assertEqual(chosen.ticker.tolist(), picks.ticker.tolist())
        expected = pd.read_csv(RESULTS / "incidents.csv").rename(
            columns={"day": "last_quote", "reason": "status"})
        actual = chosen.loc[chosen.status != "observed", expected.columns]
        pd.testing.assert_frame_equal(actual.reset_index(drop=True), expected)
        gross = (chosen.ending + chosen.reserved_cash) / (chosen.invested + chosen.reserved_cash)
        np.testing.assert_allclose(gross - 1, picks.gross_return, rtol=0, atol=1e-10)
        np.testing.assert_allclose(ledger.traded_units * ledger.trade_price.fillna(0),
                                   ledger.traded, atol=1e-9)
        np.testing.assert_allclose(ledger.units * ledger.end_price.fillna(0), ledger.ending)
        for r in check.itertuples():
            group = ledger[(ledger.model == r.model) & (ledger.year == r.year)]
            self.assertAlmostEqual(group.fee.sum(), r.fees)
            self.assertAlmostEqual(group.opening.sum() + r.cash_before, r.opening)
            self.assertAlmostEqual(group.ending.sum() + r.cash_after, r.closing)
            self.assertAlmostEqual(r.cash_before - group.traded.sum() - r.fees, r.cash_after)
            self.assertAlmostEqual(group.traded.abs().sum(), r.traded)
            self.assertAlmostEqual(r.fees, r.traded / 1000)


if __name__ == "__main__":
    unittest.main()
