"""Independent label, clock and scoring checks on the released forecast files."""
import json
import unittest

import numpy as np
import pandas as pd
from scipy.special import expit,logit
from threadpoolctl import threadpool_limits

from .models import ROOT,KEYS,MODELS,CAL,history,fit_maps,ml,earlier
from .run import plan,OUT,digest
from .evaluate import intervals


class Study(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.z=history()
        cls.raw=pd.read_parquet(OUT/'raw.parquet')
        cls.issued=pd.read_parquet(OUT/'issued.parquet')
        cls.scored=pd.read_parquet(OUT/'scored.parquet')
        cls.maps=pd.read_csv(OUT/'calibration.csv')
        cls.metrics=pd.read_csv(OUT/'metrics.csv')
        cls.d=cls.z[cls.z.year>=2011].merge(cls.raw,on=KEYS,validate='1:1')

    def test_manifest(self):
        self.assertEqual(plan(),json.loads((OUT/'plan.json').read_bytes()))
        for filename,expected in json.loads((OUT/'manifest.json').read_bytes()).items():
            self.assertEqual(digest((OUT/filename).read_bytes()),expected)

    def test_reference(self):
        ref=pd.read_parquet(ROOT/'phase5/models/predictions.parquet',columns=KEYS+['m26'])
        pd.testing.assert_frame_equal(ref[KEYS],self.raw[KEYS])
        np.testing.assert_allclose(1-ref.m26,self.raw.control,rtol=0,atol=1e-10)
        self.assertEqual(len(self.raw),88090)
        self.assertTrue(self.issued[KEYS].equals(self.z.loc[self.z.year>=2016,KEYS].reset_index(drop=True)))

    def test_clocks(self):
        z=self.z
        cols=['entry','date','y_end1','y_end3','y_known1','y_known3']
        complete=z[cols+['y_ret1','y_ret3','y_spy1','y_spy3']].notna().all(axis=1)
        latest=pd.to_datetime(z[cols].max(axis=1))
        for table,window in [(pd.read_csv(OUT/'annual.csv'),108),(self.maps,60)]:
            for cut,rows in table.groupby('cutoff'):
                valid=complete & (latest<pd.Timestamp(cut))
                if window==60:
                    valid &= z.year>=2011
                d=z.date[valid]
                d=d[d.isin(d.unique()[-window:])]
                self.assertTrue((rows['last']==d.max()).all())
                self.assertTrue((rows['first']==d.min()).all())
                self.assertTrue((rows.rows==len(d)).all())
                self.assertTrue((rows.months==d.nunique()).all())
                self.assertTrue((rows.latestKnown<cut).all())
                self.assertTrue((rows.latestEnd<cut).all())
                if window==60:
                    self.assertEqual(set(rows.model),set(CAL))
                    self.assertGreaterEqual(d.nunique(),48)
        self.assertEqual(self.maps.cutoff.nunique(),120)

    def test_unseen_outcomes(self):
        # Change every unreleased return, including signals awaiting final outcomes.
        cut='2022-04-28'
        poisoned=self.d.copy()
        unreleased=self.d[['date','y_known1','y_known3','y_end1','y_end3']].max(axis=1)>=cut
        # Preserve the deliberately missing ARNC return, which predates the cutoff.
        for col in ['y_ret1','y_ret3']:
            poisoned.loc[unreleased & self.d[col].notna(),col]=-1.
        pd.testing.assert_frame_equal(earlier(poisoned,cut),earlier(self.d,cut))
        poisoned.loc[poisoned.date>=cut,['control','regime']]=.999
        with threadpool_limits(limits=1):
            a,_=fit_maps(self.d,cut)
            b,_=fit_maps(poisoned,cut)
        for m in CAL:
            np.testing.assert_allclose(a[m],b[m],atol=1e-12,rtol=0)
        self.assertEqual(earlier(self.d,'2022-03-30').date.max(),'2021-11-29')
        self.assertEqual(earlier(self.d,cut).date.max(),'2021-12-30')

    def test_quarantine(self):
        d=self.d
        pos=d.index[(d.ticker=='ARNC') & (d.date=='2019-12-30')][0]
        self.assertTrue(pd.isna(d.loc[pos,'y_ret3']))
        self.assertNotIn(pos,earlier(d,'2022-04-28').index)

    def test_delayed_row(self):
        d=self.d
        pos=d.index[(d.ticker=='CTXS') & (d.date=='2022-06-29')][0]
        self.assertEqual(d.loc[pos,'y_end3'],'2022-09-30')
        self.assertEqual(d.loc[pos,'y_known3'],'2022-10-03')
        self.assertNotIn(pos,earlier(d,'2022-10-03').index)
        self.assertIn(pos,earlier(d,'2022-10-04').index)

    def test_maps(self):
        p=self.issued
        for name,src in CAL.items():
            c=self.maps[self.maps.model==name].set_index('cutoff')
            self.assertTrue(c.slope.ge(.05).all())
            for schedule in ['','_annual']:
                date=p.date if not schedule else p.groupby('year').date.transform('min')
                cf=c.reindex(date).reset_index(drop=True)
                z=cf.intercept+cf.slope*logit(p[src])+cf.stress*p.stress+cf.vol*np.log(p.spy_vol/.15).clip(-1,1)
                np.testing.assert_allclose(expit(z),p[name+schedule],rtol=0,atol=2e-14)
            np.testing.assert_array_equal(p.groupby('date')[src].rank(),p.groupby('date')[name].rank())

    def test_labels(self):
        z=self.z[self.z.year>=2016]
        for h in [1,3]:
            z=z[(z[f'y_known{h}']<'2026-01-01')&(z[f'y_end{h}']<'2026-01-01')
                &z[f'y_ret{h}'].notna()&z[f'y_spy{h}'].notna()]
        self.assertTrue(z[KEYS].reset_index(drop=True).equals(self.scored[KEYS]))
        np.testing.assert_array_equal((z.y_ret1<=-.07)|(z.y_ret3<=-.12),self.scored.event)
        np.testing.assert_array_equal((z.y_spy1<=-.05)|(z.y_spy3<=-.10),self.scored.decline)
        self.assertEqual(self.issued.date.nunique(),120)
        self.assertEqual(self.scored.date.nunique(),118)
        self.assertEqual(self.scored[self.scored.year==2022].event.sum(),2167)

    def test_detector(self):
        d=self.scored[self.scored.year>=2021].drop_duplicates('date')
        odds=pd.crosstab(d.stress,d.decline)
        self.assertEqual(odds.values.tolist(),[[38,3],[14,3]])
        self.assertEqual(d[d.year==2022].stress.sum(),10)

    def test_metrics(self):
        a=self.scored[self.scored.year>=2021]
        for label,d in [('main',a),('2022',a[a.year==2022]),('outside2022',a[a.year!=2022]),
                        ('declines',a[a.decline]),('stress',a[a.stress==1])]:
            tab=self.metrics[self.metrics['sample']==label].set_index('model')
            for name in MODELS:
                actual=d.event.to_numpy()
                p=d[name].to_numpy()
                risk=np.average(np.square(p-actual))
                self.assertAlmostEqual(tab.loc[name,'brier'],risk,places=13)
                self.assertAlmostEqual(tab.loc[name,'reduction'],1-risk/np.mean((d.control-d.event)**2),places=13)
                self.assertAlmostEqual(tab.loc[name,'bias'],(p-actual).mean(),places=13)
        r=pd.read_csv(OUT/'results.csv')
        np.testing.assert_allclose(intervals(a),r[['lowAdjusted','low95','high95','highAdjusted']],atol=1e-12,rtol=0)

if __name__=='__main__':
    unittest.main()
