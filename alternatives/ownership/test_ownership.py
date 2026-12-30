"""Offline checks against the published 13F evidence bundle."""
import json
import unittest

import pandas as pd
from pandas.testing import assert_frame_equal

from .build import BASE, HERE, ROOT, FEATURES, align, build, quarterly, timeline
from .extract import day, readxml
from .fetch import digest


class OwnershipTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.panel = pd.read_parquet(HERE / 'panel.parquet')
        cls.m = pd.read_csv(HERE / 'filings.csv')
        cls.p = pd.read_parquet(HERE / 'positions.parquet')
        cls.l = pd.read_csv(HERE / 'links.csv')

    def test_metadata(self):
        manifest = json.loads((HERE / 'manifest.json').read_text())
        for path, sha in manifest['sha256'].items():
            self.assertEqual(digest((ROOT / path).read_bytes()), sha)
        sources = pd.read_csv(HERE / 'sources.csv').set_index('source')
        self.assertTrue(sources.index.is_unique)
        self.assertEqual(len(self.m), 200)
        self.assertEqual(len(timeline(self.m)), 50)
        for row in self.m.to_dict('records'):
            source = sources.loc[row['accession'] + '.xml']
            self.assertTrue(source.url.startswith('https://www.sec.gov/Archives/edgar/data/'))
            self.assertIn(row['accession'].replace('-', ''), source.url)
            self.assertEqual(row['sha256'], source.sha256)
            self.assertEqual(row['public'], day(row))
            self.assertGreater(row['public'], row['report'])

    def test_alignment_and_replay(self):
        inputs = pd.read_parquet(BASE, columns=['date','ticker'])
        expected = inputs[inputs.date >= '2010-12'].reset_index(drop=True)
        assert_frame_equal(expected, self.panel[['date','ticker']])
        assert_frame_equal(build(), self.panel)
        self.assertFalse(expected.duplicated().any())

    def test_public_clock(self):
        obs = self.panel.dropna(subset=['own_active'])
        self.assertEqual(len(obs), 70610)
        self.assertEqual(obs.date.min(), '2013-08-29')
        self.assertTrue(obs.own_breadth.isin([0, 1/3, 2/3, 1]).all())
        masked = self.panel[self.panel.own_active.isna()]
        self.assertTrue(masked[FEATURES + ['own_report','own_asof']].isna().all().all())
        pubs = self.m.groupby('report').public.max()
        for row in obs[['date','own_report','own_asof']].drop_duplicates().itertuples():
            clock = pd.Timestamp(row.date) - pd.Timedelta(days=3)
            latest = pubs[pubs <= clock.date().isoformat()].index[-1]
            self.assertEqual(row.own_report, latest)
            self.assertEqual(row.own_asof, pubs[latest])
            self.assertLessEqual((pd.Timestamp(row.date)-pd.Timestamp(latest)).days, 155)
        self.assertFalse((obs.own_report == '2015-09-30').any())
        self.assertTrue(obs[obs.own_report == '2015-12-31'].own_change.isna().all())

    def test_gate_missing_and_duplicates(self):
        m = self.m
        with self.assertRaises(ValueError):
            timeline(m.iloc[:-1])
        t = quarterly(m, self.p, self.l)
        first = t.iloc[0]
        bad = pd.concat([self.l, self.l.loc[self.l.security == first.security]])
        reduced = quarterly(m, self.p, bad)
        self.assertFalse((reduced.security == first.security).any())
        q = timeline(m).iloc[:1]
        f = pd.DataFrame(dict(date=['2013-08-16','2013-08-17','2013-09-15','2013-12-20'],
                              ticker='EX', security=first.security,
                              start_date=['2013-01-01','2013-01-01','2013-07-01','2013-01-01']))
        self.assertEqual(align(f,q,t).own_active.notna().tolist(), [False, True, False, False])

    def test_consecutive_change(self):
        a = self.panel[self.panel.ticker == 'AAPL'].set_index('date')
        def active(report):
            weights = {}
            stock = self.l[self.l.ticker == 'AAPL'].iloc[0].stock
            for r in self.m[self.m.report == report].itertuples():
                selected = self.p[(self.p.stock == stock) & (self.p.accession == r.accession)]
                weights[r.manager] = selected.value.sum() / r.total
            return (weights['FMR'] + weights['Dodge'] + weights['Primecap']) / 3 - weights['Vanguard']
        row = a.loc['2025-11-26']
        self.assertAlmostEqual(row.own_active, active('2025-09-30'))
        self.assertAlmostEqual(row.own_change, active('2025-09-30') - active('2025-06-30'))

    def test_raw_shares(self):
        def row(n, typ='SH', option=''):
            return (f'<infoTable><nameOfIssuer>Issuer</nameOfIssuer><titleOfClass>COM</titleOfClass>'
                    f'<cusip>{n}</cusip><value>30</value><shrsOrPrnAmt><sshPrnamt>5</sshPrnamt>'
                    f'<sshPrnamtType>{typ}</sshPrnamtType></shrsOrPrnAmt>{option}</infoTable>')
        body = ''.join(row(n) for n in range(21))
        body += row(0) + row(1,'PRN') + row(2,option='<putCall>Call</putCall>')
        got, total, n = readxml(('<informationTable>' + body + '</informationTable>').encode())
        self.assertEqual((got['0'][2:],total,n), ([60,10],660,22))
        self.assertEqual(got['1'][2:], [30,5])
        self.assertEqual(got['2'][2:], [30,5])


if __name__ == '__main__':
    unittest.main()
