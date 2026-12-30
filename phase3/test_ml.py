"""Training clock, contamination, objective definition and numerical replay checks."""
import json
import unittest
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits
from . import ml


class Training(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=pd.read_parquet(ml.INPUT).sort_values(ml.KEYS).reset_index(drop=True)

    def test_all_labels_strictly_prior(self):
        """Unavailable outcomes, later features and row order cannot change 2011 scores."""
        z=self.data.copy()
        cut='2010-12-30'
        for h in (1,3,6,12):
            late=z['y_known'+str(h)]>=cut
            z.loc[late,'y_ret'+str(h)]=-.88
            z.loc[late,'y_spy'+str(h)]=.782
        z.loc[z.date>='2011-12','x_vol126']=.01
        z['future']=9999.
        scores,raw,windows,*_=ml.build(self.data,years=[2011])
        redone,raw2,windows2,*_=ml.build(z.sample(frac=1.,random_state=3),years=[2011])
        for a,b in [(scores,redone),(raw,raw2),(windows,windows2)]:
            pd.testing.assert_frame_equal(a,b,check_exact=True)
        self.assertTrue(windows.cutoff.eq(cut).all())
        self.assertEqual(windows.months.min(),6)
        self.assertEqual(windows.months.max(),11)
        self.assertEqual(len(windows),25)

    def test_peer_transform_with_delayed_observation(self):
        df=self.data.head(100).copy()
        df['sector']='Synthetic'
        df['date']='2009-12-24'
        df['y_ret3']=np.arange(100)/100
        df['y_known3']='2010-04-01'
        df['y_end3']='2010-03-31'
        df.loc[99,'y_known3']='2010-05-01'
        o=ml.OBJECTIVES[0]
        ok,_=ml.prior.cohort(df,o.horizons,'2010-05-01')
        self.assertEqual(ok.sum(),99)
        self.assertAlmostEqual(ml.response(o,df[ok])[50],.01)
        ok2,_=ml.prior.cohort(df,o.horizons,'2010-05-02')
        self.assertEqual(ok2.sum(),100)
        self.assertAlmostEqual(ml.response(o,df[ok2])[50],.005)

    def test_targets_are_distinct_and_finite(self):
        self.assertEqual(ml.MODEL_NAMES,[f'p{k:02}' for k in range(1,26)])
        t=self.data[self.data.date.str.startswith('2018')].dropna(
            subset=['y_ret1','y_ret3','y_ret6'])
        values=[]
        for o in ml.OBJECTIVES:
            y=ml.response(o,t)
            self.assertTrue(np.isfinite(y).all() and len(np.unique(y))>1)
            if o.binary:self.assertEqual(set(y),{0.,1.})
            self.assertFalse(any(np.array_equal(y,a) for a in values))
            values.append(y)
            w=ml.weights(o,t)
            self.assertAlmostEqual(w.mean(),1.)
            self.assertTrue((w>0).all())
            if o.weight=='equal_month':
                totals=pd.Series(w,index=t.index).groupby(t.date).sum()
                self.assertLess(totals.std(),1e-9)

    def test_numerical_target_rules(self):
        t=self.data.iloc[:4].copy()
        t['x_mom']=[.1,.3,.5,.95]
        t['y_ret1']=[-.05,.02,.10,.05]
        t['y_ret3']=[-.30,.051,.10,.05]
        t['y_ret6']=[-.30,.051,.10,.05]
        for h in (1,3,6):
            t['y_spy'+str(h)]=.05
        val=lambda i:ml.response(ml.OBJECTIVES[i-1],t)
        np.testing.assert_array_equal(val(5),[0.,0.,1.,0.])
        np.testing.assert_array_equal(val(14),[0.,1.,1.,1.])
        np.testing.assert_array_equal(val(16),[0.,0.,1.,1.])
        np.testing.assert_allclose(val(10),[-.7,.001,.05,0.])
        np.testing.assert_allclose(val(20),[-.35,-.03,.05,0.])



class Stored(unittest.TestCase):
    def test_locked_scores(self):
        state=json.loads((ml.OUT/'manifest.json').read_text())
        self.assertEqual(state['source'],ml.sources())
        for name,h in state['artifacts'].items():
            self.assertEqual(h,ml.digest(ml.OUT/name))
        scores=pd.read_parquet(ml.OUT/'scores.parquet')
        raw=pd.read_parquet(ml.OUT/'predictions.parquet')
        keys=pd.read_parquet(ml.INPUT,columns=ml.KEYS)
        keys=keys[keys.date>='2010-12'].sort_values(ml.KEYS).reset_index(drop=True)
        self.assertEqual(len(keys),88090)
        self.assertEqual(list(scores),ml.KEYS+ml.MODEL_NAMES)
        self.assertTrue(keys.equals(raw[ml.KEYS]) and keys.equals(scores[ml.KEYS]))
        target=raw.groupby('date')[ml.MODEL_NAMES].rank(pct=True)
        pd.testing.assert_frame_equal(target,scores[ml.MODEL_NAMES],check_exact=True)
        windows=pd.read_csv(ml.OUT/'training.csv')
        self.assertEqual(len(windows),375)
        self.assertTrue(windows.status.eq('fitted').all())
        self.assertTrue((windows.available<windows.cutoff).all())
        self.assertTrue((windows.latest_end<windows.cutoff).all())
        self.assertTrue(windows.months.between(6,108).all())

    def test_independent_industry_ridge(self):
        """Recover 2025 p01 by solving weighted normal equations directly."""
        keys=['date','entry','ticker','sector','y_ret3','y_end3','y_known3','y_spy3']
        z=pd.read_parquet(ml.INPUT,columns=keys+ml.CORE).sort_values(['date','ticker'])
        cutoff=z.loc[z.date.str.startswith('2024-12'),'date'].min()
        eligible=z[['entry','date','y_end3','y_known3']].lt(cutoff).fillna(False).all(axis=1)
        eligible&=z.y_ret3.notna()&z.y_spy3.notna()
        candidates=sorted(z.date[eligible].unique())[-108:]
        train=eligible&z.date.isin(candidates)
        test=z.date>=cutoff
        y=z[train].groupby(['date','sector']).y_ret3.transform('median')
        y=(z.loc[train,'y_ret3']-y).clip(-.5,.5).to_numpy()
        w=1./z[train].groupby('date').ticker.transform('size').to_numpy()
        w=w/w.mean()
        matrix=z[ml.CORE]-z.groupby(['date','sector'])[ml.CORE].transform('mean')
        x=matrix.loc[train].to_numpy()
        xt=matrix.loc[test].to_numpy()
        with threadpool_limits(limits=1):
            mu=np.average(x,axis=0,weights=w)
            sd=np.sqrt(np.average((x-mu)**2,axis=0,weights=w))
            x=(x-mu)/sd
            xt=(xt-mu)/sd
            a=x.T@(x*w[:,None])+.02*len(x)*np.eye(x.shape[1])
            b=x.T@(w*(y-np.average(y,weights=w)))
            expected=np.average(y,weights=w)+xt@np.linalg.solve(a,b)
        raw=pd.read_parquet(ml.OUT/'predictions.parquet',columns=ml.KEYS+['p01'])
        actual=raw.loc[raw.date>=cutoff]
        self.assertTrue(actual[ml.KEYS].reset_index(drop=True).equals(z.loc[test,ml.KEYS].reset_index(drop=True)))
        np.testing.assert_allclose(actual.p01,expected,rtol=1e-10,atol=1e-10)


if __name__=='__main__':
    unittest.main()

