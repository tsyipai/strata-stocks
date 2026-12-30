"""Integrity of the reviewed annual fits, source data and merger ledger."""
import json,unittest,warnings
from lab.walk import prices,OUT,D,R,training_mask,PROTOCOL,digest,selection,build_panel
from lab.learn import inputs,ALGORITHMS
from lab.realized import ACTIONS
from lab.price_review import reviewed_prices
from lab.ledger import reconstruct
from lab.replay import basket
import numpy as np
import pandas as pd
import joblib

class TrainingAudit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.protocol=json.loads(PROTOCOL.read_text())
        cls.manifest=json.loads((OUT/'manifest.json').read_text())
        cls.market,cls.values=prices()
        cls.data,cls.z,cls.members=build_panel(cls.market,cls.values)
        cls.matrix=inputs(cls.data)
        cls.orders=pd.read_csv(OUT/'orders.csv')
        cls.forecasts=pd.read_csv(OUT/'forecasts.csv')

    def test_01_source_integrity(self):
        self.assertEqual(digest(PROTOCOL),self.manifest['protocol'])
        for filename,hashed in self.manifest['source_hashes'].items():
            self.assertEqual(digest(D/filename),hashed)
        pd.testing.assert_frame_equal(self.z,pd.read_parquet(OUT/'labels.parquet'))

    def test_02_matching_horizons(self):
        for start,g in self.z[self.z.end.notna()].groupby('entry'):
            end=g.end.unique().item()
            self.assertEqual(end[:7],str(int(start[:4])+1)+start[4:7])
            j=self.market.index.get_loc(end)
            self.assertNotEqual(self.market.index[j+1][:7],end[:7])
            self.assertTrue((g.available>=g.end).all())
        self.assertTrue(self.z.loc[self.z.status=='pending','target'].isna().all())
        self.assertTrue(self.z.loc[self.z.status=='unknown exit','target'].isna().all())

    def test_03_strict_cutoffs(self):
        for record in self.manifest['fits']:
            cut=record['signal']
            tr=training_mask(self.z,cut)&self.z.target.notna()
            self.assertEqual(int(tr.sum()),record['rows'])
            self.assertLess(self.z.loc[tr,'available'].max(),cut)
            self.assertEqual(self.z.loc[tr,'end'].max(),record['last_outcome'])
            self.assertEqual(self.market.index[self.market.index.get_loc(cut)+1],record['entry'])
        one=self.z[self.z.end.notna()].iloc[:1]
        self.assertFalse(training_mask(one,one.available.iloc[0]).any())

    def test_04_reproduce_annual_ranks_with_future_removed(self):
        for record in self.manifest['fits']:
            cut=record['signal']
            path=OUT/('model-'+str(record['year'])+'.joblib')
            self.assertEqual(digest(path),record['model_sha256'])
            with warnings.catch_warnings():
                warnings.simplefilter('ignore',DeprecationWarning)
                fit=joblib.load(path)
            self.assertEqual(fit['signal'],cut)
            keep=self.data.date<=cut
            dates=self.data.loc[keep]
            z=self.z.loc[keep].copy()
            z.loc[z.available.isna()|(z.available>=cut),['observed_return','target']]=np.nan
            _,g,picks,_,_=selection(dates,z,inputs(dates),cut,self.protocol,fit['models'])
            expected=self.forecasts[self.forecasts.date==cut].set_index('ticker')
            for k in ALGORITHMS+['ensemble']:
                np.testing.assert_allclose(g.set_index('ticker')[k],expected[k],atol=1e-10,rtol=0)
            recorded=self.orders[(self.orders.year==record['year'])&(self.orders.model=='annual')]
            self.assertEqual(picks.ticker.tolist(),recorded.ticker.tolist())
            self.assertLessEqual(len(picks),20)
            self.assertLessEqual(picks.sector.value_counts().max(),2)
            self.assertFalse(picks.cik.duplicated().any())

    def test_05_original_prices_are_protected(self):
        original=pd.read_parquet(D/'quotes.parquet')
        self.assertLess(original.GCI.pct_change(fill_method=None)['2015-06-29'],-.60)
        self.assertGreater(self.market.GCI.pct_change(fill_method=None)['2015-06-29'],0.)
        self.assertTrue(self.market.JCI.loc[:'2016-09-02'].isna().all())
        self.assertTrue(self.market.LSI.isna().all())
        original.at['2015-06-29','GCI']=1.
        with self.assertRaisesRegex(ValueError,'mismatch'):reviewed_prices(original)

    def test_06_actual_consideration(self):
        self.assertEqual(len(ACTIONS),8)
        for a in ACTIONS.itertuples():
            self.assertTrue(a.source.startswith('https://www.sec.gov/Archives/edgar/data/'))
            price=a.per_share*(float(a.unadjusted_close) if a.action=='stock' else 1)
            self.assertAlmostEqual(self.values.at[a.effective,a.ticker],price,places=5)
            self.assertTrue(self.market.loc[self.market.index>a.effective,a.ticker].isna().all())
        self.assertAlmostEqual(self.values.at['2022-12-30','INFO']/self.values.at['2022-02-28','INFO'],
            self.market.at['2022-12-30','SPGI']/self.market.at['2022-02-28','SPGI'])
        self.assertEqual(self.values.at['2023-12-29','ATVI'],95.)

    def test_07_merger_proceeds_are_cash_without_spurious_sell(self):
        original=pd.read_csv(R/'picks.csv')
        _,yearly,nav=reconstruct(self.values,original[original.model=='ensemble'],settlements=ACTIONS)
        self.assertGreater(yearly.loc[yearly.year==2024,'cash_before'].iloc[0],0)
        self.assertTrue(nav.notna().all().all())
        self.assertAlmostEqual(nav.ensemble['2025-12-31'],pd.read_csv(OUT/'test.csv',index_col=0).loc['repriced','ending'])

    def test_08_annual_ledger_agrees_with_independent_backtest(self):
        orders=self.orders[self.orders.model=='annual']
        choices={year:g.rename(columns={'trade':'entry'}) for year,g in orders.groupby('year')}
        curve,events=basket(self.market,self.market.index[self.market.index>='2020-12-31'],choices)
        self.assertEqual(events,[])
        daily=pd.read_csv(OUT/'daily.csv',index_col='date')
        np.testing.assert_allclose(curve*10000,daily.annual,rtol=0,atol=1e-7)
        self.assertTrue((daily[['spy','qqq']].iloc[0]==10000).all())

    def test_09_selection_and_outcome_availability_are_separate(self):
        forecasts=self.forecasts.merge(self.z[['date','ticker','target']],on=['date','ticker'],validate='1:1')
        self.assertGreater(len(forecasts[(forecasts.year<2026)&forecasts.target.isna()]),0)
        self.assertFalse(forecasts.ensemble.isna().any())
        self.assertTrue(forecasts[forecasts.year==2026].target.isna().all())
        self.assertFalse(any(k in self.matrix for k in ['label','end','available','outcome_day','target','observed_return','sector','ticker']))

    def test_10_initial_fit_and_control_share_predictions(self):
        a=self.orders.query("year==2021 and model=='annual'").ticker
        f=self.orders.query("year==2021 and model=='fixed'").ticker
        self.assertEqual(a.tolist(),f.tolist())
        cases=pd.read_csv(OUT/'missing_scenarios.csv')
        merge=cases.merge(self.forecasts,on=['date','ticker'],validate='1:1')
        np.testing.assert_allclose(merge.known,merge.lgb,rtol=0,atol=1e-9)

if __name__=='__main__':unittest.main()
