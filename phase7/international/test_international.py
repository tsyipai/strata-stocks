"""Offline tests use the retained prices, event evidence and US sessions only."""
import csv
import math
import unittest
from unittest.mock import patch

from . import source as src


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


class International(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.daily = read(src.HERE/'prices.csv')
        cls.checks = read(src.HERE/'checks.csv')
        cls.dates = [r['date'] for r in cls.daily]

    def test_order_and_coverage(self):
        report = src.verify()
        self.assertEqual((len(self.dates), len(set(self.dates)), report['sessions']), (5535,)*3)
        self.assertEqual((self.dates[0], self.dates[-1]), ('2004-01-02', '2025-12-31'))
        self.assertEqual(self.dates, [r['date'] for r in read(src.PACKAGED)
                                      if '2004-01-01' <= r['date'] <= '2025-12-31'])
        self.assertEqual(self.dates, [r['date'] for r in self.checks])
        self.assertFalse(set(self.dates) & {'2004-06-11', '2012-10-29', '2012-10-30', '2025-01-09'})
        for s, count in [('EFA', 41), ('EEM', 44)]:
            stats = report['source'][s]
            self.assertEqual((stats['dividends'], stats['pairedReturns']), (count, 5534))
            self.assertTrue(all(math.isfinite(float(r[s])) and float(r[s]) > 0 for r in self.daily))
            self.assertLess(stats['maxErrorBp'], .011)

    def test_no_fills_or_date_shifts(self):
        for dates in [self.dates[1:], self.dates+[self.dates[-1]],
                      ['2004-01-01', *self.dates[1:]], self.dates[::-1]]:
            with self.assertRaises(ValueError):
                src.sessions(dates)

    def test_dividends_and_splits(self):
        for s in ('EFA', 'EEM'):
            split_dates = []
            for i, row in enumerate(self.checks[1:], 1):
                adj_ratio = float(self.daily[i][s])/float(self.daily[i-1][s])
                px_ratio = float(row[s+'_close'])/float(self.checks[i-1][s+'_close'])
                dividend = float(row[s+'_dividend'])
                if dividend:
                    # Infer the distribution from the ratio between successive adjustment factors.
                    inferred = (1-px_ratio/adj_ratio)*float(self.checks[i-1][s+'_close'])
                    self.assertAlmostEqual(dividend, inferred, delta=.0001)
                else:
                    self.assertAlmostEqual(adj_ratio, px_ratio, delta=.000002)
                if float(row[s+'_split']) != 1:
                    self.assertEqual(float(row[s+'_split']), 3)
                    split_dates.append(row['date'])
            self.assertEqual(split_dates, ['2005-06-09'] + (['2008-07-24'] if s == 'EEM' else []))

    def test_reject_tampering(self):
        p, c = ((src.HERE/name).read_bytes() for name in ('prices.csv', 'checks.csv'))
        with self.assertRaises(ValueError):
            src.audit(p+b'\n', c)
        with self.assertRaises(ValueError):
            src.audit(p, c+b'\n')
        for bad in (float('nan'), 0, -1, float('inf'), None, True, 99):
            with self.assertRaises(ValueError):
                src.reconcile(['a', 'b'], [100, bad], [100, 99], [0, 1], [1, 1])

    def test_earlier_dividend_excluded(self):
        stamps = [1073053800, 1073313000]
        self.assertEqual(src.day(src.PRIOR_EVENT['date']), '2003-12-31')
        self.assertEqual(src.day(stamps[0]), '2004-01-02')
        q = dict(meta=dict(symbol='EEM', instrumentType='ETF', fullExchangeName='NYSEArca',
                           currency='USD', exchangeTimezoneName='America/New_York', dataGranularity='1d'),
                 timestamp=stamps, indicators=dict(adjclose=[dict(adjclose=[90, 91])],
                                                   quote=[dict(close=[90, 91])]),
                 events=dict(splits={}, dividends={'1073053800': dict(date=1072881000, amount=.013444)}))
        chart = dict(error=None, result=[q])
        with patch.object(src, 'sessions'):
            self.assertEqual(src.parse(chart, 'EEM')[2][0], (90, 0, 1))
            with self.assertRaises(ValueError):
                src.parse(chart, 'EFA')
            q['events']['dividends']['1073053800']['date'] = stamps[1]
            with self.assertRaises(ValueError):
                src.parse(chart, 'EEM')


if __name__ == '__main__':
    unittest.main()
