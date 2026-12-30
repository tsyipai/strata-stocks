"""Independent checks of forecast availability, probabilities and stack attribution."""
import json
import unittest

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from threadpoolctl import threadpool_limits
from . import ml

class CalendarTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.z=ml.data()

    def test_future_mutation(self):
        # No label becoming available at or after the first signal may affect it.
        z=self.z.copy()
        cutoff='2010-12-30'
        for h in (1,3,6,12):
            later=(z[f'y_known{h}']>=cutoff)&z[f'y_ret{h}'].notna()
            z.loc[later,f'y_ret{h}']=-.87
            z.loc[later,f'y_spy{h}']=.71
        z.loc[z.date>cutoff,['x_f_earnings_yoy','x_vol21','i_net90','x_n_tone']]=.112
        z=z.loc[~((z.date>cutoff)&z.ticker.eq('AAPL'))]
        z['future']=999
        _,raw,folds,*_=ml.build(z.sample(frac=1.,random_state=14),stop=2011)
        old=pd.read_parquet(ml.OUT/'predictions.parquet')
        pd.testing.assert_frame_equal(old[old.date==cutoff],raw[raw.date==cutoff],check_exact=True)
        self.assertEqual(sum(folds.status=='cold_start'),8)

    def test_quarantine(self):
        z=ml.clean(self.z)
        for h in (1,3,6,12):
            flag=(z.ticker=='ARNC')&(z[f'y_end{h}']=='2020-03-31')
            self.assertEqual(self.z.loc[flag,f'y_ret{h}'].notna().sum(),1)
            self.assertTrue(z.loc[flag,f'y_ret{h}'].isna().all())
            self.assertEqual(self.z[f'y_ret{h}'].notna().sum()-z[f'y_ret{h}'].notna().sum(),1)

    def test_uncovered_neutral(self):
        z=self.z[self.z.date=='2010-12-30'].copy()
        z['i_available90']=0
        z['n_tone']=float('nan')
        x=ml.predictors(z)[0]['broad']
        z[['i_net90','i_officer90','i_direct90','i_dollar90','i_cluster90','x_n_tone']]=999
        np.testing.assert_array_equal(ml.predictors(z)[0]['broad'],x)

    def test_clock_boundary(self):
        p=self.z.head(3).copy()
        p['y_known3']=['2010-04-29','2010-04-30','2010-05-03']
        p['y_end3']='2010-03-31'
        p['y_ret3']=.1
        p['y_spy3']=0.
        val,_=ml.prior.cohort(p,(3,),'2010-04-30')
        self.assertEqual(list(val),[True,False,False])

    def test_artifacts_and_clocks(self):
        meta=json.loads((ml.OUT/'manifest.json').read_text())
        self.assertEqual(meta['source'],ml.sources())
        for f,h in meta['artifacts'].items():self.assertEqual(ml.digest(ml.OUT/f),h)
        x=ml.clean(self.z)
        scores=pd.read_parquet(ml.OUT/'scores.parquet')
        raw=pd.read_parquet(ml.OUT/'predictions.parquet')
        actual=x[x.date>='2010-12'].reset_index(drop=True)
        self.assertTrue(raw[ml.KEYS].equals(actual[ml.KEYS]) and scores[ml.KEYS].equals(raw[ml.KEYS]))
        self.assertTrue(raw[ml.MODEL_NAMES].ge(0).all().all() and raw[ml.MODEL_NAMES].le(1).all().all())
        pd.testing.assert_frame_equal(scores[ml.MODEL_NAMES],raw.groupby('date')[ml.MODEL_NAMES].rank(pct=True),check_exact=True)
        training=pd.read_csv(ml.OUT/'training.csv')
        self.assertEqual(len(training),600)
        self.assertTrue((training.available<training.cutoff).all())
        self.assertTrue((training.latest_end<training.cutoff).all())
        self.assertEqual(training.status.value_counts().to_dict(),{'fitted':360,'fixed':120,'stacked':112,'cold_start':8})
        self.assertTrue(training.months.between(6,108).all())
        for r in training[(training.year==2025)&training.model.str.endswith(('5','0'))].itertuples():
            h=ml.TASKS[r.task][2]
            ok=x.date.lt(r.cutoff)&x.entry.lt(r.cutoff)
            for k in h:
                ok &= x[f'y_known{k}'].lt(r.cutoff)&x[f'y_end{k}'].lt(r.cutoff)&x[f'y_ret{k}'].notna()&x[f'y_spy{k}'].notna()
            dates=x.loc[ok,'date'].drop_duplicates().tail(108)
            ok &= x.date.isin(dates)
            self.assertEqual(r.eligible_rows,ok.sum())
            self.assertEqual(r.stack_rows,(ok&x.date.ge('2010-12')).sum())


    def test_stacking_and_calibration(self):
        raw=pd.read_parquet(ml.OUT/'predictions.parquet')
        tr=pd.read_csv(ml.OUT/'training.csv')
        diag=pd.read_csv(ml.OUT/'diagnostics.csv').set_index('model')
        cal=pd.read_csv(ml.OUT/'calibration.csv')
        z=ml.clean(self.z)
        z=z[z.date>='2010-12'].reset_index(drop=True)
        with threadpool_limits(limits=1):
            for i,(_,_,h,_) in enumerate(ml.TASKS):
                ids=ml.MODEL_NAMES[i*5:i*5+5]
                X=raw[ids[:3]].to_numpy()
                np.testing.assert_allclose(X.mean(axis=1),raw[ids[3]],rtol=1e-12)
                for year in ml.YEARS:
                    item=tr[(tr.year==year)&(tr.model==ids[4])].iloc[0]
                    wt=np.array([item.w_base,item.w_disclosure,item.w_tree])
                    self.assertAlmostEqual(sum(wt),1.)
                    self.assertTrue(min(wt)>=0)
                    pick=z.date.str[:7].between(f'{year-1}-12',f'{year}-11')
                    np.testing.assert_allclose(X[pick]@wt,raw.loc[pick,ids[4]],atol=1e-13)
                    if year!=2025:continue
                    use=z.date.between(item.earliest,item.latest)
                    for k in h:
                        use &= z[f'y_known{k}'].lt(item.cutoff)&z[f'y_end{k}'].lt(item.cutoff)&z[f'y_ret{k}'].notna()
                    t=z.loc[use]
                    y=ml.response(i,t)
                    x=X[use]
                    w=1/t.groupby('date').date.transform('size').to_numpy()
                    def risk(b):
                        return np.average((y-x@b)**2,weights=w)+.00025*np.sum((b-1/3)**2)
                    opt=minimize(risk,[1/3]*3,method='SLSQP',bounds=[(0.,1.)]*3,
                        constraints=[dict(type='eq',fun=lambda b:sum(b)-1)],options={'ftol':1e-13})
                    self.assertTrue(opt.success)
                    self.assertAlmostEqual(opt.fun,risk(wt),places=10)
                known=ml.prior.eligible(z,h,'2026-01-01')
                y=ml.response(i,z[known])
                for key in ids:
                    f=raw.loc[known,key].to_numpy()
                    c=cal[cal.model==key]
                    self.assertEqual(c.n.sum(),len(f))
                    self.assertAlmostEqual(np.average(c.actual,weights=c.n),y.mean())
                    self.assertAlmostEqual(np.average(c.predicted,weights=c.n),f.mean())
                    self.assertAlmostEqual(diag.at[key,'error'],np.mean((f-y)**2))

    def test_outcomes(self):
        t=self.z.head(4).copy()
        t['y_ret1']=[-.02,.06,.05,.50]
        t['y_ret3']=[.15,.03,.08,.2]
        t['y_ret6']=[.09,.04,.10,.30]
        t['y_spy1']=t['y_spy3']=t['y_spy6']=.05
        t['sector']='One'
        for i,target in enumerate([[1,0,1,1],[0,0,1,1],[0,0,0,1],[0,0,0,1],
                                   [1,1,1,1],[1,1,1,1],[0,0,1,1],[0,0,1,0]]):
            np.testing.assert_array_equal(ml.response(i,t),target)

if __name__=='__main__':unittest.main()

