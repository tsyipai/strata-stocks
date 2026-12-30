"""Signal-only tests. No realized outcomes or portfolio returns are read."""

from hashlib import sha256
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

from . import policies as rules
from .ml.models import FUND, PRICE, SPEC


def _panel(n):
    tickers = pd.Index([f"A{i:02d}" for i in range(n)], name="ticker")
    x = pd.DataFrame(0.0, index=tickers, columns=FUND + PRICE)
    x["issuer_id"] = [f"issuer{i}" for i in range(n)]
    x["sector"] = [f"sector{i // 5}" for i in range(n)]
    return x


def _pct(values):
    """Count strictly smaller values plus half the ties, omitting missing inputs."""
    a = np.array(values, dtype=float)
    n = np.isfinite(a).sum()
    return np.array([((a < x).sum() + 0.5 * (a == x).sum()) / n
                     if np.isfinite(x) else np.nan for x in a])


class RegisterTests(unittest.TestCase):
    def test_full_grid(self):
        d = rules.registry()
        self.assertEqual(d.family.value_counts().to_dict(),
                         dict(E=50, Q=40, V=40, R=40, C=30, M=30))
        self.assertTrue(d.index.is_unique)
        for family, rows in d.groupby("family"):
            self.assertEqual(list(rows.index), [f"{family}{i:03d}" for i in range(1, len(rows) + 1)])
            for _, group in rows.groupby("core"):
                if family == "C":
                    self.assertEqual(list(zip(group.names, group.weight)), [
                        (10, "equal"), (15, "equal"), (20, "equal"),
                        (10, "inverse vol"), (20, "inverse vol"), (20, "sector cap"),
                    ])
                else:
                    confirms = [""] if family == "M" else [
                        "12–1 momentum", "ROA", "Low accruals", "Sales growth", "Low volatility"]
                    self.assertEqual(list(zip(group.confirm, group.names)),
                                     [(c, n) for c in confirms for n in (10, 20)])
        self.assertEqual(set(d.loc[d.family == "M", "core"]), set(SPEC))

    def test_snapshot_timing_and_issuer_partitions(self):
        panel = rules.read_panel()
        d = pd.to_datetime(panel.date)
        self.assertTrue(d.dt.month.eq(12).all())
        self.assertTrue((d.dt.year + 1 == panel.year).all())
        self.assertTrue(panel.groupby("year").date.nunique().eq(1).all())
        age = (d - pd.to_datetime(panel.filing_date)).dt.days
        self.assertTrue(age.dropna().ge(2).all())
        self.assertFalse(panel.loc[age.isna(), FUND].notna().any().any())
        expected = panel.issuer_id.map(lambda s: int.from_bytes(sha256(s.encode()).digest(), "big") % 10)
        np.testing.assert_array_equal(panel.bucket, expected)
        self.assertTrue(panel.groupby("issuer_id").bucket.nunique().eq(1).all())
        self.assertEqual(set(expected), set(range(10)))

    def test_training_partition_and_through_boundary(self):
        p = pd.DataFrame([(y, f"K{b}", b) for y in range(2010, 2018) for b in range(10)],
                         columns=["year", "ticker", "bucket"])
        fake = p[["year", "ticker"]].assign(net=0.0, spy=0.0, unresolved=False)
        fake.loc[p.bucket < 4, "net"] = 333
        fake.loc[p.year > 2015, "net"] = 777
        expected = p.loc[(p.year <= 2015) & (p.bucket >= 4)]
        scores = expected.loc[expected.year == 2015, ["year", "ticker"]].assign(price_ridge=0.5)
        with patch.object(rules, "fit", return_value=(scores, None, None)) as estimator:
            result, _, _ = rules.train(p, fake, through=2015)
        panel, labels = estimator.call_args.args
        self.assertEqual(len(panel), 36)
        self.assertEqual(len(labels), 36)
        self.assertTrue(labels.net.eq(0).all())
        self.assertTrue(panel.bucket.ge(4).all())
        self.assertTrue(result.year.eq(2015).all())
        self.assertEqual(set(result.bucket), set(range(4, 10)))


class SignalTests(unittest.TestCase):
    def test_sector_fallback_and_direction(self):
        x = _panel(9)
        x["sector"] = ["A"] * 3 + ["B"] * 3 + ["Unknown"] * 3
        x["skip21"] = [0, 3, 4, 2, 1, np.nan, 20, 21, 22]
        x["gain126"] = np.arange(9)
        x["vol126"] = x.skip21
        x["f_accruals"] = x.skip21
        scores = rules.factors(x)
        # B has three rows but only two observations. Unknown always uses the pool.
        medians = np.array([3] * 3 + [3.5] * 6)
        np.testing.assert_allclose(scores["Sector-relative momentum"], _pct(x.skip21 - medians))
        np.testing.assert_allclose(scores["Sector and six-month gain"],
                                   (_pct(medians) + _pct(x.gain126)) / 2)
        for factor in ["Low volatility", "Low accruals"]:
            np.testing.assert_allclose(scores[factor], _pct(-x.skip21))

    def test_neutral_fill_and_missing_core(self):
        x = _panel(4)
        x["f_earnings_accel"] = [np.nan, np.nan, -4, 3]
        x["f_earnings_yoy"] = [np.nan, 1, 2, np.nan]
        x["skip21"] = [100, 90, np.nan, np.nan]
        scores = rules.factors(x)
        np.testing.assert_allclose(scores["Earnings trend"], [np.nan, 0.375, 0.5, 0.625])
        w = rules.allocate(x, rules.registry().loc[["E001", "E021"]])
        np.testing.assert_allclose(w.E001, [0, 0, 0.1, 0.1])
        np.testing.assert_allclose(w.E021, [0, 0.1, 0.1, 0.1])

    def test_two_to_one_tie_at_cutoff_uses_ticker(self):
        x = _panel(11)
        x["f_earnings_accel"] = [2, 4, 8, 10, 3, 5, 1, 7, 6, 9, 11]
        x["skip21"] = [4, 2, 3, 7, 11, 8, 6, 9, 10, 1, 5]
        # Both fields permute 1..11. A00 and A06 tie on 2*rank(core)+rank(confirm).
        exact = 2 * x.f_earnings_accel + x.skip21
        expected = exact.sort_values(ascending=False, kind="stable").index[:10]
        w = rules.allocate(x, rules.registry().loc[["E001"]])
        self.assertEqual(set(w.index[w.E001 > 0]), set(expected))

    def test_equal_weights_sector_cap_and_single_share_class(self):
        x = _panel(25)
        x.loc["A01", "issuer_id"] = x.loc["A00", "issuer_id"]
        w = rules.allocate(x, rules.registry().loc[["C001", "C002", "C003", "C006"]])
        for key, n in zip(w, (10, 15, 20, 20)):
            picks = w[key] > 0
            self.assertEqual(picks.sum(), n)
            self.assertTrue(x.loc[picks].issuer_id.is_unique)
            np.testing.assert_allclose(w.loc[picks, key], 1 / n)
            self.assertTrue(picks.A00)
            self.assertFalse(picks.A01)
        self.assertEqual(x.loc[w.C006 > 0].sector.value_counts().max(), 4)
        with self.assertRaises(ValueError):
            rules.allocate(x.iloc[::-1], rules.registry())

    def test_inverse_vol_floor_fallback_and_idle_slots(self):
        x = _panel(4)
        x["vol126"] = [0, 0.1, 0.2, np.nan]
        w = rules.allocate(x, rules.registry().loc[["C004", "C005"]])
        raw = np.array([10, 10, 5, 1 / 0.30])
        for key, n in (("C004", 10), ("C005", 20)):
            np.testing.assert_allclose(w[key], raw / raw.sum() * 4 / n)

    def test_future_coverage_fields_do_not_change_allocations(self):
        x = _panel(33)
        rng = np.random.default_rng(158)
        x[FUND + PRICE] = rng.normal(size=(len(x), len(FUND + PRICE)))
        x["vol126"] = x.vol126.abs()
        x[list(SPEC)] = rng.random((len(x), len(SPEC)))
        d = rules.registry()
        expected = rules.allocate(x, d)
        x["unresolved"] = rng.random(len(x)) < 0.5
        x["net"] = rng.normal(size=len(x))
        x["entry_available"] = rng.random(len(x)) < 0.5
        pd.testing.assert_frame_equal(rules.allocate(x, d), expected, check_exact=True)
        np.testing.assert_array_equal((expected > 0).sum(), d.names)
        np.testing.assert_allclose(expected.sum(), 1.0)


if __name__ == "__main__":
    unittest.main()
