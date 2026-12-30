"""Research-only volatility and interest rates, sourced directly from publishers."""
import csv, gzip, io, json, time
from datetime import date, datetime, timezone
from pathlib import Path
from urllib import request, error
from observatory.parse import valid, day, numeric, xml
from observatory.run import digest, put

BASE=Path(__file__).resolve().parent
ROOT=BASE.parent
CBOE=['VIX','VIX3M','VVIX','SKEW']
YIELDS={'3M':'BC_3MONTH','2Y':'BC_2YEAR','10Y':'BC_10YEAR','30Y':'BC_30YEAR'}
def links(year):
    return {**{k:f'https://cdn.cboe.com/api/global/us_indices/daily_prices/{k}_History.csv' for k in CBOE},
            'UST':f'https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml?data=daily_treasury_yield_curve&field_tdr_date_value={year}',
            'SOFR':'https://markets.newyorkfed.org/api/rates/secured/sofr/last/10.json',
            'EFFR':'https://markets.newyorkfed.org/api/rates/unsecured/effr/last/10.json'}

def utc():return datetime.now(timezone.utc)

def download(url):
    reason=''
    for attempt in range(2):
        try:
            start=utc()
            req=request.Request(url,headers={'User-Agent':'Strata research reader 1.0'})
            with request.urlopen(req,timeout=12) as r:
                valid(r.status==200 and r.geturl().startswith('https://'),'Invalid response')
                body=r.read(2500001)
                valid(0<len(body)<=2500000,'Body outside size limit')
                return body,dict(url=url,started=start.isoformat(),received=utc().isoformat(),
                    modified=r.headers.get('Last-Modified'),sha256=digest(body))
        except (OSError,ValueError) as ex:
            reason=type(ex).__name__+' '+str(ex)[:140]
            if isinstance(ex,error.HTTPError) and ex.code<500:break
            if not attempt:time.sleep(1)
    raise ValueError(reason)

def parse(key,body,year):
    rows={}
    def add(d,values):
        valid(day(d) not in rows,'Duplicate date')
        rows[d]={k:numeric(v) for k,v in values.items()}
        for k,v in rows[d].items():
            valid(0<v<1000 if k in CBOE else -10<v<50,'Implausible rate or volatility')
    if key in CBOE:
        raw=csv.DictReader(io.StringIO(body.decode('utf-8-sig')))
        fields=['DATE','OPEN','HIGH','LOW','CLOSE'] if key in ('VIX','VIX3M') else ['DATE',key]
        valid(raw.fieldnames==fields,'Wrong index schema')
        for r in raw:
            d=datetime.strptime(r['DATE'],'%m/%d/%Y').date().isoformat()
            add(d,{key:r[fields[-1]]})
    elif key=='UST':
        tree=xml(body)
        valid(tree.findtext('./{*}title')=='DailyTreasuryYieldCurveRateData','Wrong Treasury feed')
        for r in tree.findall('./{*}entry/{*}content/{*}properties'):
            d=r.findtext('{*}NEW_DATE','')[:10]
            valid(d[:4]==str(year),'Wrong curve year')
            obs={k:r.findtext('{*}'+v) for k,v in YIELDS.items()}
            if any(obs.values()):add(d,obs)  # Federal holidays can have empty rows.
    elif key in ('SOFR','EFFR'):
        for row in json.loads(body)['refRates']:
            valid(row['type']==key,'Wrong policy rate')
            add(row['effectiveDate'],{key:row['percentRate']})
    else:raise ValueError('Unknown instrument')
    valid(rows,'Missing observations')
    return rows

def select(rows,cutoff,inclusive=True):
    day(cutoff)
    relevant=[d for d in rows if d<cutoff or (inclusive and d==cutoff)]
    valid(relevant,'No earlier data')
    d=max(relevant)
    age=(date.fromisoformat(cutoff)-date.fromisoformat(d)).days
    valid(age<=7,'Observation over seven days old')
    return d,rows[d]

def store_raw(folder,info,raw):
    path=folder/(info['sha256']+'.gz')
    if not path.exists():put(path,gzip.compress(raw,mtime=0))
    else:valid(digest(gzip.decompress(path.read_bytes()))==info['sha256'],'Evidence mismatch')

def raw_bytes(folder,info):
    h=info['sha256']
    valid(len(h)==64 and all(c in '0123456789abcdef' for c in h),'Invalid evidence ID')
    data=gzip.decompress((folder/(h+'.gz')).read_bytes())
    valid(digest(data)==h,'Changed evidence')
    return data
