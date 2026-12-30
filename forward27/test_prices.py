"""Offline checks for the B–G adjusted price reader. Never touches paper state."""
from datetime import datetime, timezone
from hashlib import sha256
import json
import pathlib
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import unquote
from zipfile import ZipFile

import pandas as pd
from forward27 import prices as p


def local(s):
    return datetime.fromisoformat(s).replace(tzinfo=p.NY)


STAMP = local('2026-12-24 17:00')
START = '2026-12-23'
END = '2026-12-24'


def report(symbol):
    return dict(meta=dict(symbol=symbol, currency='USD', regularMarketPrice=42.,
                          instrumentType='ETF' if symbol in {'SPY', 'QQQ'} else
                                         'INDEX' if symbol in p.INDEX else 'EQUITY',
                          regularMarketTime=local('2026-12-24 13:00').timestamp(),
                          dataGranularity='1d', exchangeTimezoneName='America/New_York'),
                timestamp=[local(d+' 09:30').timestamp() for d in [START, END]],
                indicators=dict(quote=[dict(close=[41., 42.])], adjclose=[dict(adjclose=[40., 42.])]))


def raw(chart):
    return json.dumps(dict(chart=dict(result=[chart],error=None))).encode()


def response(url):
    symbol = unquote(url.split('/')[-1].split('?')[0])
    return raw(report(symbol))


class Clock(unittest.TestCase):
    def test_market_clock(self):
        previous = '2026-12-23'
        self.assertEqual(p.last_session(local(END+' 16:14:59')), previous)
        self.assertEqual(p.last_session(local(END+' 16:15')), END)
        self.assertEqual(p.last_session(local('2026-12-27 20:00')), END)
        self.assertEqual(p.last_session(local('2027-01-04 16:14')), '2026-12-31')
        self.assertEqual(p.last_session(datetime(2027,7,6,20,15,tzinfo=timezone.utc)), '2027-07-06')
        self.assertEqual(p.last_session(local('2028-01-12 18:00')), p.FINAL)
        with self.assertRaises(ValueError):
            p.last_session(datetime(2027,3,15))

    def test_calendar(self):
        days = p.sessions('2027-01-01', p.FINAL)
        self.assertEqual((days[0],days[-1],len(days)), ('2027-01-04',p.FINAL,251))
        self.assertNotIn('2027-06-18',days)
        self.assertNotIn('2027-07-05',days)
        self.assertNotIn('2027-12-24',days)
        self.assertEqual(p.sessions('2025-01-09','2025-01-09'),[])
        self.assertEqual(p.sessions('2027-11-25','2027-11-28'),['2027-11-26'])
        with self.assertRaises(ValueError):
            p.sessions('2027-12-31','2028-01-02')


@patch.object(p,'_now',return_value=STAMP)
class Prices(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.base = pathlib.Path(d.name)

    def test_adjusted_series_and_evidence(self, now):
        with patch.object(p,'_download',side_effect=response):
            names=['BRK.B','SPY','^VIX','^IRX','^TNX','QQQ']
            x=p.fetch(names,START,END,self.base)
            with self.assertRaises(FileExistsError):
                p.fetch(names,START,END,self.base)
        self.assertEqual(x.index.tolist(), [START, END])
        self.assertEqual(x.columns.tolist(), names)
        self.assertEqual(x['BRK.B'].tolist(), [40.,42.])
        root=self.base/'quotes'
        pd.testing.assert_frame_equal(x,pd.read_parquet(root/'close.parquet'))
        meta=json.loads((root/'manifest.json').read_text())
        for f,h in meta['files'].items():
            self.assertEqual(sha256((root/f).read_bytes()).hexdigest(),h)
        with ZipFile(root/'raw.zip') as archive:
            self.assertEqual(archive.read('BRK.B.json'),raw(report('BRK-B')))
            for symbol in names:
                self.assertEqual(sha256(archive.read(symbol+'.json')).hexdigest(),
                                 meta['sources'][symbol]['sha256'])

    def test_reject_preclose_and_non_session(self, now):
        with patch.object(p,'_download') as download:
            for bad in ['2026-12-25','2026-12-28']:
                with self.assertRaises(ValueError):
                    p.fetch(['SPY'],START,bad,self.base)
            for names in [['../path'],['BRK.B','BRK-B'],[]]:
                with self.assertRaises(ValueError):
                    p.fetch(names,START,END,self.base)
            now.return_value=local(END+' 16:14')
            with self.assertRaises(ValueError):
                p.fetch(['SPY'],START,END,self.base)
            download.assert_not_called()

    def test_bad_response_blocks_snapshot(self, now):
        for problem in ['partial','future','symbol','currency','daily','duplicate','ending','mismatch','zero','stale']:
            x=report('SPY')
            m=x['meta']
            if problem=='partial':m['regularMarketTime']=local(END+' 12:30').timestamp()
            if problem=='future':m['regularMarketTime']=local(END+' 18:00').timestamp()
            if problem=='symbol':m['symbol']='QQQ'
            if problem=='currency':m['currency']='EUR'
            if problem=='daily':m['dataGranularity']='5m'
            if problem=='duplicate':x['timestamp'][0]=x['timestamp'][1]
            if problem=='ending':x['indicators']['adjclose'][0]['adjclose'][1]=None
            if problem=='mismatch':m['regularMarketPrice']=25.
            if problem=='zero':x['indicators']['adjclose'][0]['adjclose'][0]=0.
            if problem=='stale':m['regularMarketTime']=local(START+' 16:00').timestamp()
            with self.subTest(problem), patch.object(p,'_download',return_value=raw(x)):
                with self.assertRaises(ValueError):
                    p.fetch(['SPY'],START,END,self.base,allow_missing=True)
                self.assertFalse((self.base/'quotes').exists())

    def test_partial_prices_are_explicit(self, now):
        def partial(url):
            if '/BA?' in url:raise OSError('feed unavailable')
            return response(url)
        with patch.object(p,'_download',side_effect=partial):
            with self.assertRaisesRegex(ValueError,'BA'):
                p.fetch(['AAPL','BA'],START,END,self.base)
            self.assertFalse((self.base/'quotes').exists())
            x=p.fetch(['AAPL','BA'],START,END,self.base,allow_missing=True)
            self.assertEqual(x.columns.tolist(),['AAPL','BA'])
            self.assertTrue(x.BA.isna().all())
            self.assertIn('BA',x.attrs['issues'])

    def test_macro_gap_allows_history_only(self, now):
        x=report('^TNX')
        x['indicators']['adjclose'][0]['adjclose'][0]=None
        def partial(url):
            return raw(x) if 'TNX' in url else response(url)
        with patch.object(p,'_download',side_effect=partial):
            df=p.fetch(['^TNX'],START,END,self.base)
            self.assertTrue(pd.isna(df.at[START,'^TNX']))
            x['indicators']['adjclose'][0]['adjclose'][1]=None
            with self.assertRaisesRegex(ValueError,'TNX'):
                p.fetch(['^TNX'],START,END,self.base/'again',allow_missing=True)


if __name__=='__main__':
    unittest.main()

