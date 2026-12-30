"""Offline market panel checks with no external lookup."""
import json
import unittest
import pandas as pd
from .source import HERE, parse, SPY, digest
from .check import audit, calendar, validate_dates, summary, PINS


class Market(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.daily = pd.read_csv(HERE/'daily.csv',index_col='date')
        cls.monthly = pd.read_csv(HERE/'monthly.csv',index_col='date')

    def test_offline_audit(self):
        if not SPY.exists():
            for field in ['daily','monthly']:
                self.assertEqual(digest((HERE/(field+'.csv')).read_bytes()),PINS[field])
            validate_dates(self.daily,self.monthly)
            audit_table,_=summary(self.daily,self.monthly)
            self.assertEqual(audit_table.to_csv(float_format='%.10f').encode(),(HERE/'reconciliation.csv').read_bytes())
            prices=pd.read_csv(HERE.parent/'spy.csv',index_col='date').SPY
            r=prices.pct_change(fill_method=None).iloc[1:]
            self.assertTrue(self.daily.loc[prices.index[0]:].index.equals(prices.index))
            meta=json.loads((HERE/'manifest.json').read_text())
            self.assertAlmostEqual(self.daily.loc[r.index,'market'].corr(r),meta['spy']['correlation'],places=12)
            return
        body,meta = audit()
        self.assertEqual(body,(HERE/'reconciliation.csv').read_bytes())
        self.assertEqual(meta,json.loads((HERE/'manifest.json').read_text()))

    def test_decimal_units_and_cutoff(self):
        fixture = ('This file was created by using the 202610 CRSP database.\n'
                   ',Mkt-RF,SMB,HML,RF\n20251230,-1.32,2.00,7.00,0.05\n'
                   '20251231,0.00,0.10,-1.00,0.01\n20260102,2.00,0.00,0.00,0.01\n')
        x = parse(fixture,'daily')
        self.assertEqual(x.date.to_list(),['2025-12-30','2025-12-31'])
        self.assertEqual(x.market.to_list(),[-.0127,.0001])
        self.assertEqual(x.rf.to_list(),[.0005,.0001])

    def test_bad_source(self):
        prefix = '202610 CRSP database\n,Mkt-RF,SMB,HML,RF\n19871019,-17.44,0.00,0.00,0.03\n'
        for line in ['19871019,1.00,0.00,0.00,0.01','19871020,-99.99,0.00,0.00,0.01',
                     '19871020,2.00,0.00,0.00,','19871020,NaN,0.00,0.00,0.01',
                     '19871018,-17.44,0.00,0.00,0.03']:
            with self.subTest(line=line),self.assertRaises(ValueError):
                parse(prefix+line,'daily')

    def test_known_sessions(self):
        seen = set(calendar())
        self.assertIn('1987-10-19',seen)
        self.assertEqual(self.daily.loc['1987-10-19','market'],-.1741)
        self.assertIn('2001-09-17',seen)
        self.assertIn('2021-12-31',seen)
        self.assertFalse({'1980-11-04','2001-09-12','2012-10-29','2025-01-09'}&seen)

    def test_gap_and_shift(self):
        with self.assertRaises(ValueError):
            validate_dates(self.daily.drop('1987-10-19'),self.monthly)
        with self.assertRaises(ValueError):
            validate_dates(self.daily.rename(index={'1987-10-19':'1987-10-18'}),self.monthly)
        with self.assertRaises(ValueError):
            validate_dates(self.daily,self.monthly.drop('1987-10'))

    def test_frequencies(self):
        r = pd.read_csv(HERE/'reconciliation.csv',index_col='month')
        for month in ['1926-07','1987-10','2001-09','2008-10','2020-03','2025-12']:
            for k in ['market','rf']:
                v=1.
                for day in self.daily.loc[self.daily.index.str.startswith(month),k]:
                    v*=1+day
                self.assertAlmostEqual(v-1,r.loc[month,'compounded_'+k],places=9)
                self.assertAlmostEqual(abs(v-1-self.monthly.loc[month,k])*10000,
                                       r.loc[month,k+'_abs_bp'],places=8)


if __name__=='__main__':
    unittest.main()
