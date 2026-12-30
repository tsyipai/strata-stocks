"""Replay frozen predictions. Annual eligibility depends only on information at selection."""
from collections import Counter
import json
import pandas as pd
import numpy as np
from lab.features import D,R,load
from strategy import LIMIT,SIZE,PER_SECTOR,trade_cost

WEB=D.parent.parent/'web'
COMBINED='Combined'
MODELS={
 'ensemble':('Ensemble',COMBINED,'Five trained models vote using validation-weighted ranks. The top 12 stocks enter at equal weights, with up to two per sector.'),
 'momentum':('Momentum','Signals','LightGBM ranks returns using trend, volatility and price history.'),
 'fundamental':('Fundamentals','Signals','LightGBM ranks stocks using lagged earnings, sales, profitability, leverage and cash flow.'),
 'value':('Value','Signals','LightGBM uses financial ratios based on reported public float. The float can be stale and excludes affiliates.'),
 'sentiment':('Sentiment','Signals','LightGBM uses one archived GDELT news sample per month. This portfolio requires a recent tone match.'),
 'ridge':('Ridge','Algorithms','A regularized linear model trained on all inputs.'),
 'xgb':('XGBoost','Algorithms','A gradient-boosted tree model trained on all inputs.'),
 'lgb':('LightGBM','Algorithms','A second boosted tree model trained on all inputs, with settings chosen by time-ordered validation.'),
 'rf':('Random forest','Algorithms','An average of 55 independently sampled regression trees trained on all inputs.'),
 'mlp':('Neural network','Algorithms','A two-hidden-layer network with 48 and 16 units trained on all inputs.'),
 'no_news':('Without news','Controls','LightGBM on the same stock universe without any GDELT inputs. Compare with LightGBM.'),
 'no_macro':('Without macro','Controls','LightGBM without the macroeconomic and market context variables. Compare with LightGBM.'),
 'price':('Prices only','Controls','Same price features as Momentum, without financial statements, macro indicators or news.'),
}
# Avoid duplicate control curve. Momentum already serves as price-only control.
MODELS.pop('price')
BANK_FAILURES={'SIVB':'2023-03-10','SBNY':'2023-03-13','FRC':'2023-05-01'}

def eligible(g,k):
    if k=='sentiment':return g.n_tone.notna()|g.n_tone_trailing.notna()
    if k=='fundamental':return g.filing_date.notna()
    if k=='value':return g.v_book_float.notna()|g.v_sales_float.notna()|g.v_earnings_float.notna()
    return pd.Series(True,index=g.index)

def choose(g,k,size=SIZE):
    if type(size)!=int or not 1<=size<=LIMIT:raise ValueError('Annual pick count exceeds limit')
    if g.date.nunique()!=1:raise ValueError('Selection requires a single signal date')
    ordered=g.loc[eligible(g,k)&g[k].notna()].sort_values([k,'ticker'],ascending=[False,True])
    selected,sectors,issuers=[],Counter(),set()
    for i,r in ordered.iterrows():
        key=str(r.cik) if pd.notna(r.cik) and str(r.cik)!='0' else r.ticker
        if key in issuers or sectors[r.sector]>=PER_SECTOR:continue
        selected.append(i)
        issuers.add(key)
        sectors[r.sector]+=1
        if len(selected)==size:break
    if not selected:raise ValueError('No eligible holdings')
    return g.loc[selected].copy()

def factors(g):
    def avg(pos,neg=[]):
        a=g[pos+neg].rank(pct=True)
        a[neg]=1-a[neg]
        return a.mean(axis=1).rank(pct=True)*100
    return pd.DataFrame({'Momentum':avg(['p_skip252','p_skip126','p_high252']),
        'Fundamentals':avg(['f_earnings_yoy','f_sales_yoy','f_cashflow_assets','f_roa'],['f_leverage']),
        'Value':avg(['v_book_float','v_sales_float','v_earnings_float','v_cashflow_float']),
        'Sentiment':avg(['n_tone','n_market_tone','n_tone_trailing']),
        'Risk':avg([],['p_vol252','p_down126'])})

def holding_path(prices,names,stress=False):
    # Never replace a pick after seeing missing returns. Terminal gaps are logged.
    gross={}
    incidents=[]
    for ticker in names:
        p=prices[ticker]
        if pd.isna(p.iloc[0]):
            gross[ticker]=1.
            incidents.append((ticker,p.index[0],'entry unavailable, cash'))
            continue
        a=p/p.iloc[0]
        if a.isna().any():
            last=a.last_valid_index()
            if a.loc[:last].isna().any():
                incidents.append((ticker,last,'interior quote gap, carry'))
            a=a.ffill()
            if last!=a.index[-1]:
                resolution=BANK_FAILURES.get(ticker)
                if resolution and resolution<=a.index[-1]:a.loc[resolution:]=0.
                if stress:a.loc[a.index>last]=0.
                incidents.append((ticker,last,'bank failure, write off' if resolution else 'last mark held flat'))
        gross[ticker]=a
    return pd.DataFrame(gross,index=prices.index),incidents

def basket(px,dates,picks,stress=False):
    yearly,events,nav=[],[],1.
    last={}
    for year,chosen in picks.items():
        date=chosen.entry.iloc[0]
        trading=dates[(dates>=date)&(dates<=str(year)+'-12-31')]
        syms=chosen.ticker.tolist()
        path,problems=holding_path(px.loc[trading],syms,stress)
        for t,day,why in problems:events.append(dict(year=year,ticker=t,day=day,reason=why))
        unfilled={t for t in syms if pd.isna(px.at[date,t])}
        amount=trade_cost(last,syms,unfilled=unfilled)
        daily=path.mean(axis=1)*amount*nav
        yearly.append(daily.iloc[1:])
        final=path.iloc[-1]
        last=(final.drop(index=list(unfilled))/final.sum()).to_dict() if final.sum() else {}
        nav=daily.iloc[-1]
    out=pd.concat([pd.Series([1.],index=dates[:1]),*yearly])
    if not out.index.equals(dates):raise ValueError('Account calendar mismatch')
    return out,events

def stats(curve):
    r=curve.pct_change().dropna()
    return dict(total=curve.iloc[-1]/curve.iloc[0]-1,annualized=(curve.iloc[-1]/curve.iloc[0])**(365.2425/(pd.Timestamp(curve.index[-1])-pd.Timestamp(curve.index[0])).days)-1,
        drawdown=(curve/curve.cummax()-1).min(),volatility=r.std()*252**.5,
        sharpe_zero=r.mean()/r.std()*252**.5,ending=curve.iloc[-1]/curve.iloc[0]*1e4)

def annual_sets(panel,scores):
    annual=panel[(panel.date.str[5:7]=='12')&(panel.date>='2020-12')].merge(scores,on=['date','ticker'],validate='1:1')
    return {int(date[:4])+1:g for date,g in annual.groupby('date')}

def plain(v):
    return None if pd.isna(v) else round(float(v),3)


def main():
    panel=load()
    px=pd.read_parquet(D/'quotes.parquet')
    info=json.loads((R/'training.json').read_text())
    scores=pd.read_parquet(R/'scores.parquet')
    dates=px.loc[info['test']:].index[1:]
    sets=annual_sets(panel,scores)
    inputs={y:factors(g) for y,g in sets.items()}
    paths,stress,models,logs,holdings={},{},[],[],[]
    for k,(name,category,description) in MODELS.items():
        picks={y:choose(g,k) for y,g in sets.items()}
        nav,events=basket(px,dates,picks)
        paths[k]=nav
        stress[k]=basket(px,dates,picks,True)[0]
        logs.extend([dict(model=k,**e) for e in events])
        records={}
        for year,g in picks.items():
            a=g.entry.iloc[0]
            p,_=holding_path(px.loc[a:str(year)+'-12-31'],g.ticker)
            items=[]
            for rank,(i,row) in enumerate(g.iterrows(),1):
                factors_at={col:plain(val) for col,val in inputs[year].loc[i].items()}
                company=row['name'] if pd.notna(row['name']) else row.ticker
                item=dict(ticker=row.ticker,name=company,sector=row.sector,
                          score=plain(row[k]*100),ret=float(p[row.ticker].iloc[-1]-1),factors=factors_at)
                items.append(item)
                holdings.append(dict(model=k,year=year,rank=rank,signal=row.date,trade=a,
                    ticker=row.ticker,company=company,sector=row.sector,weight=1/len(g),
                    score=item['score'],gross_return=item['ret'],filing=row.filing_date,
                    accession=row.accession,news_screen=row.news_date,**factors_at))
            records[year]=items
        models.append(dict(id=k,name=name,group=category,description=description,curve=nav.round(9).tolist(),
                       ic=info['ic'][k],weight=info['weights'].get(k),picks=records))
    base=pd.read_csv(D.parent.parent/'results/daily.csv',index_col=0)
    benchmarks={'spy':'SPY','qqq':'QQQ','original':'Strategy','leaders':'Prior top 10'}
    for k,name in benchmarks.items():
        nav=base.loc[dates,name]/10000
        paths[k]=nav
        models.append(dict(id=k,name=name,group='Benchmark',description=name,curve=nav.tolist(),picks={},ic=None,weight=None))
    for k in ['MSFT','AAPL','NVDA']:
        paths[k]=px.loc[dates,k]/px.at[dates[0],k]
        models.append(dict(id=k,name=k,group='Stock',curve=paths[k].tolist(),picks={},ic=None,weight=None))
    panel_nav=pd.DataFrame(paths)
    results=pd.DataFrame({k:stats(nav.loc[:'2025-12-31']) for k,nav in paths.items()}).T
    results['terminal_stress']=pd.Series({k:nav.loc['2025-12-31']-1 for k,nav in stress.items()})
    print(results.round(4).to_string())
    results.to_csv(R/'test.csv',index_label='model')
    (panel_nav*10000).round(6).to_csv(R/'daily.csv',index_label='date')
    annual=panel_nav.groupby(panel_nav.index.str[:4]).last().pct_change(fill_method=None).iloc[1:]
    annual.to_csv(R/'yearly.csv',index_label='year')
    print(annual.ensemble)
    print(logs)
    pd.DataFrame(logs,columns=['model','year','ticker','day','reason']).to_csv(R/'incidents.csv',index=False)
    pd.DataFrame(holdings).to_csv(R/'picks.csv',index=False)
    coverage=pd.read_csv(R/'coverage.csv')
    post=coverage[coverage.date>='2014-02']
    meta=dict(trainingRows=info['rows'],featureCount=len(info['features']),companies=info['companies'],
        months=info['trainMonths'],firstSignal=info['firstSignal'],lastTrain=info['lastTrain'],
        validation='Dec 2015 – Nov 2019',test='2021–2025',fitSeconds=info['fitSeconds'],
        coverage=[
          dict(name='Price history',fraction=float(coverage.eligible.sum()/coverage.index_names.sum()),
               detail='Share of historical S&P 500 member-months with 253 consecutive adjusted closes.'),
          dict(name='SEC financials',fraction=float(coverage.sec.sum()/coverage.eligible.sum()),
               detail='Eligible rows with a lagged 10-Q or 10-K. Individual financial fields can still be missing.'),
          dict(name='News tone',fraction=float(post.news.sum()/post.eligible.sum()),
               detail='Eligible rows with a company match since February 2014. One archived GDELT day is sampled per month.')],
        notes=['Ticker counts include renames and share classes. Reported public float excludes affiliates and can be stale. Sector labels are approximate.',
        'Training uses only returns known before each validation period. The last training outcome was observed in November 2020.',
        'GDELT can count mentions of a platform or exchange. Recent FinBERT scores and X posts stay outside the ranking. Archived macroeconomic releases are delayed. Missing news is unknown.',
        'Missing terminal quotes are held flat at the last mark, with a full loss on identified bank failures. Missing data and delistings can still bias returns.'])
    out=dict(meta=meta,dates=list(dates),models=models)
    tmp=WEB/'lab.tmp'
    tmp.write_text(json.dumps(out,separators=(',',':'),allow_nan=False))
    tmp.replace(WEB/'lab.json')
if __name__=='__main__':main()

