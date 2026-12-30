"""Offline integrity checks for the research panel, learning and annual replay."""
import json
import unittest

import duckdb
import numpy as np
import pandas as pd

from lab import features, learn, replay
from strategy import DEFAULT_COST, LIMIT, PER_SECTOR


class PriceTiming(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        days = pd.bdate_range('2019-01-02', periods=265).strftime('%Y-%m-%d')
        names = [f'T{i:03d}' for i in range(254)]
        cls.signal, cls.entry, cls.end = days[252], days[253], days[-1]
        cls.members = pd.DataFrame({'date': cls.signal, 'entry': cls.entry, 'ticker': names})
        px = pd.DataFrame(100., index=days, columns=names)
        px['SPY'] = np.linspace(100, 200, len(px))
        px['T000'] = px.SPY * 3
        px.loc[cls.entry:, 'T001'] = 150.
        px.loc[cls.end, 'T001'] = 180.
        cls.px = px

    def month(self, px):
        return features.build_month(px, self.members, self.signal, self.end).set_index('ticker')

    def test_calendar_and_reference_price_signals(self):
        row = self.month(self.px).loc['T000']
        prices = self.px.T000.iloc[:253]
        self.assertAlmostEqual(row.p_ret252, prices.iloc[-1] / prices.iloc[0] - 1)
        self.assertAlmostEqual(row.p_skip252, prices.iloc[-22] / prices.iloc[0] - 1)
        self.assertAlmostEqual(row.p_sma63, prices.iloc[-1] / prices.iloc[-63:].mean() - 1)
        self.assertAlmostEqual(row.p_high126, 0.)
        self.assertAlmostEqual(row.p_draw252, 0.)
        self.assertAlmostEqual(row.p_win21, 1.)
        self.assertAlmostEqual(row.p_beta252, 1., places=4)
        self.assertAlmostEqual(row.spy_forward, self.px.SPY.iloc[-1] / self.px.SPY.iloc[253] - 1)
        self.assertAlmostEqual(self.month(self.px).at['T001', 'forward'], .20)
        with self.assertRaisesRegex(ValueError, 'same-day'):
            features.build_month(self.px, self.members.assign(entry=self.signal), self.signal)

    def test_history_gaps_remove_eligibility_but_future_gaps_only_censor(self):
        px = self.px.copy()
        px.iloc[0, 2] = np.nan
        px.iloc[120, 3] = 0.
        px.iloc[254, 4] = np.nan
        px.loc[self.end, 'T005'] = np.nan
        f = self.month(px)
        self.assertNotIn('T002', f.index)
        self.assertNotIn('T003', f.index)
        self.assertTrue(f.loc[['T004', 'T005'], 'forward'].isna().all())
        with self.assertRaisesRegex(ValueError, 'invalid history'):
            features.price_block(px.iloc[:252, :3], px.SPY.iloc[:252])
        with self.assertRaisesRegex(ValueError, 'invalid history'):
            features.price_block(px.iloc[:253, :4], px.SPY.iloc[:253])

    def test_future_changes_never_change_candidate_set_or_predictors(self):
        clean = self.month(self.px)
        changed = self.px.copy()
        changed.loc[self.entry:] = np.random.default_rng(10).uniform(
            5, 500, changed.loc[self.entry:].shape)
        changed.loc[self.entry, 'T000'] = np.nan
        altered = self.month(changed)
        self.assertTrue(pd.isna(altered.at['T000', 'forward']))
        self.assertNotEqual(clean.at['T001', 'forward'], altered.at['T001', 'forward'])
        pd.testing.assert_frame_equal(clean.filter(regex='^p_'), altered.filter(regex='^p_'))

    def test_archive_guards(self):
        row = {'ticker': 'A', 'date': '2019-12-30', 'entry': '2019-12-31',
               'filing_date': '2019-12-28', 'news_date': '2019-12-29',
               'n_tone': 3., 'f_roa': .05}
        screens = ['cpi_screen', 'production_screen', 'payroll_screen', 'unemployment_screen']
        row.update(dict.fromkeys(screens, '2019-12-01'))
        frame = pd.DataFrame([row])
        features.guard(frame)
        for col in screens + ['news_date', 'filing_date', 'entry']:
            with self.subTest(col=col), self.assertRaises(ValueError):
                features.guard(frame.assign(**{col: row['date']}))
        for invalid in (frame.assign(news_date=None), frame.assign(filing_date=None),
                        frame.assign(filing_date='2019-12-29'), pd.concat([frame, frame])):
            with self.assertRaises(ValueError):
                features.guard(invalid)


class ModelTiming(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Keep the database open only long enough to read the relevant audit fields.
        with duckdb.connect(str(features.STORE), read_only=True) as db:
            cls.panel = db.sql('''SELECT date,ticker,entry,outcome_day,forward,label,
                    cpi_screen,production_screen,payroll_screen,unemployment_screen,
                    news_date,n_tone,n_market_tone,filing_date,f_roa,f_sales_yoy,
                    v_book_float,p_ret21,m_vix
                    FROM panel ORDER BY date,ticker''').df()
            cls.training = db.sql('SELECT date,ticker FROM training ORDER BY date,ticker').df()

    def test_training_view_matches_purged_estimator_and_metadata(self):
        p = self.panel
        features.guard(p)
        actual = p[learn.mask_for(p, learn.TEST)]
        expected = p[(p.date >= learn.START) & (p.outcome_day < learn.TEST) & p.forward.notna()]
        pd.testing.assert_frame_equal(actual, expected)
        pd.testing.assert_frame_equal(self.training, actual[['date', 'ticker']].reset_index(drop=True))
        self.assertTrue((actual.entry < actual.outcome_day).all())
        self.assertLess(actual.outcome_day.max(), learn.TEST)
        info = json.loads((features.R / 'training.json').read_text())
        self.assertEqual(info['rows'], len(actual))
        self.assertEqual(info['latestOutcome'], actual.outcome_day.max())
        self.assertEqual(info['trainMonths'], actual.date.nunique())
        self.assertTrue(all(k.startswith(('p_', 'm_', 'f_', 'v_', 'n_')) for k in info['features']))

    def test_missing_outcomes_have_no_rank_and_do_receive_predictions(self):
        p = self.panel
        expected = p.groupby('date').forward.rank(pct=True) - .5
        pd.testing.assert_series_equal(p.label, expected, check_names=False)
        future = p[p.date >= learn.TEST]
        self.assertGreater(future.label.isna().sum(), 0)
        scores = pd.read_parquet(features.R / 'scores.parquet')
        joined = future.merge(scores, on=['date', 'ticker'], how='outer', validate='1:1',
                              indicator=True)
        self.assertTrue((joined._merge == 'both').all())
        model_cols = list(replay.MODELS)
        self.assertTrue(np.isfinite(joined[model_cols]).all().all())
        self.assertTrue(((joined[model_cols] >= 0) & (joined[model_cols] <= 1)).all().all())

    def test_validation_windows_do_not_train_on_overlapping_labels(self):
        p = self.panel
        validated = set()
        for train, valid in learn.folds(p):
            tr, va = p.loc[train], p.loc[valid]
            self.assertFalse((train & valid).any())
            self.assertTrue(tr.label.notna().all() and va.label.notna().all())
            self.assertLess(tr.outcome_day.max(), va.date.min())
            self.assertLess(va.outcome_day.max(), learn.TEST)
            self.assertEqual(va.date.nunique(), 12)
            self.assertFalse(validated.intersection(va.date))
            validated.update(va.date)
        self.assertEqual(len(validated), 48)

    def test_cross_sectional_scaling_and_ablation_columns(self):
        p = self.panel.iloc[:1000].copy()
        date = p.date.min()
        expected = learn.inputs(p[p.date == date])
        p.loc[p.date != date, 'p_ret21'] = 1e9
        p[['forward', 'label']] = 1e6
        x = learn.inputs(p)
        pd.testing.assert_frame_equal(expected, x.loc[p.date == date])
        self.assertTrue(np.isfinite(x).all().all())
        self.assertFalse(set(x).intersection({'label', 'forward', 'ticker', 'outcome_day', 'date'}))
        self.assertTrue((x.n_tone_missing == p.n_tone.isna()).all())
        self.assertTrue((x.loc[p.n_tone.isna(), 'n_tone'] == 0).all())
        self.assertTrue(np.allclose(x.m_vix, p.m_vix.fillna(0.)))
        for variant, prefix in learn.GROUPS.items():
            cols = learn.columns(x, variant)
            self.assertTrue(cols and all(c.startswith(prefix) for c in cols))
        self.assertEqual(learn.columns(x, 'price'), learn.columns(x, 'momentum'))
        self.assertFalse(any(c.startswith('n_') for c in learn.columns(x, 'no_news')))
        self.assertFalse(any(c.startswith('m_') for c in learn.columns(x, 'no_macro')))

    def test_ridge_never_uses_predictions_as_training_labels(self):
        p = self.panel.groupby('date').head(2).copy()
        in_sample = learn.mask_for(p, learn.TEST)
        predict = p.date >= learn.TEST
        x = learn.inputs(p)
        _, original = learn.fit_one('ridge', {}, x, p, in_sample, predict)
        p.loc[~in_sample, 'label'] = 1e6
        _, changed = learn.fit_one('ridge', {}, x, p, in_sample, predict)
        pd.testing.assert_series_equal(original, changed)

    def test_weighted_ranks_omit_control_models(self):
        dates = pd.Series(['a', 'a', 'b', 'b'])
        raw = pd.DataFrame({k: [3., 1., 9., 9.] for k in learn.ALGORITHMS})
        raw['ridge'] = [1., 2., 4., 2.]
        raw['sentiment'] = [1., 1., 1., 1.]
        weights = dict.fromkeys(learn.ALGORITHMS, 0.)
        weights.update(ridge=.25, xgb=.75)
        result = learn.score(raw, dates, weights)
        np.testing.assert_allclose(result.ensemble, [.875, .625, .8125, .6875])
        raw.sentiment = [1e9, 2e9, 3e9, 4e9]
        np.testing.assert_allclose(learn.score(raw, dates, weights).ensemble, result.ensemble)
        labels = pd.DataFrame({'date': dates, 'label': [1., 2., 1., 2.]})
        np.testing.assert_allclose(learn.ic(result.ensemble, labels), [-1., -1.])


class AnnualReplay(unittest.TestCase):
    @staticmethod
    def candidates():
        return pd.DataFrame({
            'ticker': list('ABCDEFG'), 'date': '2020-12-30', 'entry': '2020-12-31',
            'sector': ['Tech', 'Other', 'Tech', 'Tech', 'Health', 'Media', 'Energy'],
            'cik': ['1', '1', '2', '3', '4', '0', '0'],
            'ensemble': [10., 9., 8., 7., 6., 5., 5.],
            'forward': [np.nan, 3., 2., 3., 1., 0., 4.]})

    def test_caps_issuer_deduplication_stable_ties_and_no_outcome_filter(self):
        g = self.candidates()
        for size in (-1, 0, LIMIT + 1, 2.5, True):
            with self.assertRaises(ValueError):
                replay.choose(g, 'ensemble', size)
        picks = replay.choose(g.iloc[::-1], 'ensemble', LIMIT)
        self.assertEqual(picks.ticker.tolist(), ['A', 'C', 'E', 'F', 'G'])
        self.assertLessEqual(picks.sector.value_counts().max(), PER_SECTOR)
        self.assertTrue(pd.isna(picks.forward.iloc[0]))
        g.loc[0, 'date'] = '2019-12-30'
        with self.assertRaises(ValueError):
            replay.choose(g, 'ensemble')

    def test_single_family_eligibility(self):
        g = self.candidates()
        for k in ['sentiment', 'fundamental', 'value']:
            g[k] = g.ensemble
        for k in ['n_tone', 'n_tone_trailing', 'filing_date', 'v_book_float', 'v_sales_float',
                  'v_earnings_float']:
            g[k] = np.nan
        with self.assertRaises(ValueError):
            replay.choose(g, 'sentiment')
        g.loc[1, 'n_tone_trailing'] = 0.
        g.loc[4, 'n_tone'] = -1.
        g['filing_date'] = [None, None, '2020-10-01', None, None, None, None]
        g.loc[5, 'v_earnings_float'] = -.01
        self.assertEqual(replay.choose(g, 'sentiment').ticker.tolist(), ['B', 'E'])
        self.assertEqual(replay.choose(g, 'fundamental').ticker.tolist(), ['C'])
        self.assertEqual(replay.choose(g, 'value').ticker.tolist(), ['F'])

    def test_missing_entry_interior_terminal_and_failed_bank(self):
        dates = ['2023-04-26', '2023-04-27', '2023-04-28', '2023-05-01', '2023-05-02']
        px = pd.DataFrame({'FRC': [10., 8., 2., np.nan, np.nan],
                           'late': [np.nan, 10., 12., 14., 20.],
                           'gap': [20., np.nan, 25., 24., 24.],
                           'end': [20., 25., 30., np.nan, np.nan]}, index=dates)
        marks, incidents = replay.holding_path(px, px.columns)
        stress, _ = replay.holding_path(px, px.columns, stress=True)
        np.testing.assert_allclose(marks.late, 1.)
        np.testing.assert_allclose(marks.gap, [1., 1., 1.25, 1.2, 1.2])
        np.testing.assert_allclose(marks.FRC, [1., .8, .2, 0., 0.])
        np.testing.assert_allclose(marks.end, [1., 1.25, 1.5, 1.5, 1.5])
        np.testing.assert_allclose(stress.end, [1., 1.25, 1.5, 0., 0.])
        pd.testing.assert_series_equal(marks.gap, stress.gap)
        self.assertEqual({t for t, _, _ in incidents}, set(px))

    def test_entry_drift_rebalance_and_full_switch_costs(self):
        days = pd.Index(['2020-12-31', '2021-01-04', '2021-12-31', '2022-01-03',
                         '2022-12-30', '2023-01-03', '2023-12-29'])
        px = pd.DataFrame({'A': [1., 1., 2., 2., 2., 2., 2.], 'B': 1., 'C': 1.}, index=days)
        picks = {2021: pd.DataFrame({'entry': days[0], 'ticker': ['A', 'B']}),
                 2022: pd.DataFrame({'entry': days[2], 'ticker': ['A', 'B']}),
                 2023: pd.DataFrame({'entry': days[4], 'ticker': ['C']})}
        nav, incidents = replay.basket(px, days, picks)
        fee = DEFAULT_COST / 10000
        entry = 1 / (1 + fee)
        end1 = entry * 1.5
        # Holdings drift to two-thirds and one-third. Targeting half each trades
        # a third of the account. The next year sells both and buys C.
        end2 = end1 * (1 - fee / 3)
        end3 = end2 * (1 - fee) / (1 + fee)
        self.assertEqual(incidents, [])
        pd.testing.assert_index_equal(nav.index, days)
        np.testing.assert_allclose(nav, [1., entry, end1, end2, end2, end3, end3], atol=1e-12)
        self.assertAlmostEqual(replay.stats(nav)['ending'], 10000 * end3)
        self.assertAlmostEqual(replay.stats(nav)['drawdown'], end3 / end1 - 1)


if __name__ == '__main__':
    unittest.main()
