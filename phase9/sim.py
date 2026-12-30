"""Buy-and-hold engine. Targets are immutable before outcomes are looked up."""
import numpy as np
import pandas as pd

from .policies import allocate
from .prices.paths import load_year


def execute(weights, gross, meta, calendar, stress):
    """Weights include entry cost. Closed positions settle to zero-yield cash."""
    if list(calendar[1:].strftime('%Y-%m-%d'))!=list(gross.index) or set(meta.entry)!={str(calendar[0].date())}:
        raise ValueError("Session alignment failed")
    fee = .005 if stress else .001
    tickers = weights.index
    m = meta.loc[tickers]
    filled = m.entry_ok.to_numpy(dtype=bool)
    basis = np.where(filled,1/(1+fee),1.)
    paths = (1+gross[tickers].to_numpy()).cumprod(axis=0)
    expected = 1 + m['stress' if stress else 'net'].to_numpy()
    if not np.allclose(paths[-1],expected,rtol=1e-10,atol=1e-12) or (paths[:,~filled]!=1).any():
        raise ValueError('Unreconciled endpoint')
    equity = np.maximum(0,paths[-1]-m.cash_ratio.to_numpy())*filled
    array = weights.to_numpy()
    costs = ((1-basis)+fee*equity*basis) @ array
    nav = np.vstack([basis, paths*basis])
    nav[-1] -= fee*equity*basis
    value = 1+(nav-1)@array
    if (value<=0).any() or not np.isfinite(value).all():
        raise ValueError('Invalid basket value')
    returns = value/np.vstack([np.ones(value.shape[1]),value[:-1]])-1
    return pd.DataFrame(returns,index=calendar,columns=weights.columns),costs


def simulate(panel, rules, outcomes, reference, years):
    base,stress,log,annual = [],[],[],[]
    for year in years:
        frame=panel[panel.year==year].set_index('ticker').sort_index()
        w=allocate(frame,rules)
        r,b=np.nonzero(w.to_numpy())
        log.append(pd.DataFrame(dict(year=year,id=w.columns[b],ticker=w.index[r],
                                     weight=w.to_numpy()[r,b],issuer=frame.issuer_id.to_numpy()[r])))
        calendar=reference.index[reference.index.year==year]
        meta=outcomes[outcomes.year==year].set_index('ticker')
        m=meta.loc[w.index]
        if not (m.security==frame.security_id).all():
            raise ValueError('Issuer mapping disagrees with outcomes')
        stats=pd.DataFrame(dict(id=w.columns,year=year,names=w.gt(0).sum(0).values))
        for column, flags in [('unfilled',~m.entry_ok),('unresolved',m.unresolved & m.entry_ok),
                              ('proxy',m.entry_proxy),('filing_gap',frame.filing_date.isna())]:
            stats[column] = (flags.astype(int) @ w.gt(0).astype(int)).values
        stats['cash_weight']=1-m.entry_ok.astype(float).to_numpy()@w.to_numpy()
        for shocked,parts in [(False,base),(True,stress)]:
            gross,missing=load_year(year,shocked)
            ret,fees=execute(w,gross,meta,calendar,shocked)
            parts.append(ret)
            if not shocked:
                stats['flagged_days']=(missing[w.index].sum() @ w.gt(0).astype(int)).values
                stats['fees']=fees
            stats['stress' if shocked else 'net']=(1+ret).prod().values-1
        annual.append(stats)
    return pd.concat(base),pd.concat(stress),pd.concat(annual,ignore_index=True),pd.concat(log,ignore_index=True)


def measures(daily,rf):
    years=daily.index.year.nunique()
    nav=(1+daily).cumprod()
    dd=1-nav/nav.cummax().clip(lower=1)
    excess=daily.sub(rf.loc[daily.index],axis=0)
    df=pd.DataFrame(dict(cagr=nav.iloc[-1]**(1/years)-1,max_dd=dd.max(),
                         sharpe=np.sqrt(252)*excess.mean()/excess.std(ddof=1),total=nav.iloc[-1]-1))
    df.index.name='id'
    return df


def metrics(base, stress, reference):
    frame=measures(base,reference.RF).join(measures(stress,reference.RF).add_prefix("stress_"))
    frame['target']=(frame.cagr>=.16)&(frame.max_dd<=.2)&(frame.sharpe>=.90)
    frame['floor_sharpe']=frame[['sharpe','stress_sharpe']].min(axis=1,skipna=False)
    return frame.sort_values(['target','floor_sharpe','cagr','id'],ascending=[False,False,False,True])


def screen(base, stress, reference, ids, count):
    table=metrics(base[ids],stress[ids],reference)
    chosen=[]
    for family in 'EQVRCM':
        order=[i for i in table.index if i.startswith(family)]
        distinct=base[order].T.drop_duplicates().index
        if len(distinct)<count:
            raise ValueError('Insufficient distinct paths')
        chosen.extend(distinct[:count])
    table['selected']=table.index.isin(chosen)
    return table,chosen
