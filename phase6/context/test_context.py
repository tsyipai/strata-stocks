"""Offline timing, precision, historical landmarks and overlap checks."""
import csv
import unittest
from decimal import Decimal
from pathlib import Path

from .build import HERE, OUTPUT, verify, decode


class Context(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with OUTPUT.open() as f:
            cls.x = {r['date']:r for r in csv.DictReader(f)}

    def test_hashes_and_coverage(self):
        checks=verify()
        self.assertEqual(checks['rows'],18783)
        self.assertEqual(checks['pairs']['DGS10-DTB3']['valid'],15984)
        self.assertEqual(checks['pairs']['DBAA-DAAA']['valid'],10036)
        self.assertEqual(checks['series']['VIX']['valid'],9091)

    def test_earliest_and_final_values(self):
        self.assertEqual(self.x['1954-01-04']['DTB3'],'1.33')
        self.assertEqual(self.x['1962-01-02']['DGS10'],'4.06')
        self.assertEqual(self.x['1986-01-02']['DBAA'],'11.38')
        self.assertEqual(self.x['1990-01-02']['VIX'],'17.24')
        self.assertEqual(max(self.x),'2025-12-31')
        self.assertEqual(self.x['2025-12-31']['DGS3MO'],'3.67')

    def test_landmarks(self):
        oct87=self.x['1987-10-19']
        self.assertEqual(oct87['VIX'],'')
        self.assertEqual(Decimal(oct87['DGS10'])-Decimal(oct87['DTB3']),Decimal('3.76'))
        nov08=self.x['2008-11-20']
        self.assertEqual(Decimal(nov08['DBAA'])-Decimal(nov08['DAAA']),Decimal('3.33'))
        self.assertEqual(self.x['2020-03-16']['VIX'],'82.69')

    def test_missing(self):
        self.assertFalse(any(v for k,v in self.x['2001-09-11'].items() if k!='date'))
        self.assertEqual(self.x['1980-01-02']['DGS3MO'],'')
        self.assertEqual(self.x['1985-12-31']['DBAA'],'')

    def test_cutoff(self):
        raw=b'observation_date,DTB3\n2025-12-30,.\n2025-12-31,-0.05\n2026-01-02,3.14\n'
        expected={'2025-12-30':'','2025-12-31':'-0.05'}
        self.assertEqual(decode(raw,'DTB3'),expected)
        self.assertEqual(decode(raw.replace(b'3.14',b'99.9'),'DTB3'),expected)

    def test_invalid(self):
        for rows in ['2025-12-30,2\n2025-12-30,3','2025-12-30,2\n2025-12-29,3',
                     '2025-12-30,NaN','2025-12-30,3,4','2025-12-28,5','2025-12-30,105']:
            with self.assertRaises(ValueError):
                decode(('observation_date,DBAA\n'+rows+'\n').encode(),'DBAA')

    def test_vix_close_only(self):
        raw=b'DATE,OPEN,HIGH,LOW,CLOSE\n01/02/1990,1,23,1,17.24000\n'
        self.assertEqual(decode(raw,'VIX'),{'1990-01-02':'17.24'})

    def test_independent_reparse(self):
        # Read all raw source files with pandas independently if the cache is available.
        from .build import CACHE,FIRST
        if not CACHE.exists():
            self.skipTest('Optional raw source files unavailable')
        import pandas as pd
        x=pd.read_csv(OUTPUT,index_col='date')
        for key in FIRST:
            orig=pd.read_csv(CACHE/(key+'.csv'),index_col=0,na_values=['.']).iloc[:,-1]
            fmt='%m/%d/%Y' if key=='VIX' else '%Y-%m-%d'
            orig.index=pd.to_datetime(orig.index,format=fmt).strftime('%Y-%m-%d')
            pd.testing.assert_series_equal(x[key],orig.reindex(x.index),check_names=False,check_exact=True)

    def test_prior_archives(self):
        folder=HERE.parents[1]/'enrichment/risk'
        if not (folder/'panel.csv').exists() or not (folder/'vix-check.csv').exists():
            self.skipTest('Optional earlier research archive unavailable')
        with (folder/'panel.csv').open() as f:
            earlier=list(csv.DictReader(f))
        self.assertEqual(len(earlier),180)
        for r in earlier:
            for key,old,stamp in [('DGS3MO','3M','UST_asof'),('DGS10','10Y','UST_asof'),
                                  ('VIX','VIX','VIX_asof')]:
                self.assertEqual(Decimal(self.x[r[stamp]][key]),Decimal(r[old]))
        with (folder/'vix-check.csv').open() as f:
            checks=list(csv.DictReader(f))
        self.assertEqual(len(checks),180)
        for r in checks:
            self.assertLessEqual(abs(Decimal(self.x[r['date']]['VIX'])-Decimal(r['originalVix'])),
                                 Decimal('0.000002'))


if __name__=='__main__':
    unittest.main()
