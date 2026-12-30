"""Offline tests for the time boundaries, selection and saved evidence."""
import unittest,json
from threadpoolctl import threadpool_limits
from .common import OUT,np,pd,digest
from .signals import data,features,outcomes
from .learn import predict
from .rules import policies
from .inference import drawdowns
from .research import fingerprint

class Research(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t,cls.i,cls.m=data()
        cls.f=features(cls.t,cls.i,cls.m)
        cls.y=outcomes(cls.t,cls.f)
        cls.weights=pd.read_csv(OUT/'weights.csv',index_col='month')
        cls.registry=json.loads((OUT/'registry.json').read_bytes())

    def test_integrity(self):
        self.assertEqual(fingerprint(),self.registry['sha256'])
        for k,h in json.loads((OUT/'checksums.json').read_bytes()).items():
            self.assertEqual(digest(OUT/k),h,k)
        self.assertEqual(len(set(self.registry['pathHashes'].values())),302)
        self.assertEqual(len(self.registry['trials']),300)
        self.assertEqual(self.weights.shape,(552,302))
        self.assertFalse(self.weights.T.round(8).duplicated().any())

    def test_publication_lags(self):
        for col in ['term','credit','vix']:
            age=(self.f.signal-self.f[col+'AsOf']).dt.days
            self.assertTrue(age.dropna().between(7,21).all())
            self.assertTrue(age.notna().equals(self.f[col].notna()))
        self.assertTrue(self.f.loc[:'2003-10','vix'].isna().all())
        self.assertTrue(self.f.loc[:'1986-01','credit'].isna().all())
        np.testing.assert_array_equal(self.t.index.get_indexer(self.f.signal)+1,self.t.index.get_indexer(self.f.execution))

    def test_future_information(self):
        date='2011-01'
        t,i,m=self.t.copy(),self.i.copy(),self.m.copy()
        at=self.f.loc[date]
        t.loc[at.execution:,'market'] *= -.75
        i.loc[at.industryAsOf+pd.Timedelta(days=1):]=.001
        m.loc[at.signal-pd.Timedelta(days=6):]=0.
        new=features(t,i,m)
        pd.testing.assert_frame_equal(new.loc[:date],self.f.loc[:date])
        with threadpool_limits(limits=1):
            p,_,_=predict(new,outcomes(t,new))
        old=pd.read_csv(OUT/'probabilities.csv',index_col=0)
        np.testing.assert_allclose(p.loc[:date],old.loc[:date],rtol=0,atol=1e-13)
        _,w=policies(new,p)
        np.testing.assert_allclose(w.loc[:date],self.weights.loc[:date],rtol=0,atol=1e-13)

    def test_labels(self):
        for month in ['1987-10','2000-03','2008-09','2020-02','2022-06','2025-10']:
            t=self.t.loc[month:str(pd.Period(month)+2)]
            y=self.y.loc[month]
            self.assertEqual(y.known,t.index[-1])
            self.assertEqual(bool(y.event),((1+t.market).cumprod()<=.9).any())
        self.assertTrue(self.y.event.tail(2).isna().all())
        self.assertEqual(self.y.event.loc['2011':].sum(),25)

    def test_fold_clocks(self):
        for row in pd.read_csv(OUT/'folds.csv').itertuples():
            eligible=self.y.index[self.y.known<pd.Timestamp(row.cutoff)]
            self.assertEqual(str(eligible[-1]),row.last)
            self.assertEqual(str(eligible[-180:][0]),row.first)
            if row.year>=1980:
                prior=eligible[eligible.year>=1970][-120:]
                self.assertEqual(str(prior[0]),row.calibrationStart)
                self.assertEqual(len(prior),row.calibrationN)
                self.assertLess(row.calibrationKnown,row.cutoff)

    def test_finalist(self):
        d=pd.read_csv(OUT/'development.csv',index_col='id')
        v=pd.read_csv(OUT/'validation.csv',index_col='id')
        def best(t,ids):
            def rank(k):
                r=t.loc[k]
                return (r.drawdown<=.8*t.loc[0].drawdown and r.cagr>=t.loc[0].cagr,r.sharpe,r.cagr,-k)
            return max(ids,key=rank)
        nominees=json.loads((OUT/'nominees.json').read_bytes())
        for family,item in nominees.items():
            ids=[r['id'] for r in self.registry['trials'] if r['family']==family]
            self.assertEqual(best(d,ids),item['id'])
        winner=best(v,[r['id'] for r in nominees.values()])
        self.assertEqual(winner,json.loads((OUT/'finalist.json').read_bytes())['id'])
        self.assertEqual(winner,277)

    def test_daily_drawdowns(self):
        for key in ['us','spy','J','history']:
            df=pd.read_csv(OUT/(key+'.csv'),index_col='id')
            nav=pd.read_csv(OUT/(key+'-wealth.csv'),index_col='date')
            r=pd.read_parquet(OUT/(key+'-returns.parquet')).set_index('month')
            for k in nav:
                values=np.r_[10000,nav[k].values]
                self.assertAlmostEqual((1-values/np.maximum.accumulate(values)).max(),df.loc[int(k)].drawdown,12)
            np.testing.assert_allclose(10000*(1+r).prod(),df.terminal,rtol=1e-12)
            self.assertEqual(len(df),302)

    def test_block_drawdowns(self):
        data=self.t.loc['1980':'1982'].to_numpy()
        months=self.t.loc['1980':'1982'].index.to_period('M').asi8
        months=months-months.min()
        starts=np.array([[0,12,24],[35,30,12],[7,7,7]])
        got=drawdowns(data,months,starts)
        for row,d in zip(starts,got,strict=True):
            days=np.concatenate([data[months==j] for i in row for j in (i+np.arange(12))%36])
            v=np.vstack([np.ones(2),np.cumprod(1+days,axis=0)])
            np.testing.assert_allclose((1-v/np.maximum.accumulate(v,axis=0)).max(axis=0),d,atol=1e-12)
