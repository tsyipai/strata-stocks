"""Check timestamps, units and aggregation using the separate monthly returns."""
import argparse
from io import StringIO
import json
from zipfile import ZipFile
import numpy as np
import pandas as pd
from .source import HERE, MARKET, NAMES, CACHE, ARCHIVES, digest, require, write

def raw_check(k,df):
    p=CACHE/(k+'.zip')
    meta=ARCHIVES[k]
    require(digest(p.read_bytes())==meta['sha256'],'Archive hash changed')
    with ZipFile(p) as z:
        lines=z.read(meta['member']).decode('ascii').splitlines()
    # Independent parser takes the first contiguous section and uses pandas.
    start=next(i for i,row in enumerate(lines) if row.startswith(',NoDur'))
    end=next(i for i in range(start,len(lines)) if not lines[i].strip())
    require('Value Weighted' in lines[start-1],'Incorrect weighting')
    y=pd.read_csv(StringIO('\n'.join(lines[start:end])),index_col=0)
    fmt='%Y%m%d' if k=='daily' else '%Y%m'
    y.index=pd.to_datetime(y.index.astype(str),format=fmt).strftime('%Y-%m-%d' if k=='daily' else '%Y-%m')
    y=y[(y.index>='1960') & (y.index<'2026')]
    require(df.index.equals(y.index) and df.columns.equals(y.columns),'Raw keys')
    np.testing.assert_allclose(df,y/100,rtol=0,atol=1e-15)

def verify(raw=False):
    meta=json.loads((HERE/'manifest.json').read_bytes())
    require(meta['source']==ARCHIVES and meta['vintage']=='202610','Unexpected archive reference')
    require(digest((HERE/'source.py').read_bytes())==meta['parser'],'Changed extractor')
    require(digest(MARKET.read_bytes())==meta['market'],'Changed market data')
    data={}
    for k,expected in meta['output'].items():
        path=HERE/(k+'.csv')
        require(digest(path.read_bytes())==expected['sha256'],'Panel hash mismatch')
        df=pd.read_csv(path,index_col='date')
        require(df.index.is_unique and df.index.is_monotonic_increasing,'Bad time order')
        require(list(df)==NAMES.split(',') and np.isfinite(df.to_numpy()).all(),'Missing or incorrect fields')
        require(df.abs().max().max()<1 and len(df)==expected['rows'],'Invalid values or length')
        if raw:
            raw_check(k,df)
        data[k]=df
    daily,monthly=data['daily'],data['monthly']
    bench=pd.read_csv(MARKET,index_col='date').market.loc['1960-01-01':'2025-12-31']
    require(bench.index.equals(daily.index) and len(daily)==16610,'Unmatched market sessions')
    require(monthly.index.tolist()==pd.period_range('1960-01','2025-12',freq='M').astype(str).tolist(),'Monthly coverage')
    agg=(1+daily).groupby(daily.index.str[:7]).prod()-1
    require(agg.index.equals(monthly.index),'Wrong monthly dates')
    gap=(agg-monthly).abs()*10_000
    corr=agg.corrwith(monthly)
    require(corr.min()>.99 and daily.mean(axis=1).corr(bench)>.95,'Daily discrepancy')
    discrepancies=[]
    for (date,industry),bp in gap.stack().items():
        if bp>20:
            discrepancies.append(dict(date=date,industry=industry,dailyCompound=agg.at[date,industry],
                                      publishedMonthly=monthly.at[date,industry],absoluteBp=bp))
    unequal={}
    for n in [3,6]:
        daily_sign=(1+agg).rolling(n).apply(np.prod,raw=True).iloc[n-1:]>1
        monthly_sign=(1+monthly).rolling(n).apply(np.prod,raw=True).iloc[n-1:]>1
        count=(daily_sign.sum(axis=1)-monthly_sign.sum(axis=1)).abs()
        unequal[str(n)]=dict(windows=len(count),differ=int((count!=0).sum()),largestCountGap=int(count.max()))
    metrics=dict(daily=len(daily),industryMonths=gap.size,meanIndustryCorrelationToMarket=round(daily.mean(axis=1).corr(bench),8),
        minimumMonthlyCorrelation=round(corr.min(),8),medianAbsBp=round(float(np.median(gap)),6),
        p99AbsBp=round(float(np.quantile(gap,.99)),6),maxAbsBp=round(float(gap.max().max()),6),
        gapsOver20Bp=len(discrepancies),calendarBreadth=unequal)
    write(HERE/'differences.csv',pd.DataFrame(discrepancies).to_csv(index=False,float_format='%.9f').encode())
    write(HERE/'audit.json',(json.dumps(metrics,sort_keys=True,indent=2)+'\n').encode())
    return metrics

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--raw',action='store_true')
    print(verify(p.parse_args().raw))
