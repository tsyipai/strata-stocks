"""Replay a fixed monthly US equity roster, with optional individual exits."""
from hashlib import sha256
from itertools import product
from pathlib import Path
import json

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
DATA = HERE.parent/'data'
TRIGGERS = ('5d loss 6%', '21d loss 10%', '63d drawdown 15%', '21d SPY lag 8pp', 'Volatile 21d loss')
GRID = list(product(range(5), ('daily','Thursday'), (1.,.5), ('review','rebound')))
START = 10000.


def require(test, reason):
    if not test:
        raise ValueError(reason)


def inputs():
    info = json.loads((HERE/'provenance.json').read_bytes())
    for name, digest in info['package'].items():
        require(sha256((HERE/name).read_bytes()).hexdigest()==digest, name)
    for name in ('reference.csv','daily.csv'):
        require(sha256((DATA/name).read_bytes()).hexdigest()==info['sources']['phase7/data/'+name], name)
    with np.load(HERE/'prices.npz', allow_pickle=False) as p:
        x = dict(p)
    ix = pd.DatetimeIndex(x['dates'], name='date')
    tickers = pd.Index(x['tickers'])
    roster = json.loads((HERE/'roster.json').read_bytes())
    ref = pd.read_csv(DATA/'reference.csv', index_col='date', parse_dates=['date'])
    rf = pd.read_csv(DATA/'daily.csv', index_col='date', parse_dates=['date']).loc[ref.index,'rf']
    require(ix.is_monotonic_increasing and ix.is_unique and tickers.is_unique,'Duplicate keys')
    require(ix[128:].equals(ref.index) and len(ref)==3772 and np.isfinite(rf).all(), 'Sessions')
    require(np.max(np.abs(x['spy'][128:]/x['spy'][127:-1]-1-ref.spy.values))<1e-12, 'SPY')
    previous = 127
    annual = {}
    for i, row in enumerate(roster['reviews']):
        a,b = ix.get_loc(row['entry']),ix.get_loc(row['end'])
        require(a==previous and ix.get_loc(row['signal'])==a-1 and a<b, 'Signal chronology')
        require(ix[a+1].month==i%12+1 and ix[b].year==2011+i//12, 'Month alignment')
        require(ix[a+1].to_period('M')==ix[b].to_period('M'), 'Month boundary')
        previous = b
        picks = row['picks']
        current = {p['security'] for p in picks}
        require(len(current)==len(picks)==len({p['issuer'] for p in picks})<=12,'Roster')
        symbols, securities = annual.setdefault(ix[b].year,(set(),set()))
        for pick in picks:
            t = pick['ticker']
            symbols.add(t)
            securities.add(pick['security'])
            if pick['successor'] and pick['successor']!=pick['security']:
                require(t=='SE' and pick['successor']=='external:NYSE:ENB','Unknown successor')
                symbols.add('ENB')
                securities.add(pick['successor'])
            j = tickers.get_loc(t)
            path = x['mark'][a:b+1,j]
            quote = x['quote'][a-127:b+1,j]
            require(np.isfinite(path).all() and path.min()>0 and
                    abs(path[-1]/path[0]-1-pick['gross'])<1e-11, 'Marks '+t)
            missing = np.flatnonzero(~np.isfinite(quote))
            if len(missing):
                expected = {'CVC':'2016-06-21','SE':'2017-02-27'}.get(t)
                require(expected and ix[a-127+missing[0]]==pd.Timestamp(expected) and
                        np.all(~np.isfinite(quote[missing[0]:])), 'Unexplained quote gap '+t)
            require(np.all(quote[np.isfinite(quote)]>0), 'Invalid price')
    require(previous==len(ix)-1 and len(roster['reviews'])==180, 'Missing review')
    counts = {str(y):max(len(t),len(s)) for y,(t,s) in annual.items()}
    require(len(counts)==15 and max(counts.values())<=20, 'Annual limit')
    return x, ix, tickers, roster, ref, rf.to_numpy(), counts


def signals(quotes, spy):
    """Row j uses history through close j+126, never the following execution price."""
    window = np.lib.stride_tricks.sliding_window_view(quotes,127,axis=0)
    px = window[:,:,-1]
    # Compare gross factors to preserve inclusive boundaries such as 90/100.
    r5 = px/window[:,:,-6]
    r21 = px/window[:,:,-22]
    dd = px/window[:,:,-63:].max(axis=-1)
    lagging = r21 <= (spy[126:]/spy[105:-21])[:,None]-.08
    ret = window[:,:,1:]/window[:,:,:-1]-1
    shock = ret[:,:,-21:].std(axis=-1,ddof=1)>1.2*ret.std(axis=-1,ddof=1)
    sell = np.stack([r5<=.94, r21<=.90, dd<=.85, lagging&(r21<1),
                     (r21<=.94)&shock, np.zeros_like(shock)],axis=1)
    recover = (r5>=1.02)&(px>window[:,:,-10:].mean(axis=-1))
    return sell, recover


def monthly(nav, existing, old_total, weight, rate):
    """Net holdings by security. Solve remaining wealth after trading costs."""
    capital = nav.copy()
    for _ in range(12):
        equity = capital[:,None]*weight
        traded = old_total + (equity-2*np.minimum(existing,equity)).sum(axis=1)
        capital = nav-rate*traded
    require(np.allclose(equity,capital[:,None]*weight,rtol=1e-12,atol=1e-10),'Fee equation')
    return capital, equity, traded


def adjust(equity, bills, sell, restore, fraction, rate):
    sold = equity*sell*fraction
    bought = bills*restore/(1+rate)
    return (equity-sold+bought, np.where(restore,0.,bills+sold*(1-rate)),
            (sold+bought).sum(axis=1))


def _simulate(bundle, rate, original=False):
    require(0<=rate<=.05, 'Invalid fee rate')
    x, ix, tickers, roster, ref, rf, counts = bundle
    grid = ([] if original else GRID) + [(5,'daily',1.,'review')]
    names = (['J'] if original else [f'S{i+1:03d}' for i in range(40)]+['Aligned'])
    titles = [f'{TRIGGERS[t]} · {freq} · {"full" if f==1 else "half"} · {back}'
              for t,freq,f,back in grid[:-1]] + ['Original J' if original else 'January-aligned J']
    tests = np.array([g[0] for g in grid])
    daily = np.array([g[1]=='daily' for g in grid])[:,None]
    fraction = np.array([g[2] for g in grid])[:,None]
    fast = np.array([g[3]=='rebound' for g in grid])[:,None]
    n = len(grid)
    nav = np.full(n,START)
    records = np.full((len(ref),n),np.nan)
    fees, turn, expo, cuts, restores = np.zeros((5,n))
    stock = np.empty((n,0))
    old_ids = []
    for i,row in enumerate(roster['reviews']):
        a,b = ix.get_loc(row['entry']),ix.get_loc(row['end'])
        picks = row['picks']
        ids = [p['security'] for p in picks]
        cols = tickers.get_indexer([p['ticker'] for p in picks])
        mark = x['mark'][a:b+1,cols]
        quote = x['quote'][a-127:b+1,cols]
        if not original:
            sell, restore = signals(quote[:-2],x['spy'][a-127:b-1])
        # A mandatory cash event has already converted the position to idle cash.
        # A mandatory share conversion stays in equity until this review.
        old_total = stock.sum(axis=1)
        start = 0
        if i%12==0 and not original:
            k = a+1-128
            records[k] = -rate*old_total/nav
            fees += rate*old_total
            turn += old_total/nav
            nav = nav-rate*old_total
            old_total = np.zeros(n)
            old_ids = []
            start = 1
        existing = np.zeros((n,len(ids)))
        for j, key in enumerate(ids):
            if key in old_ids:
                existing[:,j] = stock[:,old_ids.index(key)]
        for d in range(start,b-a):
            # First affected return ends on a+d+1, fill on a+d, signal on a+d-1.
            k = a+d+1-128
            if d==start:
                paused = np.zeros_like(existing,dtype=bool) if original else sell[d,tests]
                cuts += paused.sum(axis=1)
                weights = (1-paused*fraction)/12
                capital, stock, traded = monthly(nav,existing,old_total,weights,rate)
                bills = capital[:,None]*paused*fraction/12
                idle = capital*((12-len(ids))/12)
            else:
                traded = np.zeros(n)
                if not original:
                    check = (daily | (ix[a+d-1].weekday()==3)) & np.isfinite(quote[d+127])
                    danger = sell[d,tests]
                    cut = check & ~paused & danger
                    back = check & paused & ~danger & fast & restore[d]
                    paused = (paused|cut)&~back
                    cuts += cut.sum(axis=1)
                    restores += back.sum(axis=1)
                    stock, bills, traded = adjust(stock,bills,cut,back,fraction,rate)
            cost = rate*traded
            fees += cost
            turn += traded/nav
            equity = stock.sum(axis=1)
            expo += equity/(nav-cost)
            require(np.max(np.abs(equity+bills.sum(axis=1)+idle+cost-nav))<1.e-7,'Accounting')
            stock *= mark[d+1]/mark[d]
            bills *= 1+rf[k]
            if ix[a+d+1]==pd.Timestamp('2016-06-21'):
                j = [p['ticker'] for p in picks].index('CVC')
                idle += stock[:,j]
                stock[:,j] = 0.
            close = stock.sum(axis=1)+bills.sum(axis=1)+idle
            records[k] = close/nav-1
            nav = close
        old_ids = [p['successor'] for p in picks]
    require(np.isfinite(records).all() and np.all(records>-1), 'Invalid returns')
    require(np.allclose(START*np.prod(1+records,axis=0),nav,rtol=1.e-11),'Compounding')
    metrics = pd.DataFrame(dict(id=names,title=titles,fees=fees,tradedPerYear=turn/15,
                                exposure=expo/len(ref),terminal=nav,stockCuts=cuts.astype(int),
                                earlyRestores=restores.astype(int),maxNames=max(counts.values())))
    return pd.DataFrame(records,index=ref.index,columns=names), metrics


def verify():
    bundle = inputs()
    _, _, _, roster, ref, _, counts = bundle
    daily, m = _simulate(bundle,.001,True)
    stress, _ = _simulate(bundle,.005,True)
    error = (daily.J-ref.J).abs().max()
    annual = (1+stress.J).groupby(stress.index.year).prod()-1
    stress_error = np.max(np.abs(annual.values-roster['annualStress']))
    require(error<1e-11 and stress_error<1e-11,'Reference mismatch')
    require(abs(m.fees[0]-roster['fees'])<1e-7 and abs(m.tradedPerYear[0]-roster['turnover'])<1e-10,
            'Fee or turnover mismatch')
    return dict(rows=len(daily),maxError=error,maxAnnualStressError=stress_error,
                annualNameBounds=counts,reference=m.to_dict('records')[0])


def run(rate=.001):
    """40 precommitted variants followed by the same-timing control."""
    return _simulate(inputs(),rate)


if __name__=='__main__':
    print(json.dumps(verify(),indent=2))
