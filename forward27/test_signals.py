"""Offline signal tests. No forecast uses the current roster or live prices."""
from unittest import TestCase,main
from unittest.mock import patch
import json

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits
from . import signals as s


def example(n=48):
    i=np.arange(n)
    return pd.DataFrame(dict(ticker=['X'+str(j) for j in i],name=['Sample'+str(j) for j in i],
        sector=['Group'+str(j%8) for j in i],issuer=['Co'+str(j) for j in i],
        security=['Sec'+str(j) for j in i],momentum=1-i/n,growth=1-i/n,
        cashflow=1-i/n,ml14=np.full(n,.7)))


def sample_context():
    # Only the schema and row count come from the official roster. Fabricate
    # every identity, filing input and quote in this model-scoring test.
    frame=s.context(s.OPEN)
    for k in ['ticker','issuer','name','security','sector']:
        frame[k]=example(len(frame))[k]
    rng=np.random.default_rng(12)
    for k in frame:
        if k.startswith(('v_','f_','n_')) or k in ['payroll','cpi','production','unemployment']:
            frame[k]=rng.normal(size=len(frame))
    names=list(frame.ticker)+s.MARKET
    calendar=pd.bdate_range(end=s.OPEN,periods=253).strftime('%Y-%m-%d')
    px=pd.DataFrame(100*(1+rng.normal(0,.01,(253,len(names)))).cumprod(axis=0),
                    index=calendar,columns=names)
    return frame,px


class Training(TestCase):
    def test_seal(self):
        self.assertEqual(s.digest(s.MODEL),s.MODEL_HASH)
        stored=json.loads(s.MODEL.read_text())
        self.assertEqual(s.digest(s.DATA),stored['data'])
        self.assertEqual(s.digest(s.ROOT/'phase2/ml.py'),stored['trainingSource'])
        self.assertLess(stored['lastKnown'],s.CUTOFF)
        self.assertLess(stored['lastEnd'],s.CUTOFF)
        self.assertEqual(stored['months'],108)

    def test_independent_normal_equations(self):
        m=json.loads(s.MODEL.read_text())
        cols=['entry','date','y_ret6','y_spy6','y_end6','y_known6']+m['columns']
        panel=pd.read_parquet(s.DATA,columns=cols).dropna()
        for key in ['date','entry','y_end6','y_known6']:
            panel=panel.loc[panel[key]<s.CUTOFF]
        mask=panel.date.isin(sorted(panel.date.unique())[-108:])
        rows=panel[mask]
        self.assertEqual(len(rows),m['rows'])
        X=rows[m['columns']].to_numpy()
        y=-np.minimum((rows.y_ret6-rows.y_spy6).to_numpy(),0.)**2
        with threadpool_limits(limits=1):
            mean=X.mean(axis=0)
            scale=X.std(axis=0)
            scale[scale==0]=1.
            X=(X-mean)/scale
            w=np.linalg.solve(X.T@X+150.*np.eye(len(mean)),X.T@(y-y.mean()))
            np.testing.assert_allclose(s.predict(rows,m),X@w+y.mean(),atol=1e-10,rtol=1e-10)


class Decisions(TestCase):
    def test_quote_clocks_and_mapping(self):
        self.assertEqual(len(s.universe()),503)
        fake,px=sample_context()
        with patch.object(s,'context',return_value=fake):
            a=s.decide(px,s.OPEN,0)
            json.dumps(a,allow_nan=False)
            self.assertEqual(a['eligible'],503)
            b=s.decide(px.sample(frac=1,axis=1,random_state=3),s.OPEN,0)
            self.assertEqual(a,b)
            px.iloc[-2,0]=np.nan
            self.assertEqual(s.decide(px,s.OPEN,0)['eligible'],502)
            with self.assertRaises(ValueError):s.decide(px.drop(columns='X1'),s.OPEN,0)
            with self.assertRaises(ValueError):s.decide(px.iloc[:-1],s.OPEN,0)
            with self.assertRaises(ValueError):s.decide(px.assign(SPY=np.nan),s.OPEN,0)
            px.loc['2026-12-31']=px.iloc[-1]
            with self.assertRaises(ValueError):s.decide(px,s.OPEN,0)

    def test_select(self):
        q=example()
        q.loc[1,'issuer']=q.loc[0,'issuer']
        q.loc[:5,'sector']='Shared'
        with patch.object(s,'ranking',return_value=q):
            decision=s.decide(None,s.OPEN,0)
        orders=decision['targets']
        self.assertEqual(set(orders),set('BCDE'))
        for k,items in orders.items():
            self.assertEqual(len(items),8 if k=='C' else 12)
            self.assertAlmostEqual(sum(r['weight'] for r in items),1.)
            self.assertEqual([r['ticker'] for r in items[:3]],['X0','X2','X6'])
        self.assertEqual(orders['B'][0]['weight'],12/78)
        self.assertEqual(orders['B'][-1]['weight'],1/78)

    def test_exit_permanent_and_reservation_pacing(self):
        q=example()
        with patch.object(s,'ranking',return_value=q),patch.object(s,'universe',return_value=list(q.ticker)):
            d=s.decide(None,s.OPEN,0)
            for month in range(1,12):
                q.loc[0,'ml14']=.299 if month==1 else .999
                q.loc[1,'ml14']=.30
                q['cashflow']=1-q['cashflow'] if month==1 else q.cashflow
                state=d['state']
                d=s.decide(None,f'2027-{month:02}-25',month,state)
                self.assertEqual(set(d['targets']),set('E' if month%3 else 'DE'))
                self.assertEqual(d['state']['banned'],['X0'])
                self.assertEqual(len(d['state']['reserved']),12+(month//3)*8//3)
                self.assertNotIn('X0',d['state']['E'])
                self.assertIn('X1',d['state']['E'])
                self.assertAlmostEqual(sum(t['weight'] for t in d['targets']['E']),11/12)
                with self.assertRaises(ValueError):s.decide(None,f'2027-{month:02}-25',month,d['state'])

    def test_missing_or_forged_state(self):
        with patch.object(s,'ranking',return_value=example()):
            with self.assertRaises(ValueError):s.decide(None,'2027-02-25',2)
            with self.assertRaises(ValueError):s.decide(None,s.OPEN,0,{})
            with self.assertRaises(ValueError):s.decide(None,'2027-01-27',2,{})
            with self.assertRaises(ValueError):s.decide(None,'2027-01-27',1,{'month':0})


    def test_against_historical_2025_ledgers(self):
        root=s.ROOT/'phase2'
        raw=pd.read_parquet(s.DATA,columns=['date','ticker','issuer','security','sector','x_mom',
            'x_f_sales_yoy','x_v_cashflow_float','x_f_accruals'])
        raw=raw.loc[raw.date>='2024-12']
        scores=pd.read_parquet(root/'models/scores.parquet',columns=['date','ticker','ml14'])
        raw=raw.merge(scores,on=['date','ticker'],validate='1:1')
        raw['name']=raw.ticker
        raw['momentum']=raw.x_mom
        raw['growth']=raw.x_f_sales_yoy
        raw['cashflow']=(raw.x_v_cashflow_float+1-raw.x_f_accruals)/2
        original={}
        for code,number in zip('BCDE',[63,56,28,49]):
            file=root/'runs'/f'trial-{number:03}.json'
            reviews=json.loads(file.read_text())['output']['reviews']
            original[code]={r['signal']:r['picks'] for r in reviews if r['year']==2025}
        self.assertEqual(raw.date.nunique(),12)
        state=None
        for month,(historical,q) in enumerate(raw.groupby('date')):
            # Scheduling boundaries belong to the runner. Here only the ranks
            # come from an earlier, already published account year.
            mock_day=s.OPEN if not month else f'2027-{month:02}-25'
            with patch.object(s,'ranking',return_value=q),patch.object(s,'universe',return_value=list(raw.ticker)):
                decision=s.decide(None,mock_day,month,state)
            state=decision['state']
            actual=decision['targets']
            self.assertEqual(set(actual),{k for k,v in original.items() if historical in v})
            for k,picks in actual.items():
                published=original[k][historical]
                self.assertEqual([p['ticker'] for p in picks],[p['ticker'] for p in published])
                for row,previous in zip(picks,published,strict=True):
                    self.assertAlmostEqual(row['weight'],previous['target'])
                    self.assertAlmostEqual(row['score'],previous['score'])


if __name__=='__main__':
    main()

