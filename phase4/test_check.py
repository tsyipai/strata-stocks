"""Adversarial checks for the read-only verifier. No paper actions or network."""
from collections import Counter
from types import SimpleNamespace as Row
import unittest

import numpy as np
import pandas as pd

from phase4.check import (Policy, Selection, account_step, clock, cohort, reserve,
                          sign_p, slot_weights, verify_picks)


class AuditTests(unittest.TestCase):
    def test_late_and_missing_labels(self):
        dates = pd.date_range('2010-01-01',periods=10,freq='MS')
        data = pd.DataFrame(dict(date=dates,entry=dates,y_end1=dates,y_end3=dates,
                                 y_known1=dates,y_known3=dates))
        data.loc[0,'y_known1'] = pd.NaT
        data.loc[1,'y_known3'] = dates[-1]
        valid,days = cohort(dates.values,clock(data,(1,3)),dates[-1])
        self.assertEqual(valid.tolist(),[False,False]+[True]*7+[False])
        self.assertEqual(len(days),7)

    def test_caps_and_screen(self):
        scenario = Selection.__new__(Selection)
        scenario.data = pd.DataFrame(dict(rank=[.8,.8,.75,.7,.65,-100]))
        scenario.meta = [('A','A','a','one'),('B','B','a','one'),('C','C','c','one'),
                         ('D','D','d','one'),('E','E','e','two'),('F','F','f','two')]
        scenario.groups = {'day':np.arange(6)}
        self.assertEqual(list(scenario.eligible('rank',4,2)['day']),['A','C','E'])

    def test_annual_cap_including_funds(self):
        p = dict(ticker='BIL',issuer='ETF:BIL',security='ETF:BIL',sector='ETF:BIL')
        row = dict(signal='s',entry='e',end='d',used=21,picks=[p])
        with self.assertRaisesRegex(ValueError, 'annual limit'):
            verify_picks(None,row,dict(size=20,limit=2),set(range(20)),set(range(20)),Counter())

    def test_capped_rank_redistribution(self):
        ranks = dict(a=4,b=3,c=2,d=1)
        w = slot_weights('bound', ranks,[Row(security=k) for k in ranks],4)
        np.testing.assert_allclose(w,[.3125,.3125,.2375,.1375])

    def test_reentry_requires_sell_clearance(self):
        raw = [Row(security='a',ma50=.10,ma200=v,pull=-.09,rel63=0,ret21=.10,
                   ret5=.01,vol21=.15,vol126=.20,ind21=.05) for v in (0,-.12,-.13,.10)]
        z = Row(eligible=lambda *args:{i:{'A':(i,.8)} for i in range(4)},raw=raw,
                by_day={(i,'a'):i for i in range(4)})
        spec = dict(slots=1,signal='rank',limit=2,weight='equal',exit='trend',reentry='fast')
        tape = Row(rows={i:21+i for i in range(4)},columns={'SPY':0},raw=np.ones((25,1)))
        model = Policy(z,spec,tape)
        counts = Counter()
        for i in range(4):
            held = i in (0,3)
            row = dict(signal=i, scale=1., picks=[dict(ticker='A',target=1.)] if held else [],
                       cuts=[] if held else [dict(ticker='A',reason='trend',scale=0)],
                       back=[dict(ticker='A',elapsed=2,rule='fast')] if i==3 else [])
            if i==2:
                with self.assertRaisesRegex(ValueError,'sales and re-entries'):
                    model.verify(dict(row,cuts=[]),i,counts)
            model.verify(row,i,counts)
        self.assertEqual((counts['checked_reentries'],counts['checked_pauses']),(1,2))

    def test_reserve_misallocation(self):
        state = Row(scales={'d':{'none':1.}},pools={'d':{'pair':{'BIL':.5,'IEF':.5}}})
        spec = dict(defense='pair',regime='none',reserve=0)
        row = dict(signal='d',scale=1.,picks=[dict(ticker='BIL',target=.7),dict(ticker='IEF',target=.3)])
        with self.assertRaisesRegex(ValueError,'reserve fraction'):
            reserve(spec,row,Counter(),state)

    def test_no_paper_gain_from_stale_price_under_write_off(self):
        rates = {'A':.5}
        marks = {'A':(np.array([1.2]),'A',0.,True)}
        record = {'entry':'t','zero':.5/1.0005-1}
        close,book,_ = account_step(10000,{},rates,marks,'zero',1,record)
        self.assertAlmostEqual(close,5000/1.0005)
        self.assertFalse(book)
        record['zero'] += .001
        with self.assertRaisesRegex(ValueError,'zero return'):
            account_step(10000,{},rates,marks,'zero',1,record)

    def test_paired_sign_probability(self):
        self.assertEqual(sign_p(np.ones(15)),1/32768)
        self.assertEqual(sign_p(np.zeros(15)),1.)
        self.assertEqual(sign_p(np.r_[1.,np.zeros(14)]),.5)


if __name__=='__main__':
    unittest.main()
