"""Strategy timing, restoration and diagnostic integrity checks."""
import unittest,json
from math import isclose
from types import SimpleNamespace as Row
import numpy as np
import pandas as pd
from .plan import BASE,spec
from .engine import schedule,signals,allocate
from .run import sha,PLAN

class Timing(unittest.TestCase):
    def test_restore_cannot_preempt_exit(self):
        months=[]
        for j in range(13):
            a=Row(ticker='A',security='A',issuer='A',sector='A',momentum=1.,ma200=-.1 if j in [1,2,10] else .02,ret5=.01)
            months.append(Row(day=f'{2010+j//12}-{j%12+1:02}-26',entry=f'day{j}',byid={'A':a},rows=[a],
                candidates={},market21=0,scales={'none':1.}))
        x=schedule(spec(exit='trend',reentry='wait'),months)
        self.assertEqual([i for i,o in enumerate(x) if not o.targets],[1,2,10,11])
        self.assertEqual([i for i,o in enumerate(x) if o.back],[3])
        self.assertTrue(x[-1].targets)
        fixed=schedule(spec(exit='trend'),months)
        self.assertFalse(any(o.targets for o in fixed[1:12]))
        self.assertTrue(fixed[12].targets)

    def test_shock_trigger_requires_both(self):
        from .engine import sell
        for a,b,x in [(-.08,1.,False),(-.02,1.4,False),(-.08,1.4,True)]:
            self.assertEqual(sell('shock',Row(ret21=a,vol21=b,vol126=1.)),x)

    def test_size_cap(self):
        for n in [10,12,14,16,18]:
            rows=[Row(security=i) for i in range(n)]
            w=allocate('bound',rows,{i:i+1 for i in range(n)},n)
            self.assertTrue(np.isclose(sum(w),1))
            self.assertLessEqual(max(w),1.25/n+1e-12)

    def test_nomination(self):
        t=json.loads((BASE/'nomination.json').read_text())
        self.assertEqual(t['lock'],sha(PLAN))
        self.assertEqual(t['trial'],163)
        self.assertEqual(t['spec'],spec(signal='event03'))
        x=pd.read_csv(BASE/'attribution.csv')
        hist=x[x.period=='2011–25']
        self.assertEqual(len(hist),203)
        target=hist[hist.version=='full'].cagr.item()
        self.assertTrue(isclose(target,pd.read_csv(BASE/'summary.csv').set_index('id').at[163,'cagr']))
        self.assertEqual(int((hist.loc[hist.version=='permutation','cagr']>=target-1e-12).sum()),21)

    def test_boundary(self):
        s=pd.read_csv(BASE/'boundary.csv')
        for year in [2010,2026]:
            block=s[s.year==year]
            data=json.loads((BASE/f'boundary-{year}.json').read_text())
            self.assertEqual(data['lock'],sha(PLAN))
            self.assertEqual(list(block.trial),list(range(56,86)))
            for r in block.itertuples():
                a=data['accounts'][str(r.trial)]
                self.assertTrue(isclose(a['net'],r.net))
                self.assertEqual(len(a['ledger']),12)
                self.assertLessEqual(len(set().union(*(o['targets'] for o in a['ledger']))),20)
                self.assertTrue(all(o['signal']<o['entry']<o['end'] for o in a['ledger']))
                self.assertTrue(isclose(a['ledger'][-1]['closing']/10000-1,r.net))

if __name__=='__main__':unittest.main()
