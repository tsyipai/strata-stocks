"""Long-only equity and bill sleeves. Each column is an independent experiment."""
from dataclasses import dataclass
from .common import np,pd,require

@dataclass
class Simulation:
    dates: pd.DatetimeIndex
    returns: np.ndarray
    nav: np.ndarray
    monthly: np.ndarray
    fee: np.ndarray
    turnover: np.ndarray
    weights: np.ndarray
    rf: np.ndarray

def rebalance(before,target,rate):
    # Start from value 1. Solve equity change = target*(1-fee)-before.
    direction=np.sign(target-before)
    traded=np.abs(target-before)/(1+direction*rate*target)
    return traded,traded*rate

def simulate(tape,targets,rate=.001,cash=True):
    require(0<=rate<=.05,'Fee rate')
    require(tape.index.is_unique and tape.index.is_monotonic_increasing,'Invalid calendar')
    require(tape.index.to_period('M').unique().equals(targets.index),'Missing month')
    x=targets.to_numpy(dtype=float)
    require(np.isfinite(x).all() and x.min()>=0 and x.max()<=1,'Leverage or invalid weight')
    r=tape[['market','rf']].to_numpy()
    require(np.isfinite(r).all() and r.min()>-1,'Invalid daily returns')
    ends=np.r_[np.flatnonzero(np.diff(tape.index.month))+1,len(tape)]
    days=np.empty((len(r),x.shape[1]))
    fee,turn,monthly=[np.empty_like(x) for _ in range(3)]
    prev=np.ones(x.shape[1])
    start=0
    for i,stop in enumerate(ends):
        a=x[i]
        turn[i],fee[i]=rebalance(prev,a,rate)
        growth=np.cumprod(1+r[start:stop],axis=0)
        asset=growth[:,0:1]*a
        bills=growth[:,1:2] if cash else 1.
        path=asset+bills*(1-a)
        # Include each rebalance fee on the first return, following Phase 4.
        days[start]=(1-fee[i])*path[0]-1
        days[start+1:stop]=path[1:]/path[:-1]-1
        monthly[i]=(1-fee[i])*path[-1]-1
        prev=asset[-1]/path[-1]
        start=stop
    nav=10000*np.cumprod(1+days,axis=0)
    require(np.allclose(nav[-1],10000*np.prod(1+monthly,axis=0),rtol=1e-11,atol=1e-7),'Broken compounding')
    return Simulation(tape.index,days,nav,monthly,fee,turn,x,r[:,1])

def stats(sim,ids):
    excess=sim.returns-sim.rf[:,None]
    years=len(sim.monthly)/12
    opening=np.vstack([np.full(sim.nav.shape[1],10000.),sim.nav[:-1]])
    peak=np.maximum(10000.,np.maximum.accumulate(sim.nav,axis=0))
    return pd.DataFrame(dict(id=ids,terminal=sim.nav[-1],
        cagr=(sim.nav[-1]/10000)**(1/years)-1,drawdown=(1-sim.nav/peak).max(axis=0),
        sharpe=excess.mean(axis=0)/excess.std(axis=0,ddof=1)*np.sqrt(252),
        volatility=sim.returns.std(axis=0,ddof=1)*np.sqrt(252),worstDay=sim.returns.min(axis=0),
        worstMonth=sim.monthly.min(axis=0),tradedPerYear=sim.turnover.sum(axis=0)/years,
        fees=(sim.fee*opening[np.r_[True,np.diff(sim.dates.month)!=0]]).sum(axis=0),
        exposure=sim.weights.mean(axis=0)))

def selection(s,eligible):
    base=s[s.id==0].iloc[0]
    rows=s[s.id.isin(eligible)].copy()
    require(len(rows)>0 and rows.id.is_unique,'Invalid candidate set')
    rows['target']=(rows.cagr>=base.cagr)&(rows.drawdown<=.8*base.drawdown)
    r=rows.sort_values(['target','sharpe','cagr','id'],ascending=[False,False,False,True]).iloc[0]
    return dict(id=int(r.id),qualified=bool(r.target),candidates=len(rows),qualifiedCount=int(rows.target.sum()))
