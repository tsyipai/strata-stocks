"""Collect historical Cboe Options volume exports, retaining a dated audit trail."""
from pathlib import Path
from datetime import datetime, timezone
import gzip,json,time
from urllib import request,parse,error
from enrichment.finra.fetch import digest,require,write,encode

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
CACHE=HERE/'.cache'
INPUT=ROOT/'phase2/inputs.parquet'
PRICES=ROOT/'lab/data/quotes.parquet'
BASE='https://www.cboe.com/us/options/market_statistics/historical_data/download/all_symbols/'
CROSS=['2010-11','2015-11','2020-11','2024-11','2025-10']
REPORTS=[str(i) for i in range(2010,2026)]+CROSS

def url(report):
    require(report in REPORTS,'Unknown period')
    month=int(report[-2:]) if '-' in report else ''
    q=dict(reportType='volume',month=month,year=report[:4],volumeType='sum',
           volumeAggType='daily' if month else 'monthly',exchanges='CBOE')
    return BASE+'?'+parse.urlencode(q)

def utc():
    return datetime.now(timezone.utc)

def stored(report):
    head=json.loads((CACHE/(report+'.json')).read_text())
    raw=gzip.decompress((CACHE/(report+'.csv.gz')).read_bytes())
    require(head['period']==report and head['url']==url(report),'Source URL mismatch')
    require(head['bytes']==len(raw) and head['sha256']==digest(raw),'Archive changed')
    require(datetime.fromisoformat(head['started'])<=datetime.fromisoformat(head['received'])<=utc(),'Bad download clock')
    return raw,head

def fetch(report):
    dest=CACHE/(report+'.json')
    if not dest.exists():
        target=url(report)
        for i in range(3):
            try:
                begin=utc()
                time.sleep(9)
                req=request.Request(target,headers={'User-Agent':'Strata research reader 1.0'})
                with request.urlopen(req,timeout=30) as reply:
                    require(reply.status==200 and reply.geturl()==target,'Unexpected response')
                    raw=reply.read(10_000_001)
                    end=utc()
                    require(100_000<len(raw)<=10_000_000 and raw.startswith(b'Trade '),'Malformed response')
                    headers=dict(http_date=reply.headers.get('Date'),modified=reply.headers.get('Last-Modified'))
                break
            except (OSError,ValueError) as exc:
                if i>=2:raise
                if isinstance(exc,error.HTTPError) and exc.code==429:
                    retry=exc.headers.get('Retry-After','60')
                    delay=max(60,int(retry)) if retry.isdigit() else 120
                    print('Cboe rate limit, hold seconds',delay,flush=True)
                    time.sleep(delay)
                    continue
                if isinstance(exc,error.HTTPError) and exc.code<500:raise
                time.sleep(1+i)
        meta=dict(period=report,url=target,started=begin.isoformat(),received=end.isoformat(),
                  bytes=len(raw),sha256=digest(raw),**headers)
        write(CACHE/(report+'.csv.gz'),gzip.compress(raw,mtime=0))
        write(dest,encode(meta))
    return stored(report)[1]

if __name__=='__main__':
    for report in REPORTS:
        m=fetch(report)
        print(report,m['bytes'],m['sha256'][:12],flush=True)
