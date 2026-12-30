"""Offline stock replay and accounting checks."""
import unittest
import numpy as np
import pandas as pd
from .study import adjust, inputs, monthly, run, signals, verify, _simulate


class Study(unittest.TestCase):
    def test_inclusive_and_causal(self):
        spy = np.ones(130)
        q = np.full((130,4),100.)
        q[126] = [94.,90.,85.,92.]
        trigger, rebound = signals(q,spy)
        self.assertTrue(np.diag(trigger[0]).all())
        q[127:] *= .01
        spy[127:] *= 2
        changed, back = signals(q,spy)
        np.testing.assert_array_equal(trigger[0],changed[0])
        np.testing.assert_array_equal(rebound[0],back[0])

    def test_fees_and_recovery(self):
        capital, stock, traded = monthly(np.array([100.]), np.array([[20.,0.]]),
                                       np.array([100.]), np.array([[.5,.5]]), .005)
        self.assertAlmostEqual(capital[0], (100.-60.*.005)/1.005)
        self.assertAlmostEqual(traded[0], 80.+abs(stock[0,0]-20.)+stock[0,1])
        flag = np.array([[True]])
        x, c, volume = adjust(np.array([[100.]]),np.zeros((1,1)),flag,~flag,.5,.005)
        self.assertEqual(volume[0],50.)
        self.assertEqual(c.item(),49.75)
        x, c, volume = adjust(x,c*1.02,~flag,flag,.5,.005)
        self.assertAlmostEqual(volume[0],49.75*1.02/1.005)
        self.assertAlmostEqual(x.item(),50.+volume[0])
        self.assertEqual(c.item(),0.)

    def test_calendar_and_signal_delay(self):
        x, ix, tickers, roster, ref, rf, counts = inputs()
        # One active slot. January 4 loss triggers a January 5 sale.
        # The slot still captures the gain on that execution day.
        sample = np.full(132,100.)
        sample[129:] = (90.,110.,121.)
        one = dict(ticker='ABC',security='A',successor='A')
        month = dict(entry=ix[127],end=ix[131],picks=[one])
        trial = dict(quote=sample[:,None],mark=sample[:,None],spy=np.ones(len(sample)))
        d, m = _simulate((trial,ix[:132],pd.Index(['ABC']),dict(reviews=[month]),
                         ref.iloc[:4],np.full(4,.01),counts),0.)
        nav = (1+d).cumprod()
        np.testing.assert_allclose(nav.S001,[1,(11+.9)/12,(11+1.1)/12,(11+1.1*1.01)/12])
        self.assertAlmostEqual(nav.Aligned.iloc[-1], (11+1.21)/12)
        self.assertAlmostEqual(nav.S003.iloc[-1], (11+1.21/2+1.1*1.01/2)/12)
        self.assertAlmostEqual(nav.S005.iloc[-1], nav.Aligned.iloc[-1])

    def test_input_checks_and_reference(self):
        result = verify()
        self.assertEqual(result['rows'],3772)
        self.assertLess(result['maxError'],1.e-11)
        self.assertLess(result['maxAnnualStressError'],1.e-11)
        self.assertEqual(max(result['annualNameBounds'].values()),13)
        self.assertAlmostEqual(result['reference']['terminal'],80841.77462497,places=6)

    def test_grid_and_controls(self):
        bundle = inputs()
        for rate in (.001,.005):
            d,m = run(rate)
            self.assertTrue(d.index.equals(bundle[4].index))
            self.assertEqual(list(d),[f'S{j:03}' for j in range(1,41)]+['Aligned'])
            self.assertEqual(list(m.id),list(d))
            self.assertTrue(m.exposure.between(0,1).all())
            self.assertTrue((m.fees>0).all())
            self.assertEqual(m.iloc[-1].stockCuts,0)
            self.assertTrue((m.iloc[:-1].stockCuts>0).all())
            for start in (2011,2016,2021):
                period = d.loc[str(start):str(start+4)]
                self.assertFalse(period.round(12).T.duplicated().any())
            first = d.groupby(d.index.year).first()
            self.assertTrue(((first<=0)&(first>=-rate-1.e-12)).all().all())
            self.assertTrue((first.iloc[0]==0).all())
            np.testing.assert_allclose(10000*(1+d).prod(),m.terminal,rtol=1.e-10)


if __name__=='__main__':
    unittest.main()
