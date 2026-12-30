import unittest
import gzip,json
from datetime import timedelta
from unittest.mock import patch
import pandas as pd
import numpy as np
from . import daily as live
from .official import parse,select,utc,ROOT,BASE
from .compare import DIR,FEATURES,impute
from observatory.parse import instant

class Sources(unittest.TestCase):
    def test_date_lag(self):
        rows={'2025-01-02':4,'2025-01-03':9,'2025-01-06':1}
        self.assertEqual(select(rows,'2025-01-03',False)[1],4)
        self.assertEqual(select(rows,'2025-01-03')[1],9)
        with self.assertRaises(ValueError):select(rows,'2025-02-01')

    def test_bad_feeds(self):
        for raw in [b'DATE,VVIX\n02/10/2025,NaN',b'DATE,SKEW\n02/10/2025,20',
                    b'DATE,VVIX\n02/10/2025,21\n02/10/2025,22']:
            with self.assertRaises(ValueError):parse('VVIX',raw,2025)
        with self.assertRaises(ValueError):parse('SOFR',b'{"refRates":[{"type":"EFFR"}]}',2026)

    def test_news(self):
        when=instant('2026-12-28T13:30:00+00:00')
        doc=b"""<rss xmlns:n="http://nasdaq.com/reference/feeds/1.0"><channel><title>AAPL Feed</title>
        <item><title>News</title><n:tickers>AAPL,GOOG,AAPL</n:tickers><link>https://www.nasdaq.com/a</link>
        <pubDate>Mon, 28 Dec 2026 13:00:00 GMT</pubDate></item></channel></rss>"""
        def items(raw):return live.headlines('Nasdaq AAPL',raw,when)
        self.assertEqual(items(doc)[0]['tickers'],['AAPL','GOOG'])
        for a,b in [(b'13:00',b'14:00'),(b' GMT',b''),(b'https',b'http'),
                    (b'AAPL,GOOG,AAPL',b'GOOG'),(b'28 Dec',b'11 Dec')]:
            self.assertFalse(items(doc.replace(a,b)))
        with self.assertRaises(ValueError):items(doc.replace(b'AAPL Feed',b'GOOG Feed'))

    def test_known_at(self):
        first=sorted(live.SNAPS.glob('*.json.gz'))[0]
        src=json.loads(gzip.decompress(first.read_bytes()))
        with self.assertRaises(ValueError):live.asof(src['started'])
        with self.assertRaises(ValueError):live.asof((utc()+timedelta(days=1)).isoformat())
        out=live.asof(src['asOf'])
        self.assertTrue(all(x['published']<=x['received']<=x['firstSeen']==src['asOf'] for x in out['news']))
        self.assertEqual(len({x['url'] for x in out['news']}),len(out['news']))
        src['sources'][0]['rows'][0]['value']=-99
        with self.assertRaises(ValueError):live.check_snap(src,True)

    def test_imputation(self):
        x=np.array([[1.],[3.],[np.nan],[9999.],[np.nan]])
        train=np.arange(len(x))<3
        a,b=impute(x,train,~train)
        self.assertEqual(a[-1],2)
        self.assertEqual(b[-1],2)
        self.assertTrue(np.isnan(x[-1]))

    def test_results(self):
        # Recompute the event and loss without the model module's target function.
        a=pd.read_parquet(DIR/'forecasts.parquet')
        b=pd.read_parquet(ROOT/'phase2/inputs.parquet',columns=['date','ticker','y_ret1','y_ret3','y_known1','y_known3'])
        p=a.merge(b,on=['date','ticker'],validate='1:1')
        self.assertEqual(len(a),len(p))
        self.assertTrue((p[['y_known1','y_known3']]<'2026-01-01').all().all())
        event=((p.y_ret1<=-.07)|(p.y_ret3<=-.12)).astype(int)
        np.testing.assert_array_equal(p.loss_event,event)
        s=pd.read_csv(DIR/'results.csv')
        for key in FEATURES:
            loss=(p[key]-event)**2
            np.testing.assert_allclose(s.loc[s.inputs==key,'brier'],[loss.mean(),*loss.groupby(p.year).mean()],atol=1e-12)
        for c in json.loads((DIR/'folds.json').read_text()):
            self.assertLess(c['latestOutcome'],c['cutoff'])
            self.assertEqual(c['trainingMonths'],108)

    def test_join(self):
        x=pd.read_parquet(DIR/'research.parquet')
        self.assertFalse(x[['date','ticker']].duplicated().any())
        self.assertFalse(any(k.startswith(('y_','n_','unshared_')) for k in x))
        self.assertEqual(len(x),88090)
        for k in ['finra_date','VIX_asof','VIX3M_asof','VVIX_asof','SKEW_asof','UST_asof']:
            self.assertTrue((x[k]<x.date).all())
        self.assertTrue(x.loc[x.VIX_asof!=x.VIX3M_asof,'vix3m_less_vix'].isna().all())
        self.assertTrue(x.loc[x.e_available==0,'e_earnings90'].isna().all())
        self.assertTrue(x.loc[x.finra_status!='observed','finra_ratio'].isna().all())
