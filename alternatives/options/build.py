"""Prior completed month of Cboe Options volume. Retrospective reports for research only."""
from io import BytesIO
import json
import numpy as np
import pandas as pd
from lab.identity import crosswalk,security_class
from .fetch import HERE,ROOT,PRICES,INPUT,CROSS,REPORTS,digest,require,write,encode,stored

KEYS=['date','ticker']
BASE=['month','ticker']
HEADER=['Options Class','Underlying','Product Type','Exchange','Volume']
ALIASES={'BRKB':'BRK.B','BFB':'BF.B'}

def extract(raw,report):
    daily='-' in report
    label='Trade Date' if daily else 'Trade Month'
    d=pd.read_csv(BytesIO(raw),keep_default_na=False,dtype='str')
    require(list(d)==[label]+HEADER and not d.empty,'Unexpected Cboe export format')
    require(d.Exchange.eq('CBOE').all() and d['Product Type'].isin(['I','S']).all(),'Exchange or type')
    require(not d.duplicated([label]+HEADER[:-1]).any() and d.Underlying.ne('').all(),'Duplicate or missing keys')
    require(d.Volume.str.fullmatch('[0-9]+').all(),'Malformed contract volume')
    d['Volume']=d.Volume.astype('int64')
    require((d.Volume>=0).all(),'Negative volume')
    d['stamp']=pd.to_datetime(d[label],format='%Y/%m/%d' if daily else '%Y/%m')
    d['month']=d.stamp.dt.strftime('%Y-%m')
    expected={report} if daily else {report+f'-{i:02}' for i in range(1,13)}
    require(set(d.month)==expected,'Incorrect calendar period')
    d=d[d['Product Type']=='S'].copy()
    d['ticker']=d.Underlying.replace(ALIASES)
    totals=d.groupby(BASE).Volume.sum().rename('volume')
    return totals,sorted(d.stamp.dt.strftime('%Y-%m-%d').unique()),len(d)

def market():
    px=pd.read_parquet(PRICES,columns=['SPY']).dropna()
    z=pd.Series(px.index,index=px.index,name='close')
    require(z.index.is_unique and z.index.is_monotonic_increasing,'Session calendar')
    return z.groupby(z.index.str[:7]).agg(first='first',last='last',sessions='size')

def history():
    cal=market()
    registry=[]
    months=[]
    for report in REPORTS:
        body,meta=stored(report)
        totals,dates,count=extract(body,report)
        if '-' in report:
            original=all_vol.loc[[report]]
            require(original.equals(totals),'Daily/monthly overlap '+report)
            require(len(dates)==cal.at[report,'sessions'] and dates[0]==cal.at[report,'first']
                    and dates[-1]==cal.at[report,'last'],'Daily calendar')
        else:
            months.append(totals)
            if report=='2025':
                all_vol=pd.concat(months).sort_index()
                require(all_vol.index.is_unique,'Duplicate underlying volumes')
        registry.append(dict(**meta,stockRows=count,underlyings=len(totals)))
    return all_vol,pd.DataFrame(registry)

def schedule():
    raw=pd.read_parquet(INPUT,columns=KEYS+['security','start_date'])
    d=raw.loc[raw.date>='2010-12'].reset_index(drop=True)
    require(len(d)==88090 and d.date.nunique()==180 and not d.duplicated(KEYS).any(),'Historical panel size')
    require(d.equals(d.sort_values(KEYS).reset_index(drop=True)),'Unexpected order')
    require(not d.isna().any().any(),'Missing decision metadata')
    d['month']=(pd.to_datetime(d.date).dt.to_period('M')-1).astype('str')
    return d

def checked_dates(underlying,cal,ids):
    # The entire observation month must be inside one issuer interval.
    x=underlying.rename('volume').reset_index().join(cal,on='month',validate='m:1')
    x=x.merge(ids,on='ticker',how='inner',validate='m:m')
    x=x[(x.start<=x['first']) & ((x.end=='')|(x.end>x['last']))].copy()
    require(not x.duplicated(BASE).any(),'Ambiguous issuer history')
    keys1=[security_class(k,v) for k,v in zip(x.ticker,x['first'])]
    keys2=[security_class(k,v) for k,v in zip(x.ticker,x['last'])]
    x['class']=keys1
    x=x[x['class']==keys2].copy()
    x['security']=x.issuer_id+':'+x['class']
    x['log_adv']=np.log1p(x.volume/x.sessions)
    return x.set_index(BASE)

def features(d,obs,cal):
    frame=d.copy()
    frame['options_asof']=frame.month.map(cal['last'])
    frame['options_sessions']=frame.month.map(cal.sessions)
    require(((pd.to_datetime(frame.date)-pd.to_datetime(frame.options_asof)).dt.days>=20).all(),'Incomplete period lag')
    lags=[]
    for h in range(7):
        prior=(pd.PeriodIndex(frame.month,freq='M')-h).astype('str')
        aligned=obs.reindex(pd.MultiIndex.from_arrays([prior,frame.ticker],names=BASE)).reset_index(drop=True)
        before=frame.start_date>pd.Series(prior).map(cal['first'])
        valid=aligned.security.eq(frame.security)&~before&aligned.volume.gt(0)
        lags.append(aligned.log_adv.where(valid))
        if h==0:
            frame['options_status']=np.select([before,aligned.volume.isna(),~aligned.security.eq(frame.security),~valid],
                    ['pre-membership','unmatched','security transition','no activity'],default='observed')
            frame['options_volume']=aligned.volume.where(valid).astype('Int64')
    frame['options_log_adv']=lags[0]
    frame['options_surge']=lags[0]-pd.concat(lags[1:],axis=1).mean(axis=1,skipna=False)
    return frame[KEYS+[v for v in frame if v.startswith('options_')]]

def pack(x):
    return x.to_parquet(index=False,compression='zstd')

def assemble():
    d=schedule()
    volumes,archives=history()
    cal=market()
    m=volumes.reset_index()
    m=m[m.ticker.isin(d.ticker.unique())&m.month.between('2010-05','2025-10')].copy()
    checked=checked_dates(m.set_index(BASE).volume,cal,crosswalk())
    data=features(d,checked,cal)
    audit=data.groupby(['date','options_asof']).agg(eligible=('ticker','size'),observed=('options_log_adv','count'),
                                                    withHistory=('options_surge','count'))
    files={'volumes.parquet':pack(m),'panel.parquet':pack(data),'coverage.csv':audit.to_csv().encode(),
           'sources.csv':archives.to_csv(index=False).encode()}
    sources=[INPUT,PRICES,ROOT/'lab/data/fund_ids.csv',ROOT/'lab/identity.py',ROOT/'enrichment/finra/fetch.py',
             HERE/'build.py',HERE/'fetch.py']
    stats=dict(rows=len(data),signals=len(audit),observed=int(data.options_log_adv.count()),
               trends=int(data.options_surge.count()),status=data.options_status.value_counts().to_dict(),
               monthlyFiles=len(REPORTS)-len(CROSS),dailyChecks=CROSS)
    manifest=dict(inputs={str(p.relative_to(ROOT)):digest(p.read_bytes()) for p in sources},
                  outputs={n:digest(b) for n,b in files.items()},summary=stats)
    return files,manifest

if __name__=='__main__':
    files,manifest=assemble()
    for name,raw in files.items():write(HERE/name,raw)
    write(HERE/'manifest.json',encode(manifest))
    print(json.dumps(manifest['summary'],indent=2))
