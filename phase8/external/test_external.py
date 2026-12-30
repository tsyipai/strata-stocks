"""Exercise the portable receipts, data and validation rules without requests."""
import csv
import json
import math
import unittest
from . import source as src


def read(name):
    with (src.HERE/name).open() as stream:
        return list(csv.DictReader(stream))


class External(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = src.verify()
        cls.p = read('prices.csv')
        cls.c = read('checks.csv')
        cls.v = read('vix.csv')
        cls.dates = [r['date'] for r in cls.p]

    def test_coverage(self):
        self.assertEqual(self.dates, sorted(set(self.dates)))
        self.assertEqual(self.dates, [r['date'] for r in read('../data/daily.csv')
                                      if '2004' <= r['date'] < '2026'])
        self.assertEqual(self.dates, [r['date'] for r in self.c])
        self.assertEqual((len(self.p),self.dates[0],self.dates[-1]), (5535,'2004-01-02','2025-12-31'))
        self.assertFalse(set(self.dates) & {'2004-06-11', '2012-10-29','2012-10-30','2025-01-09'})
        self.assertTrue(all(r['volume'].isdigit() and int(r['volume']) > 0 for r in self.p))
        self.assertTrue(all(0 < float(r[s]) < math.inf for r in self.p for s in src.ETFS))

    def test_distributions(self):
        for s, n in zip(src.ETFS, [40,31,40,40,49,89], strict=True):
            stats = self.report['adjustments'][s]
            self.assertEqual((stats['dividends'],stats['pairedReturns']), (n,5534))
            self.assertLess(stats['maxErrorBp'], .013)
            split = {'EWJ':.25, 'EWU':.5}.get(s)
            self.assertEqual(stats['splits'], {'2016-11-07':split} if split else {})
            for i, row in enumerate(self.c[1:], 1):
                # Infer the cash distribution from the change in the price adjustment factor.
                before = float(self.c[i-1][s+'_close'])
                actual = float(row[s+'_dividend'])
                implied = before - float(row[s+'_close'])*float(self.p[i-1][s])/float(self.p[i][s])
                self.assertAlmostEqual(implied, actual, delta=before*.000002)

    def test_prior_ewz_event(self):
        stamps = [1073053800,1073313000]
        q = dict(meta=dict(symbol='EWZ', instrumentType='ETF', currency='USD',
                           fullExchangeName='NYSEArca', exchangeTimezoneName=src.NY.key,
                           dataGranularity='1d'), timestamp=stamps,
                 indicators=dict(adjclose=[dict(adjclose=[1,2])], quote=[dict(close=[1,2])]),
                 events=dict(dividends={'1073053800':dict(date=1072881000, amount=.014)}))
        dates = list(map(src.day, stamps))
        self.assertEqual(src.day(src.EARLY['date']), '2003-12-31')
        raw = lambda: json.dumps(dict(chart=dict(result=[q],error=None)))
        self.assertEqual(src.parse_etf('EWZ',raw(),dates)[1][0], (1,0,1))
        q['events']['dividends']['1073053800']['amount'] = .015
        with self.assertRaises(ValueError):
            src.parse_etf('EWZ',raw(),dates)

    def test_spy_and_vix(self):
        spy = self.report['spyComparison']
        self.assertEqual((spy['pairedReturns'],spy['maxDate']), (4528,'2009-04-17'))
        self.assertLess(spy['maxErrorBp'],.017)
        self.assertEqual([r['date'] for r in self.v], [d for d in self.dates if d >= '2009-09-18'])
        self.assertEqual(len(self.v),4097)
        self.assertEqual(self.v[0],dict(date='2009-09-18', VIX='23.92', VIX3M='26.54'))
        self.assertEqual(self.v[-1],dict(date='2025-12-31', VIX='14.95', VIX3M='18.18'))

    def test_cboe_gaps_cutoff_duplicates(self):
        header = b'DATE,OPEN,HIGH,LOW,CLOSE\n'
        end = b'12/31/2025,,,,18.1800\n'
        rows = b'12/30/2025,,,,.\n'+end+b'01/02/2026,,,,ignore\n'
        self.assertEqual(src.parse_index(header+rows), {'2025-12-31':'18.18'})
        for bad in (end,b'12/30/2025,,,,18\n',b'12/31/2025,,,,0\n'):
            with self.assertRaises(ValueError):
                src.parse_index(header+end+bad)

    def test_fail_closed(self):
        for name in src.HASHES:
            raw = (src.HERE/name).read_bytes()
            with self.assertRaises(ValueError):
                src.records(name, raw+b'\n', self.dates)
            with self.assertRaises(ValueError):
                src.records(name, raw, self.dates[1:])
        for x in (math.nan,math.inf,None,False,-1,0,99):
            with self.assertRaises(ValueError):
                src.reconcile(['a','b'], [100,x], [100,99], [0,1], [1,1])


if __name__ == '__main__':
    unittest.main()
