"""Offline regression tests for the historical study."""
import json
import unittest
import numpy as np
import pandas as pd
from .compare import (HERE,ROOT,OUT,TESTS,KEY,hashes,delayed,digest,impute,
                      inputs,ml,resample)

class Comparison(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a=pd.read_parquet(OUT/'forecasts.parquet')
        cls.z=ml.clean(ml.data())
        cls.metrics=pd.read_csv(OUT/'metrics.csv')
        cls.results=pd.read_csv(OUT/'results.csv').set_index('group')

    def test_evidence(self):
        plan=json.loads((OUT/'plan.json').read_bytes())
        self.assertEqual(plan['hashes'],hashes())
        self.assertEqual(plan['features'],TESTS)
        for k,expected in json.loads((OUT/'manifest.json').read_bytes()).items():
            self.assertEqual(digest((OUT/k).read_bytes()),expected)
        diag=HERE/'diagnostics'
        m=json.loads((diag/'manifest.json').read_bytes())
        self.assertEqual(digest((OUT/'plan.json').read_bytes()),m['plan'])
        self.assertEqual(digest((HERE/'diagnostics.py').read_bytes()),m['script'])
        self.assertEqual(digest((HERE/'surprise/calendar.parquet').read_bytes()),m['calendar'])
        for k,expected in m['outputs'].items():
            self.assertEqual(digest((diag/k).read_bytes()),expected)

    def test_label_and_reference(self):
        z=self.z
        sample=z[z.date.str[:7].between('2020-12','2025-11')].copy()
        for h in [1,3]:
            sample=sample[(sample[f'y_known{h}']<'2026-01-01')&(sample[f'y_end{h}']<'2026-01-01')
                          &sample[f'y_ret{h}'].notna()&sample[f'y_spy{h}'].notna()]
        self.assertTrue(sample[KEY].reset_index(drop=True).equals(self.a[KEY]))
        actual=sample.y_ret1.le(-.07)|sample.y_ret3.le(-.12)
        np.testing.assert_array_equal(self.a.event,actual)
        control=pd.read_parquet(ROOT/'phase5/models/predictions.parquet',columns=KEY+['m26'])
        joined=self.a.merge(control,on=KEY,how='left',validate='1:1')
        np.testing.assert_allclose(1-joined.m26,joined.reference,rtol=0,atol=1e-10)

    def test_training(self):
        z=self.z
        for row in pd.read_csv(OUT/'folds.csv').itertuples():
            self.assertLess(row.latestOutcome,row.cutoff)
            self.assertEqual(row.cutoff,self.a.loc[self.a.year==row.year,'date'].min())
            mask=(z.date>=row.first)&(z.date<row.cutoff)&(z.entry<row.cutoff)
            for h in [1,3]:
                mask &= (z[f'y_known{h}']<row.cutoff)&(z[f'y_end{h}']<row.cutoff)
                mask &= z[f'y_ret{h}'].notna()&z[f'y_spy{h}'].notna()
            self.assertEqual(mask.sum(),row.rows)
            self.assertEqual(z.date[mask].nunique(),108)

    def test_delay(self):
        dates=['2020-12-20','2021-01-21','2021-03-20','2021-04-22','2021-05-28']
        x=pd.DataFrame(dict(date=dates,security=['s','s','s','r','r'],ticker='a',
                            start_date=['one']*4+['two'],value=range(5)))
        v=delayed(x,['value']).value
        self.assertEqual(v.dropna().to_dict(),{1:0.})

    def test_only_past_imputation(self):
        data=np.array([[1.],[np.nan],[3.],[2000.],[np.nan]])
        train=np.arange(len(data))<3
        a,b=impute(data,train,~train)
        self.assertEqual(a[1,0],2)
        self.assertEqual(b[1,0],2)

    def test_coverage(self):
        for mode,block in inputs(self.z).items():
            aligned=self.a[KEY].merge(pd.concat([self.z[KEY],block],axis=1),how='left',on=KEY,validate='1:1')
            for group,fields in TESTS.items():
                expected=aligned[fields].notna().all(axis=1)
                np.testing.assert_array_equal(expected,self.a[f'{mode}_{group}_seen'])

    def test_matched_loss(self):
        for row in self.metrics.itertuples():
            a=self.a if row.period=='pooled' else self.a[self.a.year==int(row.period)]
            key='reference' if row.group=='reference' else row.mode+'_'+row.group
            def mse(k):
                return np.average(np.square(a[k].values-a.event.values))
            self.assertEqual(len(a),row.rows)
            self.assertAlmostEqual(mse(key),row.brier,places=13)
            self.assertAlmostEqual(1-mse(key)/mse('reference'),row.reduction,places=13)

    def test_intervals(self):
        ci=resample(self.a)
        np.testing.assert_allclose(ci,self.results[['low99','low95','high95','high99']],rtol=0,atol=1e-12)
        for row in self.results.itertuples():
            self.assertEqual(row.passes,row.low99>0 and row.delayedReduction>0 and row.improvedYears>=3)

if __name__=='__main__':
    unittest.main()
