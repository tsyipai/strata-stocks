"""Independent checks on the forecast study, including the sealed procedure."""
import json
import unittest
import pandas as pd
import numpy as np
from lab.ledger import reconstruct
from lab.targets import OUT,PROTOCOL,sources,digest,HEADS,fit_mask
from lab import target_paper as live

class Review(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.picks=pd.read_csv(OUT/'picks.csv')
        cls.daily=pd.read_csv(OUT/'daily.csv',index_col='date')
        cls.fits=json.loads((OUT/'manifest.json').read_text())

    def test_chronology_and_files(self):
        report=self.fits
        self.assertEqual(report['sources'],sources())
        self.assertEqual(report['protocol_sha256'],digest(PROTOCOL))
        for name,expected in report['artifacts'].items():self.assertEqual(digest(OUT/name),expected)
        z=pd.read_parquet(OUT/'outcomes.parquet')
        self.assertEqual([r['year'] for r in report['fits']],list(range(2016,2028)))
        for fit in report['fits']:
            self.assertEqual(digest(OUT/('model-%s.joblib'%fit['year'])),fit['model_sha256'])
            self.assertLess(fit['through'],fit['cutoff'])
            self.assertLess(fit['available'],fit['cutoff'])
            self.assertTrue(all(y<fit['year']-1 for y in fit['calibration_years']))
            rows=z[fit_mask(z,fit['cutoff'])]
            self.assertEqual(rows.total.count(),fit['terminal_rows'])
            self.assertEqual(rows.loss.count(),fit['risk_rows'])
            self.assertFalse(rows.loc[rows.loss.notna(),'missing_sessions'].ne(0).any())
            self.assertLessEqual(rows.date.nunique(),108)
        if (live.DEST/'manifest.json').exists():
            self.assertEqual(live.manifest()['files']['lab/results/targets/model-2027.joblib'],report['fits'][-1]['model_sha256'])

    def test_no_new_picks_from_measuring_results(self):
        g=pd.read_parquet(OUT/'rolling.parquet')
        f=pd.read_parquet(OUT/'fixed.parquet')
        self.assertEqual(g.year.max(),2026)
        self.assertEqual(f.year.min(),2021)
        pd.testing.assert_frame_equal(f[f.year==2021],g[g.year==2021].reset_index(drop=True))
        self.assertFalse({'total','loss','end','beat','spy'}&set(g))
        self.assertTrue(g.beat_prob.between(0,1).all())
        self.assertTrue(g.downside.between(0,1).all())
        for (_,year),group in self.picks.groupby(['model','year']):
            self.assertEqual(group.ticker.nunique(),12)
            self.assertEqual(group.issuer_id.nunique(),12)
            self.assertEqual(group.security_id.nunique(),12)
            self.assertLessEqual(group.sector.value_counts().max(),2)
            self.assertTrue(group.classification_date.fillna('').le(group.date).all())
            self.assertTrue(group.signal.lt(group.entry).all())
        chosen=g[(g.year>=2021)&g.selected_rank.notna()].sort_values(['year','selected_rank'])
        main=self.picks[self.picks.model=='blend']
        self.assertEqual(chosen.ticker.tolist(),main.ticker.tolist())
        np.testing.assert_allclose(chosen[HEADS],main[HEADS])
        self.assertFalse(self.picks.status.str.contains('held flat|stale sale').any())

    def test_independent_forecast_errors(self):
        scores=pd.read_csv(OUT/'validation.csv').set_index('period').loc['2021–2025']
        forecasts=pd.read_csv(OUT/'forecasts.csv').query('2021<=year<=2025')
        self.assertEqual(len(forecasts),2483)
        self.assertEqual(forecasts.beat.count(),2467)
        self.assertEqual(forecasts.loss.count(),2465)
        self.assertAlmostEqual(scores.brier,((forecasts.beat_prob-forecasts.beat)**2).mean())
        self.assertAlmostEqual(scores.rmse,np.sqrt(((forecasts.downside-forecasts.loss)**2).mean()))
        e=forecasts.total-forecasts.upside
        self.assertAlmostEqual(scores.pinball,.8*e.clip(lower=0).mean()-.2*e.clip(upper=0).mean())
        self.assertLess(scores.brier,scores.prior_brier)
        self.assertGreater(scores.brier,scores.raw_brier)
        self.assertEqual(len(pd.read_csv(OUT/'recovered.csv')),562)

    def test_independent_annual_account(self):
        # Dollars held in inherited positions reduce both sales and purchases.
        # Cash takeovers are not charged an extra sale at the next rebalance.
        prev={}
        account=10000.
        for year,g in self.picks.query("model=='blend' and year<=2025").groupby('year'):
            cost=0.
            for _ in range(12):
                unit=(account-cost)/12
                common=sum(min(prev.get(t,0.),unit) for t in g.ticker)
                cost=.001*(sum(prev.values())+12*unit-2*common)
            unit=(account-cost)/12
            self.assertTrue(g.total.notna().all())
            values=dict(zip(g.ticker,unit*(1+g.total)))
            account=sum(values.values())
            prev={k:v for k,v in values.items() if k!='ATVI'}
            self.assertAlmostEqual(self.daily.loc[str(year)+'-01-01':str(year)+'-12-31','blend'].iloc[-1],account)
        self.assertAlmostEqual(account,14523.228839,places=5)

    def test_cash_component_in_successor_turnover(self):
        q=pd.DataFrame({'X':[20.,22.,22.,22.],'Y':[10.,10.,10.,10.]},
                       index=['2020-12-31','2021-06-30','2021-12-31','2022-12-30'])
        p=pd.DataFrame({'model':'x','ticker':['X','Y'],'trade':['2020-12-31','2021-12-31'],'year':[2021,2022]})
        deal=pd.DataFrame([dict(effective='2021-06-30',ticker='X',action='stock',successor='Y',
                                cash_component=4.,reference_adjusted=20.,last_raw=40.)])
        ledger,a,nav=reconstruct(q,p,settlements=deal)
        self.assertAlmostEqual(a.iloc[1].cash_before,(10000/1.001)/20*2)
        self.assertAlmostEqual(a.iloc[1].fees,a.iloc[1].cash_before/1.001*.001)
        self.assertAlmostEqual(nav.x.iloc[-1],a.iloc[0].closing-a.iloc[1].fees)

