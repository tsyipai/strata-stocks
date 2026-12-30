"""Model-free anti-leakage tests. Run under unittest from folio/."""
import unittest
import pandas as pd
from .build import panel,observe,KEY

class FilingClock(unittest.TestCase):
    def setUp(self):
        self.today=pd.Timestamp('2025-03-31')
        self.universe=pd.DataFrame([{'date':'2025-03-31','ticker':'AAA','issuer':'SEC:0000000010'},
                                    {'date':'2025-03-31','ticker':'BBB','issuer':'SEC:0000000010'},
                                    {'date':'2025-03-31','ticker':'CCC','issuer':'FDIC:12345'}])
    def trade(self,days,owner='1',buy=True,price=10.,direct=True,officer=True):
        return dict(filed=self.today-pd.Timedelta(days=days),issuer='SEC:0000000010',accession=str(owner),
                    owner=owner,purchase=buy,price=price,amount=price*100.,officer=officer,direct=direct,source_id=days)
    def project(self,events):
        return panel(self.universe,pd.DataFrame(events))[0]
    def test_exact_windows(self):
        a=self.project([self.trade(day,str(day)) for day in [2,3,32,33,92,93,182,183]])
        self.assertEqual([a.iloc[0][f'i_buy{n}'] for n in [30,90,180]],[2,4,6])
        self.assertTrue(a.iloc[0].drop(KEY).equals(a.iloc[1].drop(KEY)))
        self.assertTrue(a.iloc[2].drop(KEY).eq(0).all())
    def test_future_and_too_recent(self):
        today=[self.trade(3),self.trade(12,'2',False)]
        extra=[self.trade(day,'9',False,1750.) for day in (-365,-6,0,1,2)]
        self.assertTrue(self.project(today).equals(self.project(today+extra)))
    def test_role_filters_and_duplicate_owner(self):
        a=self.project([self.trade(4),self.trade(5),self.trade(6,'2',False,direct=False,officer=False)])
        b=a.iloc[0]
        self.assertEqual(b.i_cluster30,0)
        self.assertEqual(b.i_buy30,1)
        self.assertEqual(b.i_sell30,1)
        self.assertEqual(b.i_net30,0)
        self.assertEqual(b.i_direct30,.5)
        self.assertEqual(b.i_officer30,.5)
        self.assertAlmostEqual(b.i_dollar30,1/3)
    def test_price_outlier(self):
        a=observe(pd.DataFrame([self.trade(4,price=525600000.),self.trade(5,'2',False)])).iloc[0]
        self.assertEqual(a.net,0)
        self.assertEqual(a.dollar,-1)

if __name__=='__main__':unittest.main()
