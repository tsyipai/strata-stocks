"""Locked annual orders, separate market replay and forecast diagnostics."""
import json
import numpy as np
import pandas as pd
from lab.walk import prices,OUT,KEYS,PERIOD,PROTOCOL,digest,D,R
from lab.realized import ACTIONS
from lab.ledger import reconstruct
from lab.replay import choose,stats,WEB
from strategy import SIZE
TEST_END='2025-12-31'
BASE='2020-12-31'
COMPARISONS={
'annual':('Annual retraining','Reviewed data','Refit all five models each December using only completed returns. Hold twelve equal positions for the next year.'),
'fixed':('Fixed training','Reviewed data','Train once for 2021 on the reviewed prices. Reuse those five models to score each subsequent December.'),
'repriced':('Previous picks','Reviewed data','Keep the first Model lab ensemble’s original orders. Revalue them with reviewed market quotes and acquisition proceeds.'),
'known':('Known returns','LightGBM checks','Train LightGBM each year on observed outcomes. Exclude rows with incomplete outcomes from the fit only.'),
'low':('Missing rank last','LightGBM checks','Sensitivity only. Rank every unresolved training outcome below all known returns for its month.'),
'high':('Missing rank first','LightGBM checks','Sensitivity only. Rank every unresolved training outcome above all known returns for its month.')}
FACTORS=['Momentum','Fundamentals','Value','Sentiment','Risk']

def read_orders():
    trained=pd.read_csv(OUT/'orders.csv')
    cols=['model','year','rank','signal','trade','ticker','score']
    original=pd.read_csv(R/'picks.csv')
    batches=[trained.assign(score=trained.ensemble*100)[cols],
        original.loc[original.model=='ensemble',cols].assign(model='repriced')]
    details=pd.read_csv(OUT/'details.csv',dtype={'cik':str})
    stress=pd.read_csv(OUT/'missing_scenarios.csv').merge(details,on=KEYS,validate='1:1')
    preds=pd.read_csv(OUT/'forecasts.csv')
    overlap=preds.merge(stress,on=KEYS,validate='1:1')
    if not np.allclose(overlap.known,overlap.lgb):raise ValueError('Missing-label control failed to reproduce the base learner')
    for name in ('known','low','high'):
        for date,g in stress.groupby('date'):
            selected=choose(g,name)
            batches.append(selected.assign(model=name,year=int(date[:4])+1,rank=range(1,len(selected)+1),
                                signal=date,trade=selected.entry,score=selected[name]*100)[cols])
    all_orders=pd.concat(batches,ignore_index=True)
    all_orders['weight']=1/SIZE
    orders=all_orders.merge(details.rename(columns={'date':'signal'}).drop(columns=['entry']),
                    on=['signal','ticker'],how='left',validate='m:1')
    if len(orders)!=len(COMPARISONS)*SIZE*len(PERIOD) or orders.sector.isna().any():
        raise ValueError('Order detail mismatch')
    return orders,original

def forecast_test():
    preds=pd.read_csv(OUT/'forecasts.csv')
    labels=pd.read_parquet(OUT/'labels.parquet')
    df=preds.merge(labels,on=KEYS,validate='1:1')
    out=[]
    for year,g in df.groupby('year'):
        known=g[g.observed_return.notna()]
        a=known.ensemble.rank().corr(known.observed_return.rank()) if len(known)>1 else None
        out.append(dict(year=year,scored=len(g),realized=len(known),rank_ic=a))
    perf=pd.DataFrame(out)
    perf.to_csv(OUT/'predictive.csv',index=False)
    return perf

def performance():
    manifest=json.loads((OUT/'manifest.json').read_text())
    if digest(PROTOCOL)!=manifest['protocol'] or any(digest(D/name)!=value for name,value in manifest['source_hashes'].items()):
        raise ValueError('Training data or protocol changed, rebuild the reviewed study')
    raw=pd.read_csv(R/'daily.csv',index_col='date')
    market,marks=prices()
    orders,original=read_orders()
    # Timing check each selected symbol on the actual, unfilled execution tape.
    for row in orders.itertuples():
        if market.index[market.index.get_loc(row.signal)+1]!=row.trade:raise ValueError('Execution skipped a session')
        if pd.isna(market.at[row.trade,row.ticker]) and pd.notna(marks.at[row.trade,row.ticker]):
            raise ValueError('Cannot initiate a position using a settlement mark')
    _,baseline,_=reconstruct(pd.read_parquet(D/'quotes.parquet'),original,raw)
    _,_,repriced=reconstruct(marks,original,settlements=ACTIONS)
    before=raw[repriced.columns].loc[TEST_END]
    impact=pd.DataFrame(dict(previous=before/10000-1,reviewed=repriced.loc[TEST_END]/10000-1))
    impact['change_pp']=100*(impact.reviewed-impact.previous)
    impact.to_csv(OUT/'unchanged_orders.csv',index_label='model')
    paths={}
    fees=[]
    for cost in (0,10,25,50):
        ledger,annual,daily=reconstruct(marks,orders,bps=cost,settlements=ACTIONS)
        if not daily.index.equals(raw.index):raise ValueError('Calendar mismatch')
        paths[cost]=daily
        for model,curve in daily.items():
            fees.append(dict(bps=cost,model=model,**stats(curve.loc[:TEST_END])))
        if cost==10:
            if not np.allclose(daily.repriced,repriced.ensemble,rtol=0,atol=1.e-7):raise ValueError('Replayed orders changed')
            ledger.to_csv(OUT/'ledger.csv',index=False)
            annual.to_csv(OUT/'accounts.csv',index=False)
            held=ledger[ledger.selected].copy()
            held['gross_return']=held.ending/held.invested-1
            orders=orders.merge(held[['model','ticker','year','gross_return','status','missing_days','end']],
                         on=['model','ticker','year'],validate='1:1')
            orders.to_csv(OUT/'picks.csv',index=False)
    pd.DataFrame(fees).to_csv(OUT/'costs.csv',index=False)
    base=paths[10].copy()
    for name,ticker in [('spy','SPY'),('qqq','QQQ'),('AAPL','AAPL'),('MSFT','MSFT'),('NVDA','NVDA')]:
        base[name]=market.loc[base.index,ticker]/market.at[BASE,ticker]*10000
    base['leaders']=raw.leaders
    base['previous']=raw.ensemble
    for b in ('spy','qqq'):
        if not np.allclose(base[b],raw[b],atol=.05,rtol=0):raise ValueError('ETF series discrepancy '+b)
    base.to_csv(OUT/'daily.csv',index_label='date')
    report=pd.DataFrame({k:stats(v.loc[:TEST_END]) for k,v in base.items()}).T
    report.to_csv(OUT/'test.csv',index_label='model')
    boundary=(pd.Timestamp(base.index[-1])-pd.DateOffset(years=5)).strftime('%Y-%m-%d')
    first=base.index[base.index<=boundary][-1]
    trailing=pd.DataFrame({k:stats(v.loc[first:]) for k,v in base.items()}).T
    trailing.insert(0,'first_close',first)
    trailing.insert(1,'last_close',base.index[-1])
    trailing.to_csv(OUT/'trailing.csv',index_label='model')
    yearly=base.groupby(base.index.str[:4]).last().pct_change(fill_method=None).iloc[1:]
    yearly.to_csv(OUT/'yearly.csv',index_label='year')
    wins=orders[['year','model','ticker','gross_return']].copy()
    wins['benchmark']=wins.year.astype(str).map(yearly.spy)
    if wins.benchmark.isna().any():raise ValueError('No benchmark')
    wins['beat_spy']=wins.gross_return>wins.benchmark
    wins.groupby(['model','year']).agg(picks=('ticker','size'),winners=('beat_spy','sum'),
        fraction=('beat_spy','mean')).to_csv(OUT/'hit_rates.csv')
    result=forecast_test()
    quality=pd.read_csv(OUT/'quality.csv')
    meta=pd.read_csv(OUT/'training.csv').merge(quality,on='year').merge(result,on='year')
    check=baseline[baseline.year<=2025]
    meta_info=dict(test='2021–2025',review=True,training=json.loads(meta.to_json(orient='records')),
                 accounting=dict(marks=int((baseline.sessions+1).sum()-len(baseline)+baseline.model.nunique()),
                    error=float(baseline.max_error.max()),gaps=int((check.missing_days>0).sum())),
                 changes=json.loads(impact.reset_index(names='model').to_json(orient='records')),
                 actions=json.loads(ACTIONS.to_json(orient='records')))
    models=[]
    for k,(title,group,desc) in COMPARISONS.items():
        picks={}
        for year,g in orders[orders.model==k].groupby('year'):
            cells=[]
            for _,row in g.sort_values('rank').iterrows():
                cells.append(dict(ticker=row.ticker,name=row['name'] if pd.notna(row['name']) else row.ticker,
                     sector=row.sector,score=float(row.score),ret=float(row.gross_return),status=row.status,
                     factors={col:float(row[col]) if pd.notna(row[col]) else None for col in FACTORS}))
            picks[year]=cells
        # All fee scenarios use identical holdings. Store one gross path and
        # a constant annual ratio for net wealth under each turnover assumption.
        ratios={cost:{y:float(paths[cost].loc[str(y)+'-01-01':str(y)+'-12-31',k].iloc[-1]/
                         base.loc[str(y)+'-01-01':str(y)+'-12-31',k].iloc[-1]) for y in picks} for cost in paths}
        for cost in paths:
            rebuilt=base[k].mul([ratios[cost].get(int(d[:4]),1.) for d in base.index])
            if not np.allclose(rebuilt,paths[cost][k],rtol=0,atol=1.e-7):raise ValueError('Fees cannot be scaled by year')
        models.append(dict(id=k,name=title,group=group,description=desc,picks=picks,
                       curve=(base[k]/10000).round(10).tolist(),ratios=ratios))
    for k,title in [('spy','SPY'),('qqq','QQQ'),('previous','Earlier ensemble'),('leaders','Prior top 10'),
                    ('AAPL','AAPL'),('MSFT','MSFT'),('NVDA','NVDA')]:
        models.append(dict(id=k,name=title,group='Stock' if k.isupper() else 'Benchmark',
                           curve=(base[k]/10000).round(10).tolist(),picks={}))
    payload=dict(meta=meta_info,dates=list(raw.index),models=models)
    (WEB/'walk.json').write_text(json.dumps(payload,separators=(',',':'),allow_nan=False))
    print(report[['total','drawdown','ending']].round(4).to_string())
    print(yearly[['annual','fixed','repriced','spy','qqq']].round(4).to_string())
    print(impact.round(4).to_string())
    print(orders[orders.status!='observed'][['model','year','ticker','status']])
if __name__=='__main__':performance()
