"""Offline validation of clock, provenance, ambiguous news, receipts and SEC events."""
from datetime import datetime,timedelta,timezone
import json,gzip,unittest,tempfile
from pathlib import Path
from unittest.mock import patch
from . import parse as p
from . import run as r

UTC=timezone.utc
NOW=datetime(2026,12,28,13,5,tzinfo=UTC)
TS=NOW.isoformat()
def quote(at):
    return r.encode(dict(chart=dict(error=None,result=[dict(meta=dict(
        symbol='SPY',currency='USD',dataGranularity='1d',regularMarketTime=at.timestamp(),regularMarketPrice=101),
        timestamp=[datetime(2026,12,d,15,tzinfo=UTC).timestamp() for d in (23,24)],
        indicators=dict(quote=[dict(close=[100,101])],adjclose=[dict(adjclose=[99,101])]))])))

class Tests(unittest.TestCase):
    def test_clock(self):
        t=datetime(2026,12,24,18,tzinfo=UTC)
        row=p.quote('SPY',quote(t),NOW,'2026-12-24')[0]
        self.assertAlmostEqual(row['change'],101/99-1)
        for stamp in (t-timedelta(minutes=10),t-timedelta(days=1),NOW+timedelta(hours=1)):
            with self.assertRaises(ValueError):p.quote('SPY',quote(stamp),NOW,'2026-12-24')
        with self.assertRaises(ValueError):p.quote('QQQ',quote(t),NOW,'2026-12-24')

    def test_fred(self):
        raw=b'observation_date,UNRATE\n2026-10-01,4.1\n2026-11-01,4.0\n2027-03-01,4.2\n'
        self.assertEqual(p.macro('UNRATE',raw,NOW)[0]['date'],'2026-11-01')
        with self.assertRaises(ValueError):p.macro('UNRATE',raw.replace(b'4.0',b'NaN'),NOW)

    def test_rss(self):
        body=b'<item><link>https://example.com</link><pubDate>Mon, 28 Dec 2026 12:30:00 GMT</pubDate><title>Shares surge</title></item>'
        raw=b'<rss><channel>'+body+body.replace(b'12:30',b'15:30')+body.replace(b'https:',b'javascript:')+b'</channel></rss>'
        a=p.news('example',raw,NOW)
        self.assertEqual(len(a),1)
        self.assertEqual(a[0]['tone'],1)
        with self.assertRaises(ValueError):p.xml(b'<!DOCTYPE rss><rss/>')

    def test_earnings_and_publication(self):
        keys='form filingDate acceptanceDateTime accessionNumber items primaryDocument'.split()
        rows=[['8-K','2026-12-28',TS,'0000000001-26-000001','2.02,9.01','a.htm'],
              ['8-K','2026-12-28',TS,'0000000001-26-000002','1.01','b.htm'],
              ['4','2026-12-28',(NOW+timedelta(minutes=1)).isoformat(),'0000000001-26-000003','','form4.xml']]
        b=r.encode(dict(cik=1,filings=dict(recent=dict(zip(keys,zip(*rows))))))
        a=p.filings('X',1,b,NOW)
        self.assertEqual([x['kind'] for x in a],['earnings','filing'])
        with self.assertRaises(ValueError):p.filings('X',2,b,NOW)

    def test_report_filter(self):
        body=b"""<ownershipDocument><reportingOwner>hidden</reportingOwner><issuer><issuerCik>1</issuerCik></issuer><documentType>4</documentType>
        <nonDerivativeTable><nonDerivativeTransaction>
        <transactionDate><value>2026-12-27</value></transactionDate><transactionCoding><transactionCode>P</transactionCode></transactionCoding>
        <transactionAmounts><transactionShares><value>100</value></transactionShares>
        <transactionAcquiredDisposedCode><value>A</value></transactionAcquiredDisposedCode></transactionAmounts>
        </nonDerivativeTransaction></nonDerivativeTable></ownershipDocument>"""
        for code,act in [(b'P','purchase'),(b'A','other'),(b'S','other')]:
            raw=body.replace(b'>P<',b'>'+code+b'<')
            redacted=r.scrub({'name':'transactions'},raw)
            self.assertNotIn(b'hidden',redacted)
            row=p.transactions('X',1,'ABC','https://example',redacted,NOW)[0]
            self.assertEqual(row['action'],act)
            self.assertIsNone(row['price'])

    def test_replay(self):
        with tempfile.TemporaryDirectory() as d:
            dest=Path(d)
            with patch.object(r,'OBJECTS',dest/'objects'),patch.object(r,'SNAPS',dest/'snaps'),patch.object(r,'PUBLISHED',dest/'current.json'),patch.object(r,'jobs',return_value=[dict(name='macro',key='UNRATE',url='https://fred.example/test')]):
                def success(task,session):
                    raw=b'observation_date,UNRATE\n2026-10-01,4.1\n2026-11-01,4.0\n'
                    digest=r.digest(raw)
                    r.put(r.OBJECTS/(digest+'.gz'),gzip.compress(raw,mtime=0))
                    clock=r.now()
                    return dict(task=task,rows=p.parse(task,raw,clock,session),started=clock.isoformat(),
                            received=clock.isoformat(),object=digest,sha256=digest)
                ticks=iter(NOW+timedelta(seconds=i) for i in range(10))
                with patch.object(r,'fetch',side_effect=success),patch.object(r,'now',side_effect=ticks):
                    first_data=r.collect()
                    r.collect()
                from .history import asof
                with patch.object(r,'now',return_value=NOW+timedelta(days=1)):
                    self.assertEqual(asof(first_data['asOf'],True),first_data)
                    with self.assertRaises(LookupError):asof((NOW-timedelta(days=1)).isoformat())
                    with self.assertRaises(ValueError):asof((NOW+timedelta(days=2)).isoformat())
                    with self.assertRaises(ValueError):asof('2026-12-28T13:00:00')
                self.assertEqual(r.scan(True)[3],2)
                first=next(r.SNAPS.glob('*.gz'))
                snap=json.loads(gzip.decompress(first.read_bytes()))
                snap['records'][0]['rows'][0]['value']=9.
                first.write_bytes(gzip.compress(r.encode(snap)))
                with self.assertRaises(ValueError):r.scan(True)

    def test_partial_source(self):
        records=[dict(task=dict(name='quotes',key='A'),object=None,rows=[]),
                 dict(task=dict(name='quotes',key='B'),object='abc',received=TS,rows=[dict(ticker='B',date='2026-12-24')])]
        a=r.aggregate(dict(asOf=TS,session='2026-12-24',omitted=0,records=records))
        self.assertEqual(a['sources'][0]['status'],'partial')
        self.assertEqual(a['sources'][0]['failed'],1)
        self.assertEqual([q['ticker'] for q in a['quotes']],['B'])
        self.assertTrue(a['warnings'])

    def test_transient_retry(self):
        url='https://example.com'
        task=dict(name='macro',key='UNRATE',url=url)
        with patch.object(r.request,'urlopen',side_effect=OSError('test')),patch.object(r.time,'sleep'):
            a=r.fetch(task,'2026-12-24')
            self.assertEqual(len(a['attempts']),3)
            self.assertFalse(a['rows'])
        with patch.object(r.request,'urlopen',side_effect=r.error.HTTPError(url,429,'rate limit',{},None)),patch.object(r.time,'sleep'):
            a=r.fetch(task,'2026-12-24')
            self.assertEqual(len(a['attempts']),1)

    def test_dedup(self):
        snap={'asOf':TS,'records':[dict(task=dict(name='news'),rows=[dict(url='a',published=TS)])]}
        cache={}
        r.month_add(cache,snap);r.month_add(cache,snap)
        self.assertEqual(len(cache['2026-12']['stories']),1)

if __name__=='__main__':unittest.main()

