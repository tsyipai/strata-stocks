"""Offline, synthetic checks of the three forecast targets and their timing."""
import unittest
from unittest.mock import Mock, patch

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

from lab import target_data as td
from lab import targets as t


class Outcomes(unittest.TestCase):
    day, entry, end = '2020-12-30', '2020-12-31', '2021-12-31'

    def setUp(self):
        self.calendar = pd.Index([self.day, self.entry, '2021-02-01', '2021-04-01',
                                  '2021-06-01', '2021-08-02', '2021-12-30', self.end,
                                  '2022-01-03'])
        names = ['GAIN', 'TIE', 'GAP', 'HALT', 'EXIT', 'NOENTRY', 'NOEND', 'ZERO']
        self.p = pd.DataFrame(dict(date=self.day, entry=self.entry, ticker=names),
                              index=[81, 32, 53, 87, 56, 30, 14, 22])
        self.market = pd.DataFrame(100., index=self.calendar, columns=names+['SPY'])
        self.market.loc[self.end] = 110.
        self.market['GAIN'] = [999., 100., 150., 75., 100., 104., 109., 120., 2.]
        self.market.loc[self.calendar[2:4], 'GAP'] = np.nan
        self.market.loc[self.calendar[2:5], ['HALT', 'EXIT']] = np.nan
        self.market.loc['2021-08-02':, 'EXIT'] = np.nan
        self.market.loc[self.entry,'NOENTRY'] = np.nan
        self.market.loc[self.end,'NOEND'] = np.nan
        self.marks = self.market.copy()
        self.marks.loc['2021-08-02':,'EXIT'] = 135.
        self.marks.loc[self.entry,'NOENTRY'] = 100.
        self.marks.loc[self.end,'ZERO'] = 0.
        self.events = pd.DataFrame([dict(ticker='EXIT',effective='2021-08-02',
                                         filed='2022-01-03', stop_before='9999-12-31')])

    def outcomes(self):
        z = td.realized(self.p, self.market, self.marks, self.events)
        pd.testing.assert_frame_equal(z[['date','ticker','entry']], self.p[['date','ticker','entry']])
        return z.set_index('ticker')

    def test_exact_execution_horizon_benchmark_and_drawdown(self):
        z = self.outcomes()
        self.assertTrue(z.end.eq(self.end).all())
        self.assertAlmostEqual(z.at['GAIN','spy'], .10)
        self.assertAlmostEqual(z.at['GAIN','total'], .20)
        self.assertAlmostEqual(z.at['GAIN','loss'], .50)
        self.assertEqual(z.at['GAIN','beat'], 1.)
        self.assertEqual(z.at['TIE','beat'], 0.)
        self.assertEqual(z.at['ZERO','loss'], 1.)
        self.assertEqual(z.at['ZERO','total'], -1.)
        self.assertEqual(z.at['GAIN','available'], self.end)

    def test_two_endpoints_do_not_imply_a_drawdown_label(self):
        z = self.outcomes()
        self.assertEqual(z.at['GAP','status'], 'endpoints')
        self.assertEqual(z.at['GAP','missing_sessions'], 2)
        self.assertAlmostEqual(z.at['GAP','total'], .10)
        self.assertTrue(pd.isna(z.at['GAP','loss']))
        bad = z.loc[['HALT','NOENTRY','NOEND']]
        self.assertTrue(bad.status.eq('unresolved').all())
        self.assertTrue(bad[['beat','total','loss']].isna().all().all())

    def test_settlement_cannot_create_an_entry_or_accelerate_disclosure(self):
        row = self.outcomes().loc['EXIT']
        self.assertEqual(row.status,'settled')
        self.assertEqual(row.available,'2022-01-03')
        self.assertAlmostEqual(row.total,.35)
        self.assertTrue(pd.isna(row.loss))
        self.events.loc[0,'filed']='2021-08-03'
        self.assertEqual(self.outcomes().at['EXIT','available'],self.end)
        self.market.loc[self.entry,'EXIT']=np.nan
        self.assertTrue(pd.isna(self.outcomes().at['EXIT','total']))

    def test_old_security_cannot_cross_reuse_or_be_bought_after_settlement(self):
        self.events.loc[0,'stop_before']=self.end
        self.assertEqual(self.outcomes().at['EXIT','status'],'unresolved')
        self.events.loc[0,['effective','stop_before']]=[self.entry,'9999-12-31']
        self.assertEqual(self.outcomes().at['EXIT','status'],'unresolved')
        # The old cash event has no effect on a new use of the symbol.
        self.events.loc[0,['effective','filed','stop_before']]=['2018-01-02','2018-01-03',self.entry]
        self.marks['EXIT']=self.marks['GAIN']
        self.assertEqual(self.outcomes().at['EXIT','status'],'observed')

    def test_unmatured_rows_remain_in_order_and_disputed_windows_are_censored(self):
        pending = pd.DataFrame([dict(date='2021-12-30',entry=self.end,ticker='GAIN')],index=[90])
        self.p=pd.concat([pending,self.p])
        with patch.object(td,'DISPUTED',{'TIE':['2021-04-01']}):
            z=self.outcomes()
        self.assertTrue(z.iloc[0][['end','total','loss','beat']].isna().all())
        self.assertEqual(z.at['TIE','status'],'unresolved')
        self.assertTrue(z.loc['TIE',['total','loss','beat']].isna().all())

    def test_bad_execution_day_and_impossible_loss(self):
        self.p['entry']=self.day
        with self.assertRaises(ValueError):
            self.outcomes()
        self.p['entry']=self.entry
        self.marks.at[self.end,'GAIN']=-1.
        with self.assertRaises(ValueError):
            self.outcomes()

    def test_rename_preserves_scale_and_never_turns_cash_into_a_quote(self):
        dates=pd.bdate_range('2022-01-03','2023-08-31').strftime('%Y-%m-%d')
        start='2022-06-01'
        prices=pd.DataFrame({'NEW':100.+np.sin(np.arange(len(dates))), 'OLD':np.nan},index=dates)
        prices.loc[dates<start,'OLD']=prices.NEW*2
        marks=prices.copy()
        prices.at[start,'NEW']=np.nan
        ids=pd.DataFrame(dict(ticker=['OLD','NEW'],start=['2000-01-01',start],end=[start,''],cik=[9,9]))
        with patch.object(td,'LINKS',[('OLD','NEW',start)]),patch.object(td.pd,'read_csv',return_value=ids):
            market,nav,audit=td.link_symbols(prices,marks)
            self.assertEqual(audit.ratio.item(),2.)
            self.assertTrue(pd.isna(market.at[start,'OLD']))
            self.assertAlmostEqual(nav.at[start,'OLD'],2*marks.at[start,'NEW'])
            self.assertTrue(pd.isna(market.at['2023-06-02','OLD']))
            self.assertTrue(pd.isna(marks.at[start,'OLD']))
            broken=prices.copy()
            broken.at['2022-05-27','NEW']*=1.1
            with self.assertRaises(ValueError):
                td.link_symbols(broken,marks)
            ids.loc[1,'cik']=17
            with self.assertRaises(ValueError):
                td.link_symbols(prices,marks)


def history():
    # Nontrivial cross sections let each estimator fit several leaves.
    ends=pd.date_range('2010-12-31','2021-12-31',freq='ME').repeat(12)
    ids=np.tile(np.arange(12),len(ends)//12)
    z=pd.DataFrame(dict(date=(ends-pd.Timedelta(days=1)).strftime('%Y-%m-%d'),
                        entry=ends.strftime('%Y-%m-%d'),
                        end=(ends+pd.offsets.MonthEnd(12)).strftime('%Y-%m-%d'),
                        ticker=[f'T{i}' for i in ids],total=(ids-3)/10,
                        beat=(ids>4).astype(float),loss=(12-ids)/15))
    z['available']=z.end
    return pd.DataFrame({'p_ret21':ids/10}),z


def prior_years():
    return pd.DataFrame([dict(year=y,date=f'{y-1}-12-29',end=f'{y}-12-31',
                              available=f'{y}-12-31',raw_prob=p,beat=b)
                         for y in range(2016,2023) for p,b in [(0.,0.),(.4,1.),(.6,0.),(1.,1.)]])


class Training(unittest.TestCase):
    cut='2021-12-31'

    def test_latest_108_months_require_maturity_and_publication_strictly_before_fit(self):
        _,z=history()
        z.loc[z.date.eq('2020-11-29')&z.ticker.eq('T0'),'available']=self.cut
        mask=t.fit_mask(z,self.cut)
        used=z[mask]
        self.assertEqual(used.date.nunique(),108)
        self.assertEqual(used.date.min(),'2011-12-30')
        self.assertEqual(used.end.max(),'2021-11-30')
        self.assertEqual(len(used),108*12-1)
        self.assertTrue((used.available<self.cut).all())
        self.assertTrue((used.end<self.cut).all())

    def test_rejects_short_duplicate_reversed_and_misaligned_history(self):
        x,z=history()
        for bad in [z.iloc[:47*12],pd.concat([z,z.iloc[-1:]]),z.assign(entry=z.end)]:
            with self.assertRaises(ValueError):
                t.fit_mask(bad,self.cut)
        with self.assertRaises(ValueError):
            t.fit(x.iloc[::-1],z,self.cut,pd.DataFrame())
        with self.assertRaises(ValueError):
            t.fit(x,z.assign(loss=np.nan),self.cut,pd.DataFrame())

    def test_unavailable_outcomes_cannot_change_the_three_fitted_models(self):
        x,z=history()
        z.loc[z.ticker=='T2','loss']=np.nan
        z.loc[z.ticker=='T3','available']=self.cut
        mask=t.fit_mask(z,self.cut)
        first=t.fit(x,z,self.cut,pd.DataFrame())
        z.loc[~mask,['total','loss','beat']]=[10.,.99,0.]
        second=t.fit(x,z,self.cut,pd.DataFrame())
        self.assertEqual(first['summary'],second['summary'])
        self.assertEqual(first['summary']['terminal_rows'],108*11)
        self.assertEqual(first['summary']['risk_rows'],108*10)
        self.assertAlmostEqual(first['summary']['upside_base'],z.loc[mask,'total'].quantile(.8))
        self.assertEqual(first['high'].get_params()['objective'],'quantile')
        self.assertEqual(first['high'].get_params()['alpha'],.8)
        self.assertIsNone(first['calibrator'])
        for key in ('beat','high','draw'):
            self.assertEqual(first[key].booster_.model_to_string(),second[key].booster_.model_to_string())

    def test_calibration_uses_only_the_last_three_known_annual_folds(self):
        prior=prior_years()
        prior.loc[prior.year.eq(2020)&prior.raw_prob.eq(.6),'available']=self.cut
        prior.loc[prior.year.eq(2019)&prior.raw_prob.eq(0.),'beat']=np.nan
        cal,years=t.calibrate(prior,self.cut)
        self.assertEqual(years,[2018,2019,2020])
        expected=prior[prior.year.isin(years)&prior.available.lt(self.cut)&prior.beat.notna()]
        logits=t.logit(expected.raw_prob)
        self.assertTrue(np.isfinite(logits).all())
        reference=LogisticRegression(C=.25,max_iter=500).fit(logits,expected.beat)
        np.testing.assert_allclose(cal.predict_proba(logits),reference.predict_proba(logits))
        self.assertEqual(t.calibrate(prior,'2018-12-31'),(None,[]))
        self.assertEqual(t.calibrate(pd.DataFrame(),self.cut),(None,[]))
        prior.loc[prior.year==2019,'date']=self.cut
        with self.assertRaises(ValueError):
            t.calibrate(prior,self.cut)


class Forecasts(unittest.TestCase):
    def setUp(self):
        i=np.arange(30)
        self.g=pd.DataFrame(dict(date='2020-12-30',entry='2020-12-31',
            ticker=[f'T{n:02d}' for n in i],name='Example',issuer_id=[f'I{n}' for n in i],
            security_id=[f'S{n}' for n in i],historical_sector=[f'H{n//4}' for n in i],
            sector='today',classification_date='2020-11-20',filing_date='2020-11-20',
            accession='example',news_date='2020-12-15'),index=i+50)
        self.x=pd.DataFrame({'p_ret21':i},index=self.g.index)
        self.bundle=dict(protocol=t.P,features=list(self.x),summary={'cutoff':'2020-12-30'},
                         beat=Mock(),high=Mock(),draw=Mock(),calibrator=None)
        prob=(i+1)/31.
        self.bundle['beat'].predict_proba.return_value=np.column_stack([1-prob,prob])
        self.bundle['high'].predict.return_value=np.linspace(-1.5,1.,len(i))
        self.bundle['draw'].predict.return_value=np.linspace(-.1,1.1,len(i))

    def test_whitelist_and_feature_timing(self):
        features=pd.DataFrame({name:np.arange(len(self.g),dtype=float) for name in t.FEATURES
                               if not name.endswith('_missing')},index=self.g.index)
        stamps={f'{name}_screen':'2020-12-01' for name in ['cpi','unemployment','production','payroll']}
        full=self.g.join(features).assign(**stamps)
        x=t.matrix(full)
        self.assertEqual(list(x),t.FEATURES)
        self.assertFalse(set(x)&{'beat','loss','total','end','available','historical_sector'})
        altered=full.assign(total=500.,beat=1.,loss=.5,m_future=123.,p_future=123.,sector='changed')
        pd.testing.assert_frame_equal(t.matrix(altered),x)
        for field,day in [('news_date','2020-12-30'),('filing_date','2020-12-29'),
                          ('payroll_screen','2020-12-31'),('entry','2020-12-30')]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                t.matrix(full.assign(**{field:day}))

    def test_rank_weighting_clipping_and_calibrated_probability(self):
        frame=t.predict(self.g,self.x,self.bundle)
        self.assertTrue(frame.sector.equals(self.g.historical_sector))
        self.assertTrue(frame.beat_prob.equals(frame.raw_prob))
        self.assertEqual(frame.upside.min(),-1.)
        self.assertEqual((frame.downside.min(),frame.downside.max()),(0.,1.))
        expected=50*frame.beat_prob.rank(pct=True)+25*frame.upside.rank(pct=True)
        expected+=25*(-frame.downside).rank(pct=True)
        np.testing.assert_allclose(frame.score,expected)
        cal,_=t.calibrate(prior_years(),'2020-12-30')
        calibrated=t.predict(self.g,self.x,dict(self.bundle,calibrator=cal))
        np.testing.assert_allclose(calibrated.beat_prob,cal.predict_proba(t.logit(frame.raw_prob))[:,1])
        np.testing.assert_allclose(calibrated.raw_prob,frame.raw_prob)

    def test_issuer_and_sector_limits_deterministic_ties_and_missing_ids(self):
        g=self.g.assign(score=1.,sector=self.g.historical_sector)
        g.loc[54,'issuer_id']=g.loc[50,'issuer_id']
        g.loc[55,'security_id']=None
        g.loc[56,'issuer_id']=''
        rank=t.select(g.sample(frac=1.,random_state=73)).reindex(g.index)
        chosen=g.loc[rank.notna()]
        self.assertEqual(sorted(rank.dropna()),list(range(1,13)))
        self.assertTrue(chosen.issuer_id.is_unique)
        self.assertLessEqual(chosen.sector.value_counts().max(),2)
        self.assertEqual(g.loc[rank.idxmin(),'ticker'],'T00')
        self.assertTrue(rank.loc[[52,53,54,55,56]].isna().all())
        pd.testing.assert_series_equal(rank,t.select(g))

    def test_invalid_decision_or_insufficient_diversification_fails_closed(self):
        g=self.g.assign(score=1.,sector=self.g.historical_sector)
        for bad in [pd.concat([g,g.iloc[:1]]),g.assign(score=np.inf),g.assign(sector='one'),
                    g.assign(issuer_id='one'),g.assign(date=g.date.mask(g.index==50,'2021-01-31'))]:
            with self.assertRaises(ValueError):
                t.select(bad)

    def test_model_schema_and_information_cutoff(self):
        for group,x,bundle in [
            (self.g,self.x.iloc[::-1],self.bundle),
            (self.g,self.x.assign(f_extra=1.),self.bundle),
            (self.g,self.x,dict(self.bundle,protocol={})),
            (self.g.assign(date='2020-12-29'),self.x,self.bundle),
            (self.g.assign(classification_date='2021-01-01'),self.x,self.bundle)]:
            with self.assertRaises(ValueError):
                t.predict(group,x,bundle)
        self.bundle['high'].predict.return_value[:]=np.nan
        with self.assertRaises(ValueError):
            t.predict(self.g,self.x,self.bundle)

    def test_paper_date_and_minimum_coverage_checked_before_loading(self):
        from lab.prepare_paper import SIGNAL,ENTRY
        with patch.object(t.joblib,'load') as load:
            for g in [self.g,self.g.assign(date=SIGNAL,entry=ENTRY)]:
                with self.assertRaises(ValueError):
                    t.paper_predictions(g)
            load.assert_not_called()


if __name__=='__main__':
    unittest.main()
