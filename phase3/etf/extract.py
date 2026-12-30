"""Offline reproduction from the six archived Yahoo daily responses, never used to place orders."""
from datetime import datetime
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys
from zoneinfo import ZoneInfo

import pandas as pd
from frequency.market import Market

HERE=Path(__file__).resolve().parent
NY=ZoneInfo('America/New_York')
URL='https://query1.finance.yahoo.com/v8/finance/chart/{}?range=20y&interval=1d&events=div%2Csplits'
TICKERS=('BIL','SHY','IEF','TLT','GLD','USMV')


def day(timestamp):
    return datetime.fromtimestamp(timestamp,NY).date().isoformat()


def extract(folder):
    calendar=Market().calendar
    calendar=calendar[(calendar>='2010-01-01')&(calendar<='2025-12-31')]
    assert len(calendar)==4024
    sessions=sha256('\n'.join(calendar).encode()).hexdigest()
    files=[]
    parts=[]
    for t in TICKERS:
        source=(folder/(t+'.json')).read_bytes()
        r=json.loads(source)['chart']['result'][0]
        m=r['meta']
        assert m['currency']=='USD' and m['instrumentType']=='ETF' and m['symbol']==t
        assert m['dataGranularity']=='1d' and m['exchangeTimezoneName']=='America/New_York'
        dates=[day(time) for time in r['timestamp']]
        assert dates==sorted(set(dates))
        item=dict(ticker=t,name=m['longName'],url=URL.format(t),rawSha256=sha256(source).hexdigest(),
                  exchange=m['exchangeName'],archiveFirst=dates[0])
        files.append(item)
        if t=='USMV':
            assert dates[0]=='2011-10-20'
            item['omitted']='No coverage beginning January 2010'
            continue
        v=r['indicators']
        q=v['quote'][0]
        values=pd.DataFrame(dict(ticker=t,close=q['close'],volume=q['volume'],
                                 adjusted=v['adjclose'][0]['adjclose']),index=dates)
        values.index.name='date'
        values=values.loc['2010-01-01':'2025-12-31'].copy()
        assert values.index.equals(calendar) and values[['close','volume','adjusted']].gt(0).all().all()
        events=r.get('events',{})
        dividends={}
        for k,ev in events.get('dividends',{}).items():
            d=day(ev['date'])
            if not '2010-01-01'<=d<='2025-12-31':continue
            assert d in values.index and d not in dividends and ev['amount']>0
            dividends[d]=ev['amount']
        values['distribution']=[dividends.get(d,0.) for d in values.index]
        values['volume']=values.volume.astype('int64')
        item['sessions']=len(values)
        item['events']=len(dividends)
        item['splits']={day(ev['date']):ev['splitRatio'] for ev in events.get('splits',{}).values()
                        if day(ev['date']) in values.index}
        parts.append(values.reset_index())
    obs=pd.concat(parts).sort_values(['date','ticker']).to_csv(index=False).encode()
    archive=gzip.compress(obs,compresslevel=7,mtime=0)
    meta=dict(source='Yahoo Finance daily chart',capturedUTC='2026-12-28',
              calendar=sessions,rawCsvSha256=sha256(obs).hexdigest(),sources=files)
    return archive,meta


if __name__=='__main__':
    archive,meta=extract(Path(sys.argv[1]))
    expected=HERE/'manifest.json'
    if expected.exists():
        assert json.loads(expected.read_text())==meta
        assert gzip.decompress(archive)==gzip.decompress((HERE/'observations.csv.gz').read_bytes())
    else:
        (HERE/'observations.csv.gz').write_bytes(archive)
        expected.write_text(json.dumps(meta,indent=2)+'\n')
    print(meta['rawCsvSha256'],meta['calendar'])

