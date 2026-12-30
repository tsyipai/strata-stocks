"""Daily sleeve accounting with post-fee target weights, drift and an explicit fill lag."""
from dataclasses import dataclass
from .common import np, pd, require


@dataclass
class Book:
    index: pd.DatetimeIndex
    columns: pd.Index
    returns: np.ndarray
    exposure: np.ndarray
    target: np.ndarray
    traded: np.ndarray
    fee: np.ndarray
    rf: np.ndarray

    @property
    def nav(self):
        return 10000*np.cumprod(1+self.returns, axis=0)

    @property
    def starts(self):
        return np.r_[0,1+np.flatnonzero(np.diff(self.index.to_period('M').asi8))]

    @property
    def monthly(self):
        return np.multiply.reduceat(1+self.returns, self.starts, axis=0)-1


def simulate(tape, orders, rate=.001, delay=0, changes_only=False):
    require(0<=rate<=.05 and delay>=0, 'Trading assumptions')
    require(tape.index.is_unique and tape.index.is_monotonic_increasing, 'Tape dates')
    require(tape.index.equals(orders.loc[tape.index[0]:tape.index[-1]].index), 'Calendar mismatch')
    inputs = tape[['market','rf']].to_numpy()
    require(np.isfinite(inputs).all() and inputs.min()>-1, 'Missing or invalid returns')
    orders = orders.shift(delay)
    targets = orders.ffill().fillna(1.).loc[tape.index].to_numpy()
    require(targets.min()>=0 and targets.max()<=1, 'Invalid weight')
    trade = orders.loc[tape.index].notna().to_numpy(copy=True)
    if changes_only:
        trade = np.vstack([np.ones(targets.shape[1],bool),np.diff(targets,axis=0)!=0])
    trade[0] = True
    ret, equity, turnover = [np.empty_like(targets) for _ in range(3)]
    prev = np.ones(targets.shape[1])
    for i,(stock,rf) in enumerate(inputs):
        t = np.where(trade[i],targets[i],prev)
        # Solve abs(t * (1 - fee) - prev) for the dollar amount traded on one dollar.
        d = t-prev
        traded = np.abs(d)/(1+rate*np.sign(d)*t)
        asset = t*(1+stock)
        value = asset+(1-t)*(1+rf)
        equity[i] = t
        turnover[i] = traded
        ret[i] = value*(1-rate*traded)-1
        prev = asset/value
    return Book(tape.index,orders.columns,ret,equity,targets,turnover,rate*turnover,inputs[:,1])


def underwater(nav):
    return 1-nav/np.maximum(10000.,np.maximum.accumulate(nav,axis=0))


def stats(b):
    v = b.nav
    monthly = b.monthly
    years = len(monthly)/12
    excess = b.returns-b.rf[:,None]
    starts = b.starts
    months = np.add.reduceat(b.exposure,starts,axis=0)/np.diff(np.r_[starts,len(v)])[:,None]
    rallies = monthly[:,0]>=.05
    missed = (months<=.75)&rallies[:,None]
    shifts = np.diff(b.target,axis=0,prepend=np.ones((1,len(b.columns))))
    result = pd.DataFrame(dict(id=b.columns, terminal=v[-1], cagr=(v[-1]/10000)**(1/years)-1,
        drawdown=underwater(v).max(axis=0), sharpe=excess.mean(axis=0)/excess.std(axis=0,ddof=1)*np.sqrt(252),
        exposure=b.exposure.mean(axis=0), tradedPerYear=b.traded.sum(axis=0)/years,
        fees=(b.fee*np.vstack([np.full(len(b.columns),10000.),v[:-1]])).sum(axis=0),
        reductions=(shifts<0).sum(axis=0), increases=(shifts>0).sum(axis=0),
        worstDay=b.returns.min(axis=0), worstMonth=monthly.min(axis=0),
        rallies=rallies.sum(), missed=missed.sum(axis=0),
        rallyGap=(monthly[rallies,0:1]-monthly[rallies]).mean(axis=0)))
    full = result.iloc[0]
    result['relief'] = 1-result.drawdown/full.drawdown
    result['goals'] = ((result.relief>=.2)&(result.cagr>=full.cagr)&(result.sharpe>full.sharpe))
    return result
