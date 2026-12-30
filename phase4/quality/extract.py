"""Reconstruct the compact daily data from the public archives in sources.json."""
import csv, gzip, hashlib, io, json, zipfile
from pathlib import Path
from datetime import datetime, timezone

HERE = Path(__file__).resolve().parent
RAW = HERE / 'raw'

def extract():
    with zipfile.ZipFile(RAW/'qu.zip').open('WIKI_PRICES.csv') as f:
        wiki = next(f) + b''.join(row for row in f if row.startswith((b'AGN,',b'CHTR,',b'RAI,')) and b'2014'<=row.split(b',')[1]<b'2017')
    with zipfile.ZipFile(RAW/'sp300.zip').open('sp500_stocks.csv') as f:
        sp = next(f)+b''.join(row for row in f if row.startswith((b'2020-', b'2019-12-')) and row.split(b',')[1]==b'HWM')
    with zipfile.ZipFile(RAW/'tsaustin.zip') as z:
        def pick(name):
            with z.open('stocks_latest/'+name+'_latest.csv') as f:
                return next(f)+b''.join(row for row in f if row.startswith((b'"LEG"',b'"TIF"',b'"ARNC"')) and b'2020-' in row[:18])
        stocks,div = pick('stock_prices'), pick('dividends')
    return format_data(wiki, sp, stocks, div)


def format_data(wiki, sp, stocks, div):
    def records(b):
        return csv.DictReader(io.StringIO(b.decode()))
    out = []
    for r in records(wiki):
        symbol,day=r['ticker'],r['date']
        start={'AGN':'2014-07-01','RAI':'2015-06-12','CHTR':'2016-05-18'}.get(symbol)
        if start and start<=day<=start[:4]+'-12-31':
            out.append((day,{'AGN':'ACT'}.get(symbol,symbol),r['close'],r['adj_close'],r['volume'],0))
    for key,symbol,first in [('srcbti','BTI','2017-07-24'), ('bkrfeed','BHGE','2017-07-03')]:
        raw=gzip.decompress((HERE/(key+'.gz')).read_bytes())
        x=json.loads(raw)['chart']['result'][0]
        assert x['meta']['currency']=='USD' and x['meta']['symbol']==('BKR' if key=='bkrfeed' else 'BTI')
        q=x['indicators']['quote'][0]
        for ts,close,adj,v in zip(x['timestamp'],q['close'],x['indicators']['adjclose'][0]['adjclose'],q['volume'],strict=True):
            day=datetime.fromtimestamp(ts,timezone.utc).date().isoformat()
            if first<=day<='2017-12-31': out.append((day,symbol,close,adj,v,0))
    for r in records(sp):
        if r['Symbol']=='HWM' and r['Date']>='2020-03-26':
            out.append((r['Date'],'HWM',r['Close'],r['Adj Close'],r['Volume'],0))
    dividends={(r['date'],r['symbol']):r['dividend'] for r in records(div)}
    for r in records(stocks):
        d,k=r['date'],r['symbol']
        if d>='2020-04-01' and k in ('ARNC','LEG','TIF'):
            assert float(r['split_coefficient'])==1
            # These vendor "adjusted" prices omit some distributions. Compound ex-date returns separately.
            out.append((d,k,r['close'],'',r['volume'],dividends.get((d,k),0)))
    buf=io.StringIO()
    w=csv.writer(buf,lineterminator='\n')
    w.writerow(['date','symbol','close','adjusted','volume','distribution'])
    w.writerows(sorted(out))
    return buf.getvalue().encode()


if __name__=='__main__':
    for k in ('qu.zip','sp300.zip','tsaustin.zip'):
        with (RAW/k).open('rb') as f:
            assert hashlib.file_digest(f,'sha256').hexdigest()==json.loads((HERE/'sources.json').read_text())[k]['sha256']
    assert extract()==(HERE/'daily.csv').read_bytes()
