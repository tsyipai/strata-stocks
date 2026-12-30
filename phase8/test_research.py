"""Independent checks on post-selection paths and the temporal boundaries."""
import unittest
from .common import HERE, OUT, np, pd, digest, json, read
from .rules import features, orders, path, CONTROLS, COUNTRIES
from .quality import check, released
from .engine import simulate
from .inference import blocks


class Boundaries(unittest.TestCase):
    def test_lagged_availability(self):
        dates = pd.bdate_range('2020-01-01',periods=60)
        x = pd.Series([3.,9.],index=dates[[0,33]])
        obs = released(x,dates)
        self.assertTrue(obs.value.iloc[:5].isna().all())
        self.assertEqual(obs.value.iloc[5],3.)
        self.assertTrue(obs.value.iloc[22:33].isna().all())
        self.assertTrue(pd.isna(obs.value.iloc[-1]))
        signals = read('results/signals.csv')
        for key in ['creditAsOf','ratesAsOf']:
            lag = (signals.index-pd.to_datetime(signals[key])).dt.days.dropna()
            self.assertTrue(lag.between(7,21).all())
        self.assertTrue(signals.Term.loc[:'2009-09-18'].isna().all())
        self.assertTrue(signals.Volume.loc[:'2003'].isna().all())

    def test_credit_ties(self):
        macro = read('data/context.csv')
        gaps = ((macro.DBAA*100).round()-(macro.DAAA*100).round()).dropna()
        records = read('results/signals.csv')
        spreads = gaps.reindex(pd.to_datetime(records.creditAsOf)).to_numpy()
        delta = pd.Series(spreads,index=records.index).diff(21)
        equal = delta.eq(0)
        self.assertGreater(equal.sum(),100)
        self.assertTrue(records.Credit.loc[equal].eq(0).all())

    def test_future_changes(self):
        r = read('data/daily.csv').market.loc['1960':]
        industries = read('data/industries.csv')
        p = read('results/forecasts.csv')
        info = features(r,industries,p)
        o = orders(info)
        cut = '2020-02-27'
        k = r.index.get_loc(cut)
        # Change all returns at and after the close and all later probabilities.
        r.loc[cut:] = -.001
        industries.loc[cut:] = .001
        p.loc[cut:] = .99
        after = features(r,industries,p)
        pd.testing.assert_frame_equal(info.iloc[:k],after.iloc[:k])
        a = orders(after)
        pd.testing.assert_frame_equal(o.loc[:r.index[k+1]],a.loc[:r.index[k+1]])
        self.assertFalse(o.equals(a))

    def test_reset_and_sale(self):
        # Signal columns are exit, five-day shock, original recovery and early evidence.
        flags = [(1,0,1,1),(1,0,0,1),(0,0,0,1),(0,0,0,1),(0,0,1,0)]
        monthly = [True,True,False,False,True]
        s = list(path(dict(family='R',profile='139H'),monthly,flags))
        np.testing.assert_allclose(s,[.6,.2,.6,np.nan,1])
        g = list(path(dict(family='G',profile='139',sell=.4,buy=.25),monthly,flags))
        np.testing.assert_allclose(g,[.68,.36,.56,.76,.96])
        self.assertEqual(list(path(dict(family='R',profile='139S'),[True],[(1,1,0,1)])),[.2])

    def test_drift_delay(self):
        ix = pd.bdate_range('2011-01-03',periods=5)
        t = pd.DataFrame(dict(market=[.06,-.04,.1,.04,-.03],rf=.0001),index=ix)
        o = pd.DataFrame(dict(sample=[.6,np.nan,1.,.2,.2]),index=ix)
        b = simulate(t,o,rate=.005,delay=1)
        self.assertAlmostEqual(b.returns[0,0],.06)
        sold = .4/(1-.6*.005)
        self.assertAlmostEqual(b.traded[1,0],sold)
        self.assertEqual(b.traded[2,0],0.)
        self.assertAlmostEqual(b.nav[2,0],10600*(1-.005*sold)*(.6*.96*1.1+.4*1.0001**2),8)


class Ledger(unittest.TestCase):
    def test_selection(self):
        check()
        lock = json.loads((OUT/'locked.json').read_text())
        self.assertTrue(all(digest(OUT/f)==h for f,h in lock['hashes'].items()))
        for stage in ['development','validation']:
            frame = pd.read_csv(OUT/(stage+'.csv')).set_index('id')
            choices = json.loads((OUT/(stage+'.json')).read_text())
            for family,group in choices.items():
                ids = [k for k in frame.index if k.startswith(family)] if stage=='development' else prior[family]
                self.assertTrue((frame.loc[ids,'end']< (2016 if stage=='development' else 2021) if family=='S'
                                 else frame.loc[ids,'end']< (2000 if stage=='development' else 2011)).all())
                def key(i):
                    x = frame.loc[i]
                    return (-int(x.target),-min(x.sharpe,x.stress_sharpe),-x.cagr,i)
                unique = {}
                for i in sorted(ids,key=key):
                    unique.setdefault(frame.loc[i,'path'],i)
                self.assertEqual(list(unique.values())[:len(group)],group)
            prior = choices
        self.assertEqual(lock['slots'],{f+str(n+1):i for f,g in prior.items() for n,i in enumerate(g)})

    def test_all_trials(self):
        tab = pd.read_csv(HERE/'Trials.csv')
        self.assertEqual(tab.id.nunique(),200)
        self.assertEqual(tab.family.value_counts().to_dict(),dict(R=50,G=40,M=40,S=40,V=30))
        self.assertEqual(tab[tab.family=='V'].groupby('book').size().to_dict(),dict.fromkeys(COUNTRIES,6))
        scores = pd.read_csv(OUT/'scores.csv')
        for (book,period),frame in scores.groupby(['book','period']):
            d = pd.read_parquet(OUT/(book+'.parquet')).set_index('date').loc[period[:4]:,frame.id]
            years = len(set(d.index.year))
            nav = np.exp(np.log1p(d).cumsum())
            np.testing.assert_allclose(nav.iloc[-1]**(1/years)-1,frame.cagr,atol=1e-11)
            np.testing.assert_allclose((1-nav/nav.cummax().clip(lower=1)).max(),frame.drawdown,atol=1e-11)
            if period=='2011-25' and book in ('us','spy'):
                np.testing.assert_allclose(d[CONTROLS],read('data/'+book+'-controls.csv'),atol=1e-12)

    def test_search_penalty(self):
        d = pd.read_parquet(OUT/'J.parquet').set_index('date').loc['2021':]
        m = np.log1p(d).groupby(d.index.to_period('M')).sum()
        vals = m.iloc[:,5:].sub(m.Full,axis=0).to_numpy()
        self.assertEqual(vals.shape,(60,170))
        _,ix = blocks(60)
        obs = vals.mean(axis=0)
        focus = 'S036'
        j = list(m.columns[5:]).index(focus)
        null = np.concatenate([(vals[g].mean(axis=1)-obs).max(axis=1) for g in np.array_split(ix,100)])
        report = pd.read_csv(OUT/'inference.csv')
        actual = report.query("test=='J-joint' and id==@focus and control=='Full'").iloc[0]
        self.assertAlmostEqual(actual.adjustedP,(1+(null>=obs[j]).sum())/10001,10)
        low,high = np.quantile(vals[:,j][ix].mean(axis=1)*12,[.025,.975])
        np.testing.assert_allclose([actual.low,actual.high],[low,high],atol=1e-12)

    def test_separation(self):
        forward = json.loads((OUT/'future.json').read_text())
        self.assertIsNone(forward['performance'])
        self.assertEqual(forward['observations'],0)
        rec = json.loads((OUT/'stock-reconciliation.json').read_text())
        self.assertLessEqual(max(rec['annualNameBounds'].values()),20)
        revised = json.loads((OUT/'price-sensitivity.json').read_text())
        self.assertEqual(revised['correctedChoices'],revised['originalChoices'])
