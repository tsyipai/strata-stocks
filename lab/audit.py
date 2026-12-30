"""Post-training diagnostics. No diagnostic changes the frozen model or weights."""
import json
import numpy as np
import pandas as pd
from lab.features import D,R,load
from lab.replay import WEB,annual_sets,choose,eligible,basket,stats,holding_path
from strategy import SIZE,PER_SECTOR,trade_cost

END='2025-12-31'

def reconcile():
    import vectorbt
    daily=pd.read_csv(R/'daily.csv',index_col=0,parse_dates=True)
    report=pd.read_csv(R/'test.csv',index_col=0)
    ret=daily.loc[:END].pct_change(fill_method=None).iloc[1:]
    checks=pd.DataFrame({'total':ret.vbt.returns.total(),
                         'drawdown':ret.vbt.returns.max_drawdown()})
    if not np.allclose(report.loc[checks.index,checks.columns],checks,rtol=0,atol=1e-8):
        raise ValueError('Independent path calculations disagree')
    checks.to_csv(R/'vectorbt.csv')
    d=daily.index[-1]-pd.DateOffset(years=5)
    start=daily.index.asof(d)
    trailing=pd.DataFrame({k:stats(v.loc[start:]) for k,v in daily.items()}).T
    trailing.insert(0,'first_close',start.date())
    trailing.insert(1,'last_close',daily.index[-1].date())
    trailing.to_csv(R/'trailing.csv',index_label='model')
    print('VectorBT verified',len(checks),'curves. Latest five years',trailing.total.round(4).to_dict())

def comparisons(sets,px,dates):
    variants=[
        ('Sentiment model','sentiment',[]),
        ('Exclude FB, META, TWTR and NDAQ','sentiment','FB META TWTR NDAQ'.split()),
        ('Also exclude GOOG, GOOGL and IT','sentiment','FB META TWTR NDAQ GOOG GOOGL IT'.split()),
        ('Most mentioned, ignoring tone','mentions',[]),
        ('LightGBM on covered stocks','lgb',[]),
        ('Without news on covered stocks','no_news',[])]
    output=[]
    for label,model,exclude in variants:
        picks={}
        for year,g in sets.items():
            subset=g[eligible(g,'sentiment')&~g.ticker.isin(exclude)].copy()
            subset['mentions']=subset.n_log_clusters.fillna(-1)
            picks[year]=choose(subset,model)
        nav,logs=basket(px,dates,picks)
        stress,_=basket(px,dates,picks,True)
        output.append(dict(scenario=label,**stats(nav),stress=stress.iloc[-1]-1,incidents=len(logs)))
    frame=pd.DataFrame(output)
    frame.to_csv(R/'sensitivity.csv',index=False)
    print(frame[['scenario','total','drawdown','stress']].round(4).to_string(index=False))

def chance(sets,px,n=5000):
    """Random portfolios use identical eligibility, sector, issuer, size and cost rules."""
    rng=np.random.default_rng(73)
    accounts=np.ones(n)
    previous=[{} for _ in range(n)]
    for year,g in sets.items():
        symbols=g.ticker.tolist()
        sector=g.sector.tolist()
        keys=[str(c) if pd.notna(c) and str(c)!='0' else t for c,t in zip(g.cik,symbols)]
        path,_=holding_path(px.loc[g.entry.iloc[0]:str(year)+'-12-31'],symbols)
        gross=path.iloc[-1].to_dict()
        unfilled={t for t in symbols if pd.isna(px.at[g.entry.iloc[0],t])}
        for i in range(n):
            count,issuers,chosen={ },set(),[]
            for j in rng.permutation(len(g)):
                if keys[j] in issuers or count.get(sector[j],0)>=PER_SECTOR:continue
                issuers.add(keys[j])
                count[sector[j]]=count.get(sector[j],0)+1
                chosen.append(symbols[j])
                if len(chosen)==SIZE:break
            total=sum(gross[t] for t in chosen)
            accounts[i]*=trade_cost(previous[i],chosen,unfilled=unfilled)*total/SIZE
            previous[i]={t:gross[t]/total for t in chosen if t not in unfilled}
    trials=pd.Series(accounts-1,name='return')
    trials.to_csv(R/'random.csv',index_label='trial')
    test=pd.read_csv(R/'test.csv',index_col=0)
    print('Random p5/median/p95',trials.quantile([.05,.5,.95]).round(4).tolist())
    for k in ['ensemble','spy','sentiment']:
        print(k,'above fraction',float((trials<test.loc[k,'total']).mean()))

def main():
    reconcile()
    sets=annual_sets(load(),pd.read_parquet(R/'scores.parquet'))
    sets={y:g for y,g in sets.items() if 2021<=y<=2025}
    px=pd.read_parquet(D/'quotes.parquet')
    comparisons(sets,px,px.loc['2020-12-31':END].index)
    chance(sets,px)
    data=json.loads((WEB/'lab.json').read_text())
    trials=pd.read_csv(R/'random.csv')['return']
    ensemble=pd.read_csv(R/'test.csv',index_col=0).loc['ensemble','total']
    sens=pd.read_csv(R/'sensitivity.csv')[['scenario','total','stress','drawdown']]
    data['meta']['audit']=dict(sensitivity=sens.to_dict('records'),
        random=dict(trials=len(trials),p05=float(trials.quantile(.05)),median=float(trials.median()),
                    p95=float(trials.quantile(.95)),belowEnsemble=float((trials<ensemble).mean())))
    tmp=WEB/'lab.tmp'
    tmp.write_text(json.dumps(data,separators=(',',':'),allow_nan=False))
    tmp.replace(WEB/'lab.json')
if __name__=='__main__':main()
