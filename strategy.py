"""Annual stock ranking, with the evaluation set excluded from all fitting."""
from collections import Counter
from dataclasses import dataclass
import numpy as np
import pandas as pd
from scipy.optimize import nnls
from prices import ETFS, PRICES, rosters

START, SPLIT, TEST_END = 2011, 2021, 2025
LIMIT, SIZE, PER_SECTOR = 20, 12, 2
SIGNALS = ['12–1 momentum', '6–1 momentum', '1-month reversal', 'Low volatility', 'Near 52-week high']
PENALTIES = (1, 10, 100, 1000)
DEFAULT_COST = 10  # basis points per dollar traded


def load(path=PRICES):
    px = pd.read_csv(path, index_col='date', parse_dates=True)
    if px.index.has_duplicates or not px.index.is_monotonic_increasing or px.SPY.isna().any():
        raise ValueError('Expected unique ascending trading days with SPY coverage')
    if ((px <= 0) | np.isinf(px)).any().any():
        raise ValueError('Invalid prices')
    return px, rosters()


@dataclass
class Snapshot:
    year: int
    asof: pd.Timestamp
    trade: pd.Timestamp
    members: pd.DataFrame
    excluded: list
    raw: pd.DataFrame
    factors: pd.DataFrame
    trailing: pd.Series


def december(px, year):
    days = px.index[(px.index.year == year) & (px.index.month == 12)]
    if len(days) < 18 or days[-1].day < 28:
        raise ValueError(f'Incomplete December {year}')
    return days[-2], days[-1]


def snapshot(px, dow, year, *, planned_trade=None):
    """Features end one trading session before the entry close. No outcome screens."""
    if planned_trade is None:
        asof, trade = december(px, year-1)
    else:
        asof, trade = px.index[-1], planned_trade
        if asof >= trade or trade.year != year-1 or trade.month != 12:
            raise ValueError('Paper decision must precede the December trade')
    stocks = dow.loc[dow.year == year-1, ['ticker','name','sector']].set_index('ticker')
    if len(stocks) != 30 or not stocks.index.is_unique:
        raise ValueError(f'Verify the December {year-1} roster')
    funds = pd.DataFrame.from_dict({k:[v+' SPDR',v] for k,v in ETFS.items()},
                                   orient='index',columns=['name','sector'])
    members = pd.concat([stocks,funds]).sort_index()
    history = px.loc[:asof,members.index].tail(253)
    if len(history) < 253:
        raise ValueError('Need a full year of price history')
    excluded = history.columns[history.isna().any()].tolist()
    valid_short = {2018:['DD'],2020:['DOW']}.get(year,[])
    if excluded != valid_short:
        raise ValueError(f'Unexpected gaps in signal window for {year}: {excluded}')
    history = history.drop(columns=excluded)
    members = members.loc[history.columns]
    now = history.iloc[-1]
    month = history.iloc[-22]
    raw = pd.concat([month/history.iloc[0]-1,month/history.iloc[-127]-1,
                     1-now/month, -history.pct_change(fill_method=None).std()*np.sqrt(252),
                     now/history.max()-1],axis=1)
    raw.columns = SIGNALS
    # Relative ranks bound the influence of extreme returns and have the same scale.
    factors = (raw.rank()-1)/(len(raw)-1)-.5
    return Snapshot(year,asof,trade,members,excluded,raw,factors,now/history.iloc[0]-1)


def targets(px, snap):
    # The last training result must be observable before the first evaluation trade.
    end = december(px,snap.year)[0]
    window = px.loc[snap.trade:end,snap.factors.index]
    if window.isna().any().any():
        raise ValueError(f'Unresolved training outcome gap in {snap.year}')
    rank = (window.iloc[-1]/window.iloc[0]).rank()
    return (rank-1)/(len(rank)-1)-.5


def fit(samples, penalty):
    """Non-negative ridge, shrunk toward a weak, balanced prior on rank slopes."""
    x = np.vstack([s.factors.values for s,_ in samples])
    y = np.concatenate([r.values for _,r in samples])
    n = x.shape[1]
    anchor = np.eye(n)*np.sqrt(penalty)
    prior = np.full(n, .25/n)
    beta,_ = nnls(np.vstack([x,anchor]),np.r_[y,anchor @ prior])
    if not beta.sum():
        beta = prior
    return beta/beta.sum()


def train(px, dow):
    samples = []
    for year in range(START,SPLIT):
        snap = snapshot(px,dow,year)
        samples.append((snap, targets(px,snap)))
    scores = {}
    for penalty in PENALTIES:
        scores[penalty] = []
        for i in range(4,len(samples)):
            s, target = samples[i]
            predicted = s.factors @ fit(samples[:i],penalty)
            scores[penalty].append(float(predicted.corr(target,method='spearman')))
    best = max(PENALTIES,key=lambda p:(np.mean(scores[p]),p))
    beta = fit(samples,best)
    return beta,dict(weights=dict(zip(SIGNALS,beta.tolist())),rows=sum(len(r) for _,r in samples),
                     validation=scores,penalty=best,through=str(december(px,SPLIT-1)[0].date()),
                     omissions={s.year:s.excluded for s,_ in samples if s.excluded})


def select(order, sectors, size=SIZE):
    if type(size) is not int or not 1 <= size <= LIMIT:
        raise ValueError('Annual pick count must be between 1 and 20')
    chosen, used = [], Counter()
    for symbol in order:
        if symbol not in chosen and used[sectors[symbol]] < PER_SECTOR:
            chosen.append(symbol)
            used[sectors[symbol]] += 1
            if len(chosen) == size:
                break
    if not chosen:
        raise ValueError('No eligible positions')
    return chosen


def orders(s, beta):
    score = s.factors @ beta
    ordered = score.sort_values(ascending=False,kind='stable').index
    stocks = s.trailing.drop(index=list(ETFS))
    leaders = stocks.sort_values(ascending=False,kind='stable').head(10).index.tolist()
    return select(ordered,s.members.sector), leaders, score


def trade_cost(previous, chosen, bps=DEFAULT_COST, *, unfilled=()):
    """Post-trade fraction of incoming wealth, including actual buys and sells."""
    if not 0 <= bps <= 100:
        raise ValueError('Cost outside 0 to 100 basis points')
    if len(chosen)>LIMIT or not chosen or len(set(chosen))!=len(chosen):
        raise ValueError('Invalid list of holdings')
    executed = [k for k in chosen if k not in unfilled]
    sold = sum(w for k,w in previous.items() if k not in executed)
    remaining = 1.
    for _ in range(10):
        traded = sold+sum(abs(remaining/len(chosen)-previous.get(k,0)) for k in executed)
        remaining = 1-traded*bps/10000
    return remaining


def simulate(years, group='picks', bps=DEFAULT_COST):
    """Daily NAV. Rebalance fees reduce the first return of each new year."""
    result, last = [], {}
    nav = 1.
    for year in years:
        symbols = year[group]
        path = year['path'][symbols]
        gross = path.mean(axis=1)
        level = nav * trade_cost(last,symbols,bps) * gross
        if not result:
            result.append(pd.Series([nav],index=path.index[:1]))
        result.append(level.iloc[1:])
        end = path.iloc[-1]
        last = (end/end.sum()).to_dict()
        nav = level.iloc[-1]
    return pd.concat(result)


def evaluate(px, dow, beta, year):
    s = snapshot(px,dow,year)
    picks, leaders, score = orders(s,beta)
    window = px.loc[s.trade:f'{year}-12-31',list(s.members.index)+['SPY','QQQ']]
    if len(window) < 2 or window.isna().any().any():
        raise ValueError(f'Unresolved evaluation price gap in {year}')
    return dict(snap=s,picks=picks,leaders=leaders,score=score,path=window/window.iloc[0])
