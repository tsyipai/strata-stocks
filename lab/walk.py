"""Replay a fixed procedure with an expanding, purged training set. No new tuning."""
import hashlib,json
from lab.learn import START,ALGORITHMS,fit_one,score,inputs
from lab.features import D,R,assemble_features,enrich,guard
from lab.price_review import reviewed_prices
from lab.realized import market_prices,realized_marks,assign_labels,ACTIONS
from lab.replay import choose
import numpy as np
import pandas as pd
import joblib
from threadpoolctl import threadpool_limits
from strategy import SIZE

OUT=R/'walk'
OUT.mkdir(exist_ok=True)
PROTOCOL=D.parent/'walk_protocol.json'
PERIOD=range(2021,2027)
KEYS=['date','ticker']
SOURCES=['quotes.parquet','price_edits.parquet','acquisitions.csv','acquisition_prices.csv',
         'members.csv','fundamentals.csv.gz','news.csv.gz','vintages.csv','intervals.csv',
         'news_archives.csv','fund_ids.csv','history.csv','fund_accessions.jsonl.gz']
def digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def prices():
    market=market_prices(reviewed_prices(pd.read_parquet(D/'quotes.parquet')))
    if not market.index.is_unique or not market.index.is_monotonic_increasing:raise ValueError('Invalid calendar')
    if market[['SPY','QQQ']].isna().any().any():raise ValueError('Incomplete benchmarks')
    return market,realized_marks(market)

def validate_sources(data,roster):
    """Check every contributing family, not just one representative field."""
    guard(data)
    for prefix,stamp in [('f_','filing_date'),('v_','filing_date'),('n_','news_date')]:
        cols=[k for k in data if k.startswith(prefix) and not k.endswith('_trailing')]
        if data.loc[data[stamp].isna(),cols].notna().any().any():raise ValueError('Missing source date '+prefix)
    for name in ['cpi','payroll','unemployment','production']:
        if data.loc[data[name+'_screen'].isna(),'m_'+name].notna().any():raise ValueError('Undated '+name)
    known=data.filing_date.notna()
    if (data.loc[known,'period_end']>data.loc[known,'filing_date']).any():raise ValueError('Future statement period')
    linked=data.float_date.notna()
    if (data.loc[linked,'float_date']>data.loc[linked,'filing_date']).any():raise ValueError('Future float')
    if (roster.start_date>roster.date).any() or roster.duplicated(KEYS).any():
        raise ValueError('Invalid membership')
    intervals=pd.read_csv(D/'intervals.csv',keep_default_na=False)
    m=roster.merge(intervals[['ticker','start_date','end_date']],on=['ticker','start_date'],how='left',validate='m:1')
    if m.end_date.isna().any() or ((m.end_date!='')&(m.date>=m.end_date)).any():raise ValueError('Expired membership')
    # Temporary assumption checks for the pinned source archives.
    sources=pd.read_csv(D/'news_archives.csv')
    modified=pd.to_datetime(sources.modified_utc,utc=True)
    screen=pd.to_datetime(sources.screen_utc,utc=True)
    if ((screen-modified)<pd.Timedelta(hours=48)).any():raise ValueError('News lag violation')
    dates=dict(zip(sources.gkg_day.str[:7],sources.screen_utc.str[:10]))
    expected=data.date.str[:7].map(dates).fillna('')
    if not expected.equals(data.news_date.fillna('')):raise ValueError('News snapshot mismatch')

def build_panel(market,marks):
    members=pd.read_csv(D/'members.csv')
    # Only market quotes may be used for indicators and original eligibility.
    features=assemble_features(market,members).drop(columns=['forward','spy_forward','outcome_day'])
    fin=pd.read_csv(D/'fundamentals.csv.gz',dtype={'cik':'str'})
    news=pd.read_csv(D/'news.csv.gz')
    macro=pd.read_csv(D/'vintages.csv').rename(columns={s:'m_'+s for s in ['cpi','payroll','unemployment','production']})
    data=enrich(features,fin,news,macro).sort_values(KEYS).reset_index(drop=True)
    validate_sources(data,members)
    labels=assign_labels(data,market,marks)
    if not data[KEYS].equals(labels[KEYS]):raise ValueError('Labels out of order')
    return data,labels,members

def training_mask(labels,signal):
    mask=(labels.date>=START)&labels.available.notna()&(labels.available<signal)&(labels.end<signal)
    if (labels.loc[mask,'end']<=labels.loc[mask,'entry']).any():raise ValueError('Invalid label chronology')
    return mask

def selection(panel,labels,x,signal,protocol,frozen=None):
    history=training_mask(labels,signal)
    tr=history&labels.target.notna()
    test=(panel.date==signal)
    if not tr.any() or not test.any() or (tr&test).any():raise ValueError('Invalid training split')
    if labels.loc[tr,'available'].max()>=signal:raise ValueError('Leakage in annual fit')
    if not panel[KEYS].equals(labels[KEYS]) or not panel.index.equals(x.index):raise ValueError('Bad sample alignment')
    # Do not pass any future rows or return columns to the estimators.
    training=x.loc[tr]
    live=x.loc[test]
    if list(x)!=protocol['features']:raise ValueError('Feature set changed')
    if not np.isfinite(training.to_numpy()).all() or not np.isfinite(live.to_numpy()).all():
        raise ValueError('Invalid input matrix')
    if frozen is None:
        both=pd.concat([training,live])
        y=labels.loc[tr,['target']].rename(columns={'target':'label'}).reindex(both.index)
        fit_mask=y.label.notna()
        if not np.array_equal(y.index[~fit_mask],live.index):raise ValueError('Unknown outcome in training')
        models={k:fit_one(k,protocol['params'],both,y,fit_mask,~fit_mask)[0] for k in ALGORITHMS}
    else:models=frozen
    raw=pd.DataFrame({k:models[k].predict(live) for k in ALGORITHMS},index=live.index)
    if not np.isfinite(raw.to_numpy()).all():raise ValueError('Invalid score')
    predictions=score(raw,panel.loc[test,'date'],protocol['weights'])
    group=panel.loc[test,['date','entry','ticker','sector','cik','filing_date','accession','news_date']].join(predictions)
    orders=choose(group,'ensemble')
    if len(orders)!=SIZE:raise ValueError('Incomplete portfolio')
    return models,group,orders,history,tr

def run():
    protocol=json.loads(PROTOCOL.read_text())
    hashes={f:digest(D/f) for f in SOURCES}
    market,marks=prices()
    p,labels,roster=build_panel(market,marks)
    x=inputs(p)
    print('Reviewed candidates',len(p),'training columns',x.shape[1],flush=True)
    labels.to_parquet(OUT/'labels.parquet',index=False,compression='zstd')
    coverage=labels.groupby('date').agg(eligible=('ticker','size'),usable=('target','count'),
                acquisitions=('status',lambda s:int((s=='merger').sum())))
    coverage['universe']=roster.groupby('date').size()
    coverage['sec']=p.filing_date.notna().groupby(p.date).sum()
    coverage['news']=p.n_tone.notna().groupby(p.date).sum()
    coverage['end']=labels.groupby('date').end.first()
    coverage.to_csv(OUT/'coverage.csv')
    records,forecasts,orders=[],[],[]
    first=None
    for year in PERIOD:
        date=p.loc[p.date.str.startswith(str(year-1)+'-12'),'date'].unique().item()
        models,g,picks,history,tr=selection(p,labels,x,date,protocol)
        if first is None:first=models
        fixed=selection(p,labels,x,date,protocol,first)[2] if year!=PERIOD.start else picks
        for mode,batch in [('annual',picks),('fixed',fixed)]:
            orders.append(batch.assign(year=year,model=mode,rank=range(1,len(batch)+1),weight=1/len(batch)))
        forecasts.append(g.assign(year=year))
        train_dates=list(labels.loc[tr,'date'].unique())
        record=dict(year=year,signal=date,entry=g.entry.iloc[0],first=train_dates[0],last=train_dates[-1],
              last_outcome=labels.loc[tr,'end'].max(),latest_allowed=labels.loc[tr,'available'].max(),
              inputs=x.shape[1],months=len(train_dates),rows=int(tr.sum()),
              omitted=int((history&~tr).sum()),candidates=len(g),members=int(coverage.at[date,'universe']),
              financials=int(g.filing_date.notna().sum()),news=int(p.loc[p.date==date,'n_tone'].count()),
              acquisitions=int((tr&labels.status.eq('merger')).sum()),
              stocks=picks.ticker.tolist(),overlap=len(set(picks.ticker)&set(fixed.ticker)))
        joblib.dump(dict(signal=date,models=models,protocol=protocol),OUT/f'model-{year}.joblib',compress=3)
        record['model_sha256']=digest(OUT/f'model-{year}.joblib')
        records.append(record)
        print(year,record['rows'],record['omitted'],record['last_outcome'],record['candidates'],record['stocks'],flush=True)
    pd.DataFrame(records).drop(columns='stocks').to_csv(OUT/'training.csv',index=False)
    pd.concat(forecasts).to_csv(OUT/'forecasts.csv',index=False)
    pd.concat(orders).rename(columns={'date':'signal','entry':'trade'}).to_csv(OUT/'orders.csv',index=False)
    if hashes!={f:digest(D/f) for f in SOURCES}:raise ValueError('Source changed during fitting')
    manifest=dict(protocol=digest(PROTOCOL),source_hashes=hashes,fits=records)
    (OUT/'manifest.json').write_text(json.dumps(manifest,indent=2,allow_nan=False))
if __name__=='__main__':
    with threadpool_limits(limits=1,user_api='blas'):run()
