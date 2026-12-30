"""Stock-tagged news diagnostics. Never return features for trading or model fitting."""
from pathlib import Path
import argparse
from hashlib import sha256
import json
import zipfile

import pandas as pd
import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
INPUT=ROOT/'phase2/inputs.parquet'
INTERVALS=ROOT/'lab/data/fund_ids.csv'
DATASET='miguelaenlle/massive-stock-news-analysis-db-for-nlpbacktests'
NAME='analyst_ratings_processed.csv'
URL=f'https://www.kaggle.com/api/v1/datasets/download/{DATASET}/{NAME}'
SHA='bf30f662100e593e038d3948c8cd85fe260fa79ba3fcd3a607b1897624d06c16'
DESIGN=dict(start='2010-12',last='2020-05',min_age=3,max_age=32,
    description='Coverage audit only. Retrospective tags, no proven point-in-time availability.',
    training_allowed=False)
SOURCE=dict(file=NAME,url=URL,sha256=SHA,version=2,archive_date='2020-07-04T04:06:43.1Z',
    catalog='https://www.kaggle.com/datasets/'+DATASET,
    downloaded_on='2026-12-28',zip_sha256='8cadb07e93bd9ea43ace3c494dd386e3cc0f33a7a7efdc7a38bd971b22c26ced')

def require(ok,reason):
    if not ok:raise ValueError(reason)

def digest(path):
    with path.open('rb') as f:return sha256(f.read()).hexdigest()

def load_zip(path):
    with zipfile.ZipFile(path) as z:
        require(z.getinfo(NAME).file_size==157579765,'Unexpected article file size')
        with z.open(NAME) as f:require(sha256(f.read()).hexdigest()==SHA,'Archive has changed')
        with z.open(NAME) as f:return pd.read_csv(f,usecols=['date','stock','title'],keep_default_na=False)

def clean(d):
    # Reject missing/shifted fields and inconsistent Eastern UTC offsets.
    parsed=pd.to_datetime(d.date,format='%Y-%m-%d %H:%M:%S%z',utc=True,errors='coerce')
    eastern=parsed.dt.tz_convert('America/New_York')
    valid=parsed.notna() & d.date.str.fullmatch(r'\d{4}-\d\d-\d\d \d\d:\d\d:\d\d-0[45]:00')
    consistent=eastern.dt.strftime('%z').eq(d.date.str[-6:].str.replace(':','',regex=False))
    usable=valid & consistent & d.stock.str.fullmatch('[A-Z]{1,8}') & d.title.str.strip().ne('')
    rows=d.loc[usable,['stock','title']].rename(columns={'stock':'ticker'}).copy()
    rows['day']=d.date[usable].str[:10]
    rows['title']=rows.title.str.casefold().str.replace(r'\s+',' ',regex=True).str.strip()
    stats=dict(input_rows=len(d),malformed_time=int((~valid).sum()),inconsistent_eastern_offset=int((valid&~consistent).sum()),
               other_invalid=int((valid&consistent&~usable).sum()),valid_rows=len(rows),
               symbols=rows.ticker.nunique(),first_day=rows.day.min(),last_day=rows.day.max())
    # Dedup within the same source day before computing any coverage statistics.
    rows=rows.drop_duplicates(['day','ticker','title']).copy()
    rows['one_tag']=~rows.duplicated(['day','title'],keep=False)
    stats.update(deduplicated_rows=len(rows),single_symbol_rows=int(rows.one_tag.sum()),
                 distinct_days=rows.day.nunique(),source_days_by_year={str(k):int(v) for k,v in rows.groupby(rows.day.str[:4]).day.nunique().items()})
    return rows,stats

def inputs():
    d=pd.read_parquet(INPUT,columns=['date','ticker','start_date','security','cik','n_tone'])
    d=d.loc[d.date.str[:7]>=DESIGN['start']].copy().reset_index(drop=True)
    require(len(d)==88090 and not d.duplicated(['date','ticker']).any(),'Unexpected roster')
    ids=pd.read_csv(INTERVALS,usecols=['ticker','start','end','cik'],keep_default_na=False)
    h=d[['date','ticker','cik']].join(pd.Series(range(len(d)),name='idx')).merge(ids,on='ticker',suffixes=('_q',''))
    h=h[(h.start<=h.date)&((h.end=='')|(h.date<h.end))].sort_values('idx')
    require(h.idx.tolist()==list(range(len(d))),'Issuer date intervals')
    require((h.cik_q.fillna(0)==h.cik).all(),'Mismatched CIK')
    d['boundary']=np.maximum(d.start_date.to_numpy(dtype=object),h.start.to_numpy(dtype=object))
    d.loc[(d.ticker=='GOOG')&(d.date>='2014-04-03'),'boundary']=d.boundary.clip(lower='2014-04-03')
    d.loc[(d.ticker=='UA')&(d.date>='2016-12-07'),'boundary']=d.boundary.clip(lower='2016-12-07')
    return d

def summarize(rows,universe):
    matched=rows[rows.ticker.isin(universe.ticker)]
    daily=matched.groupby(['day','ticker'],as_index=False).agg(tags=('one_tag','size'),unshared=('one_tag','sum'))
    return daily.sort_values(['ticker','day']).reset_index(drop=True)

def audit(d,daily):
    # 30 source calendar dates, with two complete intervening days at minimum.
    a=d[['date','ticker']].copy()
    dates=pd.to_datetime(d.date)
    a['begin']=(dates-pd.Timedelta(days=DESIGN['max_age'])).dt.strftime('%Y-%m-%d')
    a['begin']=pd.Series(np.maximum(a.begin.to_numpy(dtype=object),d.boundary.to_numpy(dtype=object)),index=d.index)
    a['end']=(dates-pd.Timedelta(days=DESIGN['min_age'])).dt.strftime('%Y-%m-%d')
    a['in_span']=(a.date.str[:7]<=DESIGN['last'])&(a.begin<=a.end)
    spans={key:(g.day.to_numpy(dtype='datetime64[D]'),g[['tags','unshared']].to_numpy()) for key,g in daily.groupby('ticker')}
    values=[]
    for r in a.itertuples():
        if not r.in_span or r.ticker not in spans:
            values.append((None,)*5)
            continue
        days,counts=spans[r.ticker]
        i=days.searchsorted(np.datetime64(r.begin))
        j=days.searchsorted(np.datetime64(r.end),side='right')
        values.append((str(days[j-1]),*counts[i:j].sum(axis=0),j-i,int((counts[i:j,1]>0).sum())) if j>i else (None,)*5)
    for k,v in zip(['last_tag','tagged_titles','unshared_titles','tagged_days','unshared_days'],zip(*values),strict=True):
        a[k]=pd.array(v,dtype='string' if k=='last_tag' else 'Int32')
    return a

def coverage(a,d):
    # Future membership is used only as a retrospective diagnostic of selection bias.
    x=a[['date','ticker','in_span']].copy()
    x['matched']=a.tagged_titles.notna()
    x['unshared']=a.unshared_titles.fillna(0)>0
    x['gdelt']=d.n_tone.notna()
    x['additional']=x.unshared & ~x.gdelt
    x['december']=x.date.str[5:7].eq('12')
    x['active_at_end']=d.security.isin(d.loc[d.date==d.date.max(),'security'])
    x['symbol_at_end']=x.ticker.isin(x.loc[d.date==d.date.max(),'ticker'])
    result=[]
    def add(label,g):
        result.append(dict(sample=label,observations=len(g),**{k:int(g[k].sum()) for k in
            ['in_span','matched','unshared','gdelt','additional']}))
    for year,g in x.groupby(x.date.str[:4]):add('calendar_'+year,g)
    add('all',x)
    add('through_May_2020',x[x.date.str[:7]<=DESIGN['last']])
    add('before_Feb_2014',x[x.date<'2014-02'])
    add('first_four_formations',x[x.december & (x.date<'2014')])
    add('overlap',x[(x.date>='2014-02')&(x.date.str[:7]<=DESIGN['last'])])
    for col in ['active_at_end','symbol_at_end']:
        for key,g in x[x.date<'2014-02'].groupby(col):add('early_'+col+'_'+str(key),g)
    return pd.DataFrame(result)

def by_ticker(a,daily):
    sample=a.loc[a.in_span].copy()
    sample['one_tag']=(sample.unshared_titles.fillna(0)>0)
    g=sample.groupby('ticker').agg(first_signal=('date','min'),last_signal=('date','max'),
        observations=('date','size'),matched=('tagged_titles','count'),unshared=('one_tag','sum'))
    t=daily.groupby('ticker').agg(first_archive_day=('day','min'),last_archive_day=('day','max'),
        tags_all_dates=('tags','sum'))
    return g.join(t,how='left').reset_index()


def tables(daily,d):
    a=audit(d,daily)
    out=coverage(a,d)
    return a,out

def build(path):
    data,summary=clean(load_zip(path))
    d=inputs()
    daily=summarize(data,d)
    a,out=tables(daily,d)
    files=['daily.parquet','audit.parquet','coverage.csv','by-ticker.csv']
    by_ticker(a,daily).to_csv(HERE/files[3],index=False)
    daily.to_parquet(HERE/files[0],index=False,compression='zstd')
    a.to_parquet(HERE/files[1],index=False,compression='zstd')
    out.to_csv(HERE/files[2],index=False)
    meta=dict(source=SOURCE,design=DESIGN,source_counts=summary,input_sha256=digest(INPUT),identity_sha256=digest(INTERVALS),
              files={x:digest(HERE/x) for x in files})
    (HERE/'manifest.json').write_text(json.dumps(meta,indent=2)+'\n')
    print(json.dumps(summary,indent=2))
    print(out.tail(9).to_string(index=False))

def check(path=None):
    m=json.loads((HERE/'manifest.json').read_text())
    require(m['source']==SOURCE and m['design']==DESIGN,'Unexpected source or design')
    require(m['input_sha256']==digest(INPUT) and m['identity_sha256']==digest(INTERVALS),'Background data changed')
    for file,h in m['files'].items():require(digest(HERE/file)==h,'Changed '+file)
    daily=pd.read_parquet(HERE/'daily.parquet')
    require(not daily.duplicated(['ticker','day']).any(),'Duplicate day')
    require((daily.tags>=daily.unshared).all() and (daily.unshared>=0).all(),'Daily counts')
    d=inputs()
    if path:
        data,summary=clean(load_zip(path))
        require(summary==m['source_counts'],'Source counts')
        pd.testing.assert_frame_equal(daily,summarize(data,d))
    a,out=tables(daily,d)
    pd.testing.assert_frame_equal(a,pd.read_parquet(HERE/'audit.parquet'))
    pd.testing.assert_frame_equal(out,pd.read_csv(HERE/'coverage.csv'))
    require(by_ticker(a,daily).to_csv(index=False)==(HERE/'by-ticker.csv').read_text(),'Ticker counts')
    have=a.last_tag.notna()
    require((a.loc[have,'last_tag']>=a.loc[have,'begin']).all() and
            (a.loc[have,'last_tag']<=a.loc[have,'end']).all() and a.in_span[have].all(),'Outside lag window')
    print(json.dumps(dict(observations=len(a),days=len(daily),with_tag=int(have.sum()),
                          with_unshared=int((a.unshared_titles.fillna(0)>0).sum()),training_allowed=False,
                          raw_verified=bool(path))))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=['build','check'])
    p.add_argument('--zip',type=Path)
    a=p.parse_args()
    if a.command=='build':
        if not a.zip:p.error('Build needs the original ZIP file')
        build(a.zip)
    else:check(a.zip)
