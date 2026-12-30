"""Target clocks, technical checks and a separate solution of a gated expert model."""
import json
import unittest

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from . import ml


class Forecasts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=pd.read_parquet(ml.INPUT).sort_values(ml.KEYS).reset_index(drop=True)

    def test_future_contamination(self):
        """Change every outcome unavailable at the first cutoff and all later-year states."""
        z=self.data.copy()
        cut='2010-12-30'
        for h in (1,3,6,12):
            late=z['y_known'+str(h)]>=cut
            z.loc[late,'y_ret'+str(h)]=-.95
            z.loc[late,'y_spy'+str(h)]=.85
        z.loc[z.date>='2011-12',ml.MARKET]=.03
        z.loc[z.date>='2011-12','x_f_sales_yoy']=.02
        z['future']=999
        a=ml.build(self.data,years=[2011])
        b=ml.build(z.sample(frac=1.,random_state=73),years=[2011])
        for k in (0,1,2,5,6):
            pd.testing.assert_frame_equal(a[k],b[k],check_exact=True)
        self.assertTrue(a[2].cutoff.eq(cut).all())
        self.assertTrue(a[5].latest_gate_label.lt(cut).all())
        self.assertEqual(len(a[2]),30)

    def test_time_local_experts(self):
        """Future states and membership during a forecast year cannot enter the first decision."""
        z=self.data.copy()
        first='2010-12-30'
        z.loc[z.date>first,ml.MARKET]=.85
        z=z[~((z.date>first)&z.ticker.eq('AAPL'))]
        scores,raw,*_=ml.build(z,years=[2011],objectives=ml.OBJECTIVES[:6])
        name=ml.KEYS+ml.MODEL_NAMES[:6]
        saved=pd.read_parquet(ml.OUT/'predictions.parquet',columns=name)
        pd.testing.assert_frame_equal(raw[raw.date==first],saved[saved.date==first],check_exact=True)

    def test_label_formulas(self):
        t=self.data.iloc[:4].copy()
        t['y_ret1']=[-.01,.03,.10,.05]
        t['y_ret3']=[-.20,.031,.09,.05]
        t['y_ret6']=[-.30,.063,.21,.15]
        for h in (1,3,6):
            t['y_spy'+str(h)]=.05
        y=lambda i:ml.response(ml.OBJECTIVES[i-1],t)
        np.testing.assert_allclose(y(13),[-.20,.03,.09,.05])
        np.testing.assert_allclose(y(18),[-.008**3,0,0,0])
        np.testing.assert_allclose(y(19),[0,1,1,1])
        np.testing.assert_allclose(y(20),[0,0,1,0])
        np.testing.assert_allclose(y(24),[0,1,0,0])
        np.testing.assert_allclose(y(16),[0,0,np.log(1.09/1.1),0])

    def test_delayed_observations(self):
        z=self.data.head(5).copy()
        z['y_known3']='2010-04-01'
        z['y_end3']='2010-03-31'
        z['y_known6']='2010-07-01'
        z['y_end6']='2010-06-30'
        z['y_ret3']=z['y_ret6']=.1
        z['y_spy3']=z['y_spy6']=.03
        z.loc[2,'y_known3']='2010-08-01'
        ok,n=ml.prior.cohort(z,(3,6),'2010-08-01')
        self.assertEqual(n,1)
        self.assertEqual(ok.tolist(),[True,True,False,True,True])

    def test_gated_model_by_normal_equations(self):
        """Independently solve both stock specialists and the monthly signal for 2025."""
        z=self.data
        features=json.loads((ml.OUT/'manifest.json').read_text())['features']
        months=z.groupby('date')[features['market']].first()
        cut=months.index[-12]
        train=(z.date<cut)&(z.entry<cut)&(z.y_end3<cut)&(z.y_known3<cut)&z.y_ret3.notna()&z.y_spy3.notna()
        days=z.loc[train,'date'].drop_duplicates().iloc[-108:]
        train&=z.date.isin(days)
        test=z.date>=cut
        def fit(x,y,w,alpha,xt):
            w=w/w.mean()
            mu=np.average(x,axis=0,weights=w)
            sd=np.sqrt(np.average((x-mu)**2,axis=0,weights=w))
            x=(x-mu)/sd
            xt=(xt-mu)/sd
            avg=np.average(y,weights=w)
            a=x.T@(w[:,None]*x)+np.eye(x.shape[1])*alpha*len(w)
            b=x.T@(w*(y-avg))
            return avg+xt@np.linalg.solve(a,b)
        with threadpool_limits(limits=1):
            monthly=(.5+months.x_market/.2).clip(0,1).rolling(3).mean().shift(-3)
            gate=fit(months.loc[days].to_numpy(),monthly.loc[days].to_numpy(),np.ones(len(days)),.5,
                     months.iloc[-12:].to_numpy()).clip(0,1)
            mass=z.loc[test,'date'].map(pd.Series(gate,index=months.index[-12:])).to_numpy()
            tilts=z.loc[train,'date'].map(monthly).to_numpy()
            w=1/z[train].groupby('date').ticker.transform('size').to_numpy()
            target=(z.y_ret3-z.y_spy3).clip(-.5,.5)
            x=z[features['stocks']].to_numpy()
            model=lambda q:fit(x[train],target[train].to_numpy(),w*q,.02,x[test])
            estimated=mass*model(.1+tilts)+(1-mass)*model(1.1-tilts)
        actual=pd.read_parquet(ml.OUT/'predictions.parquet',columns=ml.KEYS+['m01'])
        np.testing.assert_allclose(actual.loc[actual.date>=cut,'m01'],estimated,rtol=1e-9,atol=1e-10)

    def test_artifacts(self):
        m=json.loads((ml.OUT/'manifest.json').read_text())
        self.assertEqual(m['source'],ml.sources())
        for name,h in m['artifacts'].items():
            self.assertEqual(h,ml.digest(ml.OUT/name))
        raw=pd.read_parquet(ml.OUT/'predictions.parquet')
        scores=pd.read_parquet(ml.OUT/'scores.parquet')
        keys=self.data.loc[self.data.date>='2010-12',ml.KEYS].reset_index(drop=True)
        self.assertEqual(len(keys),88090)
        self.assertTrue(keys.equals(raw[ml.KEYS]) and keys.equals(scores[ml.KEYS]))
        self.assertEqual(list(scores),ml.KEYS+ml.MODEL_NAMES)
        target=raw.groupby('date')[ml.MODEL_NAMES].rank(pct=True)
        pd.testing.assert_frame_equal(target,scores[ml.MODEL_NAMES],check_exact=True)
        windows=pd.read_csv(ml.OUT/'training.csv')
        self.assertEqual(len(windows),450)
        self.assertTrue(windows.status.eq('fitted').all())
        self.assertTrue((windows.available<windows.cutoff).all())
        self.assertTrue((windows.latest_end<windows.cutoff).all())
        self.assertTrue(windows.months.between(6,108).all())
        gates=pd.read_csv(ml.OUT/'gates.csv')
        self.assertTrue((gates.latest_gate_label<gates.cutoff).all())
        self.assertTrue((gates.date>=gates.cutoff).all())
        self.assertTrue(gates.predicted.between(0,1).all())
        self.assertEqual(gates.observed.notna().sum(),6*177)


if __name__=='__main__':unittest.main()
