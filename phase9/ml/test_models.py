"""Offline timing, composition and score checks with generated data."""

import unittest

import numpy as np
import pandas as pd

from .models import FEATURES, FUND, PRICE, SPEC, _ranks, fit


def _fixture(last=2016, size=96):
    rng = np.random.default_rng(137)
    year = np.repeat(np.arange(2010, last + 1), size)
    i = np.arange(len(year)) % size
    symbols = [f"A{j:03d}" if j else f"NEW{y}" for j, y in zip(i, year)]
    panel = pd.DataFrame(rng.normal(size=(len(year), len(PRICE + FUND))), columns=PRICE + FUND)
    panel["year"] = year
    panel["ticker"] = symbols
    panel["date"] = [f"{y-1}-12-29" for y in year]
    panel["filing_date"] = [f"{y-1}-11-10" for y in year]
    outcomes = panel[["year", "ticker"]].copy()
    outcomes["spy"] = 0.06
    outcomes["net"] = 0.06 + 0.2 * panel.gain252 + 0.1 * panel.f_roa + rng.normal(0, 0.03, len(year))
    outcomes["unresolved"] = i == 1
    panel.loc[i == 1, PRICE + FUND] = np.nan
    panel.loc[i == 2, "gain63"] = np.inf
    return panel, outcomes


class RankingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.panel, cls.outcomes = _fixture()
        cls.scores, cls.folds, cls.metrics = fit(cls.panel, cls.outcomes)

    def test_complete_rosters_and_mature_history(self):
        self.assertEqual(self.scores.columns.tolist(), ["year", "ticker", *SPEC])
        expected = self.panel.loc[self.panel.year >= 2015, ["year", "ticker"]]
        expected = expected.sort_values(["year", "ticker"]).reset_index(drop=True)
        pd.testing.assert_frame_equal(self.scores[["year", "ticker"]], expected)
        self.assertEqual(len(SPEC), 15)
        self.assertTrue(np.isfinite(self.scores[list(SPEC)]).all().all())
        self.assertEqual(self.folds.train_end.tolist(), [2013, 2014])
        self.assertEqual(self.folds.train_n.tolist(), [4 * 95, 5 * 95])
        self.assertEqual(self.folds.scored_n.tolist(), [96, 96])
        self.assertEqual(self.folds.price_all_missing.tolist(), [1, 1])
        self.assertEqual(self.folds.fund_all_missing.tolist(), [1, 1])
        self.assertTrue((self.folds.label_cutoff < self.folds.date).all())
        self.assertEqual(len(self.metrics), 30)
        self.assertTrue(self.metrics.n.eq(95).all())
        self.assertTrue(self.metrics.loc[self.metrics.key == "both_ridge", "spearman"].gt(0.8).all())

    def test_future_and_unresolved_labels_never_affect_prediction(self):
        outcomes = self.outcomes.copy()
        outcomes.loc[outcomes.unresolved, "net"] = 999.0
        # As of December 2014 there are no completed 2014 or later returns.
        outcomes = outcomes[outcomes.year < 2014].sample(frac=1, random_state=5)
        available = self.panel[self.panel.year <= 2015].sample(frac=1, random_state=9)
        s, f, m = fit(available, outcomes)
        pd.testing.assert_frame_equal(s, self.scores[self.scores.year == 2015], check_exact=True)
        pd.testing.assert_frame_equal(f, self.folds.iloc[:1], check_exact=True)
        self.assertTrue(m.n.eq(0).all())
        self.assertTrue(m[["spearman", "auc"]].isna().all().all())

    def test_label_becomes_usable_only_two_years_later(self):
        changed = self.outcomes.copy()
        changed.loc[changed.year == 2014, "net"] *= -1
        changed.loc[changed.year >= 2015, "unresolved"] = True
        panel = self.panel.copy()
        panel["net"] = changed.net  # even accidental extra columns stay out
        panel["unresolved"] = changed.unresolved
        s, f, _ = fit(panel, changed)
        pd.testing.assert_frame_equal(s[s.year == 2015], self.scores[self.scores.year == 2015],
                                      check_exact=True)
        self.assertFalse(s[s.year == 2016].both_ridge.equals(self.scores[self.scores.year == 2016].both_ridge))
        self.assertEqual(f.train_n.tolist(), self.folds.train_n.tolist())

    def test_unavailable_and_inconsistent_dates_rejected(self):
        for name, date in [("date", "2015-01-02"), ("date", "2014-12-28"),
                           ("filing_date", "2014-12-30"), ("float_date", "2015-01-03")]:
            with self.subTest(field=name, date=date):
                panel = self.panel.copy()
                panel.loc[panel.index[panel.year == 2015][0], name] = date
                with self.assertRaises(ValueError):
                    fit(panel, self.outcomes)

    def test_ties_and_blends(self):
        values = pd.Series([2.0, 1.0, 1.0, np.nan, 3.0])
        np.testing.assert_allclose(_ranks(values), [0.625, 0.25, 0.25, np.nan, 0.875])
        for name in FEATURES:
            columns = [f"{name}_{m}" for m in ["ridge", "logit", "forest", "boost"]]
            np.testing.assert_allclose(self.scores[columns].mean(axis=1), self.scores[name + "_blend"])

    def test_duplicate_candidate_rejected(self):
        panel = pd.concat([self.panel, self.panel.iloc[:1]], ignore_index=True)
        with self.assertRaisesRegex(ValueError, "one dated candidate"):
            fit(panel, self.outcomes)

    def test_missing_training_year_rejected(self):
        without_2012 = self.outcomes[self.outcomes.year != 2012]
        with self.assertRaisesRegex(ValueError, "Missing training year"):
            fit(self.panel, without_2012)

    def test_missing_inputs_and_single_class(self):
        panel, outcomes = _fixture(last=2015)
        panel.loc[panel.year == 2015, PRICE + FUND] = np.nan
        outcomes["net"] = outcomes.spy
        scores, _, metrics = fit(panel, outcomes)
        self.assertTrue(scores[list(SPEC)].eq(0.5).all().all())
        self.assertTrue(metrics[["spearman", "auc"]].isna().all().all())


if __name__ == "__main__":
    unittest.main()
