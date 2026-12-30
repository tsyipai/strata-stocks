"""Fit, replay and generate the website data plus independently inspectable CSVs."""
from pathlib import Path
import json
import numpy as np
import pandas as pd

from prices import DATA, ETFS
from strategy import (SPLIT, TEST_END, SIZE, DEFAULT_COST, train, load, evaluate, simulate,
                      trade_cost, select, SIGNALS)

WEB = DATA.parent/'web'
REPORT = DATA.parent/'results'
REPORT.mkdir(exist_ok=True)


def random_check(years, observed, n=2000, seed=74):
    """A descriptive reference distribution using random ranks and the same rules."""
    rng = np.random.default_rng(seed)
    pool = [(y['snap'].members.index.to_numpy(), y['snap'].members.sector.to_dict(),
             y['path'].iloc[-1].to_dict()) for y in years]
    returns = []
    for _ in range(n):
        level, weights = 1., {}
        for tickers, sectors, end in pool:
            chosen = select(rng.permutation(tickers), sectors)
            total = sum(end[t] for t in chosen)
            level *= trade_cost(weights, chosen)*total/len(chosen)
            weights = {t:end[t]/total for t in chosen}
        returns.append(level-1)
    return dict(n=n,seed=seed,median=float(np.median(returns)),
                percentile=float(np.mean(np.asarray(returns) < observed-1)),
                p10=float(np.quantile(returns,.1)),p90=float(np.quantile(returns,.9)))


def stats(curve):
    daily = curve.pct_change().dropna()
    total = curve.iloc[-1]/curve.iloc[0]
    return {'return':total-1,'annualized':total**(365.2425/(curve.index[-1]-curve.index[0]).days)-1,
            'max_drawdown':(curve/curve.cummax()-1).min(),'volatility':daily.std()*np.sqrt(252),
            'ending_10000':total*10000}


def record(y, px, dow):
    s = y['snap']
    path = y['path']
    rows = {}
    for t, item in s.members.iterrows():
        rows[t] = dict(name=item['name'],sector=item.sector,etf=t in ETFS,
                       rank=round(float((y['score'][t]+.5)*100),3),
                       factors=((s.factors.loc[t]+.5)*100).round(2).tolist(),
                       raw=s.raw.loc[t].round(6).tolist(),trail=round(float(s.trailing[t]),6))
    # Retrospective stock comparisons are kept out of the investable set.
    comparables = px.loc[path.index,dow.ticker.unique()].dropna(axis=1)
    extra = comparables.columns.difference(path.columns)
    norm = comparables[extra]/comparables[extra].iloc[0]
    paths = pd.concat([path,norm],axis=1)
    return dict(year=s.year, signal=str(s.asof.date()), dates=path.index.strftime('%Y-%m-%d').tolist(),
                picks=y['picks'], leaders=y['leaders'], rows=rows,
                prices={k:paths[k].round(9).tolist() for k in paths})


def curves(years, px):
    nav = pd.DataFrame({'Strategy':simulate(years),'Prior top 10':simulate(years,'leaders')})
    for t in ['SPY','QQQ','NVDA','MSFT','AAPL']:
        series = px.loc[nav.index,t]
        nav[t] = series/series.iloc[0]
    return nav


def main():
    px, dow = load()
    beta, model = train(px,dow)
    years = [evaluate(px,dow,beta,y) for y in range(SPLIT,px.index[-1].year+1)]
    test = years[:TEST_END-SPLIT+1]
    nav = curves(test,px)
    test_stats = nav.apply(lambda col:pd.Series(stats(col))).T
    random = random_check(test,nav.Strategy.iloc[-1])
    out = dict(model=model,random=random,years=[record(y,px,dow) for y in years],
               companies=dow.set_index('ticker').name.to_dict(),bps=DEFAULT_COST,
               size=SIZE,split=SPLIT,testEnd=TEST_END,
               lastScheduled=str(pd.bdate_range(end=f'{px.index[-1].year}-12-31',periods=1)[0].date()),
               icons=sorted(f.stem for f in (WEB/'logos').glob('*.png')))
    # Require a deliberate new study for revised weights or historical decisions.
    lock=json.loads((DATA/'frozen.json').read_text())
    if any(abs(lock['weights'][k]-v)>1e-9 for k,v in model['weights'].items()):
        raise ValueError('The model differs from the frozen study')
    periods = {str(y['year']):y for y in out['years']}
    for file in DATA.glob('paper-*.json'):
        saved=json.loads(file.read_text())
        yr=str(saved['year'])
        if yr in periods:
            if any(periods[yr][k]!=saved[k] for k in ('signal','picks','leaders')) or periods[yr]['dates'][0]!=saved['trade']:
                raise ValueError(f'Saved paper orders changed for {yr}')
    for year,recorded in lock['periods'].items():
        if year not in periods or any(periods[year][key]!=val for key,val in recorded.items()):
            raise ValueError(f'Historical orders changed for {year}')
    # Keep deliberate comparators with uninterrupted data. Exclude historical aliases.
    for key in ['DD_OLD','HWM']:
        out['companies'].pop(key,None)
    path = WEB/'results.json'
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(out,separators=(',',':'),allow_nan=False))
    temp.replace(path)
    test_stats.to_csv(REPORT/'holdout.csv')
    nav = curves(years,px)
    (nav*10000).round(4).to_csv(REPORT/'daily.csv')
    annual = nav.resample('YE').last().pct_change().dropna()
    annual.index = annual.index.year
    annual.to_csv(REPORT/'annual.csv',index_label='year')
    positions = []
    for y in out['years']:
        for i,t in enumerate(y['picks']):
            r = y['rows'][t]
            positions.append(dict(year=y['year'],signal=y['signal'],trade=y['dates'][0],
                 end=y['dates'][-1],order=i+1,ticker=t,name=r['name'],sector=r['sector'],
                 score=r['rank'],weight=1/len(y['picks']),gross_return=y['prices'][t][-1]-1,
                 **dict(zip(SIGNALS,r['factors']))))
    pd.DataFrame(positions).to_csv(REPORT/'picks.csv',index=False)
    (REPORT/'training.json').write_text(json.dumps(dict(model=model,random=random),indent=2))
    print(test_stats.round(5),annual.round(5),random,sep='\n')
    trailing_start = nav.index[nav.index<=nav.index[-1]-pd.DateOffset(years=5)][-1]
    print('Trailing 5 years, existing accounts', trailing_start,nav.index[-1])
    trailing = (nav.iloc[-1]/nav.loc[trailing_start]-1)
    print(trailing.round(5))
    trail=trailing.rename('return').to_frame()
    trail['start']=trailing_start.date()
    trail['end']=nav.index[-1].date()
    trail.to_csv(REPORT/'trailing.csv',index_label='investment')

if __name__=='__main__':
    main()
