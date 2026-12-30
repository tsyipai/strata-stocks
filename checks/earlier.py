"""Post-hoc replay of six fixed approaches in the 2016–2020 calibration period.
From folio run python -B -m checks.earlier. No campaign writes or parameter fitting.
"""
import json
import os
import subprocess
from pathlib import Path
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[k]='1'
import numpy as np
import pandas as pd
from lab.target_data import data
from lab.valuation import audited
from lab.replay import stats
from campaign.bridge import enrich, tape_for, verify
from checks.verify_campaign import ARCHIVE, ROOT, check, close

HERE=Path(__file__).resolve().parent
YEARS=range(2016,2021)


def prepare():
    panel,_,_,_=data()
    original=pd.read_parquet(ARCHIVE/'rolling.parquet')
    a=original[original.year.isin(YEARS)].copy()
    (market,marks,events),labels,_=audited(a)
    fits={row['year']:row for row in json.loads((ARCHIVE/'manifest.json').read_text())['fits']}
    years=[]
    provenance=[]
    for year in YEARS:
        g=a[a.year==year]
        day=g.date.unique().item()
        entry=g.entry.unique().item()
        y=labels[labels.date==day].set_index('ticker')
        end=y.end.unique().item()
        train=fits[year]
        check(train['available']<day<entry<end and train['through']<day,'Label chronology')
        check(market.index[market.index.get_loc(day)+1]==entry,'Entry after signal')
        check(train['calibration_years']==([2016,2017,2018] if year==2020 else []),'Calibration chronology')
        for col in ['classification_date','news_date','filing_date']:
            check(g[col].dropna().le(day).all(),'Forward dates')
        p=panel[panel.date==day].set_index('ticker')
        check(set(p.index)==set(g.ticker),'Changing roster')
        scored,trend,highvol=enrich(g,market,day,p)
        tape=tape_for(scored,marks,entry,end,events,y)
        fields=['ticker','issuer_id','security_id','sector','score','date','raw_prob',
                'beat_prob','upside','downside','mom','volatility','lowvol','growth']
        rows=json.loads(scored[fields].to_json(orient='records',double_precision=15))
        baseline=g.dropna(subset=['selected_rank']).sort_values('selected_rank').ticker.to_list()
        signal=dict(year=year,rows=rows,trend=trend,highvol=highvol)
        years.append(dict(signal=signal,tape=tape,baseline=baseline))
        provenance.append(dict(year=year,signal=day,entry=entry,end=end,
            observed_through=train['available'],cohorts=train['months'],training_returns=train['terminal_rows'],
            calibration_years=','.join(map(str,train['calibration_years'])),eligible=len(g),
            unknown_returns=int(y.total.isna().sum()),missing_sales=int(p.f_sales_yoy.isna().sum()),
            trend_above_200d=trend,volatility_above_25pct=highvol))
    return years,pd.DataFrame(provenance),market,marks


def main():
    seal=verify()
    years,clocks,market,marks=prepare()
    result=subprocess.run(['node',str(HERE/'earlier.cjs')],input=json.dumps(years,allow_nan=False),
                  text=True,cwd=ROOT,check=True,stdout=subprocess.PIPE)
    accounts=json.loads(result.stdout)
    summarize(accounts,clocks,market,marks)
    check(verify()==seal,'Source change during replay')

def summarize(accounts,clocks,market,marks):
    px=market.loc[clocks.entry.iloc[0]:clocks.end.iloc[-1],['SPY','QQQ']]
    curves=px/px.iloc[0]*10000.
    rows=[]
    picks=[]
    for name,result in accounts.items():
        curves[name]=result['nav']
        for key in ('total','drawdown','volatility'):
            close(stats(curves[name])[key],result[key])
        for f,group,time in zip(result['folds'],result['baskets'],clocks.itertuples(),strict=True):
            close(curves.at[time.end,name]/curves.at[time.entry,name]-1,f['net'])
            check(len(group)==12 and len({p['issuer'] for p in group})==12,'Portfolio size')
            for pick in group:
                price=marks.loc[time.entry:time.end,pick['ticker']]
                picks.append(dict(strategy=name,year=time.year,signal=time.signal,entry=time.entry,end=time.end,
                    **pick,missing_sessions=int(price.isna().sum()),last_mark=price.last_valid_index()))
    orders=pd.DataFrame(picks)
    for name,series in curves.items():
        rec=stats(series)
        trial=accounts.get(name)
        group=orders[orders.strategy==name]
        rows.append(dict(strategy=name,trial=trial['id'] if trial else None,**rec,
             stress_50bps=trial['stress'] if trial else rec['total'],
             zero_unresolved=trial['loss'] if trial else rec['total'],
             plus50_unresolved=trial['high'] if trial else rec['total'],
             unresolved=int(group.unresolved.sum()),positions_with_missing_prices=int((group.missing_sessions>0).sum()),
             unfilled=int((group.filled==False).sum())))
    metrics=pd.DataFrame(rows)
    annual=curves.groupby(curves.index.str[:4]).last().pct_change(fill_method=None).iloc[1:]
    check(annual.index.tolist()==list(map(str,YEARS)),'Invalid years')
    clocks.to_csv(HERE/'earlier_dates.csv',index=False)
    metrics.to_csv(HERE/'earlier_summary.csv',index=False)
    annual.to_csv(HERE/'earlier_annual.csv',index_label='year')
    orders.to_csv(HERE/'earlier_positions.csv',index=False)
    curves.to_csv(HERE/'earlier_daily.csv',index_label='date')
    print(metrics.round(5).to_string(index=False))
    print(annual.round(5).to_string())
    print(orders[orders.missing_sessions>0][['strategy','year','ticker','status','missing_sessions']].to_string(index=False))


if __name__=='__main__':
    main()
