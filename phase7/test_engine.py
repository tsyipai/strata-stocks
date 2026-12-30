import unittest
from .common import np, pd, read, HERE
from .rules import orders, decisions, path, code, registry
from .engine import simulate, underwater
from .inference import drawdowns


class TestRules(unittest.TestCase):
    def test_clock_and_no_future_returns(self):
        r = read('data/daily.csv').market.loc['2019':'2021']
        o = orders(r,2020)
        k = r.index.get_loc('2020-02-27')
        r2 = r.copy()
        r2.iloc[k:] = -.1
        a = orders(r2,2020)
        pd.testing.assert_frame_equal(o.loc[:r.index[k+1]],a.loc[:r.index[k+1]])
        self.assertEqual(a.loc[r.index[k+2],code(139,'weekly')],.2)
        self.assertEqual(a.loc[r.index[k+2],code(139,'monthly')],.2)
        self.assertEqual(a.loc[r.index[k+2],code(139,'daily')],.2)
        # Friday after Thanksgiving was not preceded by a Thursday close.
        self.assertTrue(np.isnan(o.loc['2020-11-30',code(139,'weekly')]))
        self.assertEqual(len(decisions(r.index,'monthly',2020)),24)
        self.assertEqual(len(registry(False)),72)
        self.assertEqual(len(registry(True)),78)

    def test_staging_priority_and_restart(self):
        # Columns correspond to exit, shock, original, short, fast, model.
        flags = np.zeros((12,6),dtype=bool)
        flags[:6,0] = True
        flags[6:8,4] = True
        flags[8] = True
        flags[9,4] = True
        flags[10,3] = True
        p = list(path(flags,np.arange(2,14),.2,'staged','split'))
        np.testing.assert_allclose(p,[.6]*5+[.2,.6,.6,.2,.6,1,1])
        flags[0,1] = True
        self.assertEqual(next(path(flags,[2],.2,'staged','original')),.2)
        self.assertAlmostEqual(next(path(flags,[2],.6,'partial','original')),11/15)
        flags[6,5] = True
        self.assertEqual(list(path(flags,[2,8],.6,'direct','model')),[.6,1.])

    def test_control_weights(self):
        o = orders(read('data/daily.csv').market.loc['1960':],1980)
        ref = pd.read_csv(HERE/'data/targets.csv')
        for p in [139,140]:
            np.testing.assert_array_equal(o[code(p)].dropna(),ref[str(p)])

    def test_no_missing_prices(self):
        r = read('data/daily.csv').market.loc['2019':'2021'].copy()
        r.iloc[-19] = np.nan
        with self.assertRaises(ValueError):
            orders(r,2020)


class Accounting(unittest.TestCase):
    def test_after_fee_and_drift(self):
        d = pd.bdate_range('2025-01-30',periods=6)
        t = pd.DataFrame(dict(market=[.1,-.12,.3,-.06,.03,.1],rf=.001),index=d)
        o = pd.DataFrame(dict(rule=[.2,np.nan,.2,.6,np.nan,1.]),index=d)
        for delay,changes in [(0,False),(1,False),(0,True)]:
            b = simulate(t,o,rate=.005,delay=delay,changes_only=changes)
            stock,cash = 10000.,0.
            prev = 1.
            for i,date in enumerate(d):
                w = o.rule.shift(delay).loc[date]
                pre = stock+cash
                if pd.notna(w) and (not changes or prev!=w):
                    # Solve by bisection for post-trade asset value in dollars.
                    low,high = 0.,pre
                    for _ in range(60):
                        mid = (low+high)/2
                        if mid < w*(pre-.005*abs(mid-stock)):
                            low = mid
                        else:
                            high = mid
                    cash = pre-mid-.005*abs(mid-stock)
                    stock = mid
                    prev = w
                stock *= 1+t.market.loc[date]
                cash *= 1+t.rf.loc[date]
                self.assertAlmostEqual(stock+cash,b.nav[i,0],8)
            self.assertAlmostEqual(10000*np.prod(1+b.monthly),b.nav[-1,0],8)
        with self.assertRaises(ValueError):
            simulate(t,o*1.1)
        with self.assertRaises(ValueError):
            simulate(t,o.drop(d[1]))

    def test_block_drawdown(self):
        daily = np.random.default_rng(123).normal(0,.03,(24*20,3))
        starts = np.array([[20,4],[0,12],[2,8]])
        months = np.arange(len(daily))//20
        result = drawdowns(daily,months,starts)
        for i,(a,b) in enumerate(starts):
            take = np.r_[a*20:a*20+240,b*20:b*20+240]%len(daily)
            manual = underwater(10000*np.cumprod(1+daily[take],axis=0)).max(axis=0)
            np.testing.assert_allclose(result[i],manual,atol=1e-12)
