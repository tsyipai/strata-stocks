"""ML contract and as-of tests, runnable independently of the portfolio runner."""
import unittest
import json
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits
from .ml import OBJECTIVES,MODEL_NAMES,KEYS,OUT,INPUT,cohort,eligible,response,build,validate,digest


def fixture():
    data=[]
    for i,date in enumerate(pd.period_range('2009-12','2025-11',freq='M')):
        for j in range(25):
            row=dict(date=str(date)+'-24',entry=str(date)+'-25',ticker=f'X{j:02}',
                     x_mom=(j+1)/25,x_trend=np.cos(i/10),x_noise=np.sin(i*j),future=42)
            for h in (1,3,6,12):
                row[f'y_end{h}']=row[f'y_known{h}']=str(date+h)+'-25'
                row[f'y_ret{h}']=.25*np.sin(.23*(h+i)+j)+j/100
                row[f'y_spy{h}']=.04*np.cos(.2*i)
            data.append(row)
    return pd.DataFrame(data)


class AsOf(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.df=fixture()

    def test_clock(self):
        z=self.df.copy()
        z.loc[0,'y_known3']='2010-12-24'
        self.assertFalse(eligible(z,(1,3),'2010-12-24')[0])
        self.assertTrue(eligible(z,(1,3),'2010-12-25')[0])
        z.loc[0,'y_known1']=None
        self.assertFalse(eligible(z,(1,3),'2010-12-25')[0])
        with self.assertRaises(ValueError):
            validate(z)
        z.loc[0,'y_known1']='2010-01-11'
        with self.assertRaises(ValueError):
            validate(z)

    def test_purging(self):
        for h,n in ((1,11),(3,9),(6,6),(12,0)):
            mask,months=cohort(self.df,(h,),'2010-12-24')
            self.assertEqual(months,n)
            self.assertEqual(mask.sum(),25*n)
            self.assertEqual(cohort(self.df,(h,),'2024-12-24')[1],108)

    def test_target_order(self):
        z=self.df.head(25).copy()
        for h in (1,3,6,12):
            z[f'y_ret{h}']=np.linspace(-.12,.12,25)*h/2
            z[f'y_spy{h}']=0.
        for o in OBJECTIVES:
            with self.subTest(o.model):
                y=response(o,z)
                self.assertTrue(np.isfinite(y).all())
                self.assertGreater(y[-1],y[0])
        self.assertTrue((response(OBJECTIVES[0],z)==(z.y_ret1>=0)).all())

    def test_future_outcomes_do_not_change_predictions(self):
        z=self.df.copy()
        # Alter all labels unavailable at the first cutoff, including rows
        # from earlier signal dates whose returns overlap the forecast month.
        for h in (1,3,6,12):
            m=z[f'y_known{h}']>='2010-12-24'
            z.loc[m,f'y_ret{h}']=.88
            z.loc[m,f'y_spy{h}']=.44
        z['future']=-200
        with threadpool_limits(limits=1):
            s,raw,folds,features,truth=build(self.df,years=[2011])
            altered,raw2,*_=build(z.sample(frac=1,random_state=341),years=[2011])
        pd.testing.assert_frame_equal(s,altered,check_exact=True)
        pd.testing.assert_frame_equal(raw,raw2,check_exact=True)
        self.assertEqual(set(features),{'x_mom','x_noise','x_trend'})
        self.assertEqual(set(folds[folds.trained_rows==0].model),{'ml09','ml18','ml20'})
        for model in ('ml09','ml18','ml20'):
            self.assertTrue(raw[model].isna().all())
            np.testing.assert_allclose(s[model],self.df[self.df.date.between('2010-12','2011-12')].x_mom)
        self.assertTrue(truth[KEYS].equals(s[KEYS]))


@unittest.skipUnless((OUT/'manifest.json').exists(),'Run phase2.ml to test saved models')
class Output(unittest.TestCase):
    def test_integrity(self):
        manifest=json.loads((OUT/'manifest.json').read_text())
        for f,h in manifest['source'].items():self.assertEqual(h,digest(INPUT.parent/f))
        for f,h in manifest['artifacts'].items():self.assertEqual(h,digest(OUT/f))
        self.assertEqual([o['model'] for o in manifest['models']],MODEL_NAMES)
        self.assertTrue(all(f.startswith('x_') for f in manifest['features']))

    def test_forecast_dates(self):
        raw=pd.read_parquet(OUT/'predictions.parquet')
        scores=pd.read_parquet(OUT/'scores.parquet')
        folds=pd.read_csv(OUT/'training.csv')
        summary=pd.read_csv(OUT/'diagnostics.csv')
        keys=pd.read_parquet(INPUT,columns=KEYS+['x_mom']).sort_values(KEYS)
        keys=keys[keys.date>='2010-12'].reset_index(drop=True)
        self.assertTrue(scores[KEYS].equals(keys[KEYS]))
        self.assertTrue(scores[KEYS].equals(raw[KEYS]))
        self.assertEqual(len(folds),300)
        self.assertEqual(len(summary),20)
        self.assertTrue((folds.loc[folds.trained_rows>0,'available']<folds.loc[folds.trained_rows>0,'cutoff']).all())
        self.assertTrue((summary.learned+summary.fallback==len(scores)).all())
        self.assertTrue((summary.paired+summary.unavailable==summary.learned).all())
        for model in MODEL_NAMES:
            expected=raw[model].groupby(raw.date).rank(pct=True).fillna(keys.x_mom)
            np.testing.assert_allclose(scores[model],expected,rtol=0,atol=0)

    def test_sell_model_replay(self):
        """Reconstruct the last 1m sell fit directly, without the production fold code."""
        panel=pd.read_parquet(INPUT).sort_values(KEYS)
        features=sorted(c for c in panel if c.startswith('x_'))
        cut=panel[panel.date.str.startswith('2024-12')].date.min()
        train=panel.dropna(subset=['y_ret1','y_spy1','y_end1','y_known1'])
        train=train[train[['date','entry','y_end1','y_known1']].lt(cut).all(axis=1)]
        train=train[train.date.isin(train.date.unique()[-108:])]
        holdout=panel[panel.date>=cut]
        self.assertEqual(train.date.nunique(),108)
        self.assertEqual(holdout.date.nunique(),12)
        with threadpool_limits(limits=1):
            scale=StandardScaler()
            x=scale.fit_transform(np.ascontiguousarray(train[features].to_numpy(dtype=float)))
            fit=LogisticRegression(C=.02,max_iter=500,tol=1e-6).fit(x,train.y_ret1.ge(0))
            pred=fit.predict_proba(scale.transform(holdout[features].to_numpy(dtype=float)))[:,1]
        saved=pd.read_parquet(OUT/'predictions.parquet',columns=KEYS+['ml01'])
        saved=saved[saved.date>=cut]
        self.assertTrue(saved[KEYS].reset_index(drop=True).equals(holdout[KEYS].reset_index(drop=True)))
        np.testing.assert_allclose(pred,saved.ml01,atol=1e-9,rtol=0)


if __name__=='__main__':unittest.main()
