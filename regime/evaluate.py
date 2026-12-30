"""Matched samples, reliability, warning accuracy and paired time-block intervals."""
import numpy as np
import pandas as pd
from .models import MODELS,CAL,valid

SEED, DRAWS, BLOCK = 20261229,20000,6

def groups(a):
    main = a.year>=2021
    earlier = ~main
    stress = a.stress.eq(1)
    masks = {'main':main,'outside2022':main & (a.year!=2022),
             'stress':main & stress,'normal':main & ~stress,
             'stressOutside2022':main & stress & (a.year!=2022),
             'declines':main & a.decline,'declinesOutside2022':main & a.decline & (a.year!=2022),
             'other':main & ~a.decline,'calendar2022':a.date.str.startswith('2022-'),
             'earlier':earlier,'earlierStress':earlier & stress,
             'earlierDeclines':earlier & a.decline}
    masks.update({str(yr):a.year==yr for yr in range(2016,2026)})
    return masks

def summarize(a):
    records,bins = [],[]
    keys = MODELS + [k+'_annual' for k in CAL]
    # All sample definitions select full months, preserving the within-month stock ranks.
    hits = (a.groupby('date')[keys].rank(method='first',ascending=False,pct=True)<=.2).mul(a.event,axis=0)
    for sample,mask in groups(a).items():
        d = a[mask]
        valid(len(d)>0 and d.event.sum()>0,'Empty sample '+sample)
        base = ((d.control-d.event)**2).mean()
        y = d.event.to_numpy()
        for model in keys:
            p = d[model].to_numpy()
            error = ((p-y)**2).mean()
            hit = int(hits.loc[mask,model].sum())
            band = np.minimum((p*10).astype(int),9)
            absolute = 0.
            for k in range(10):
                ix = band==k
                if not ix.any():
                    continue
                absolute += abs(np.sum(p[ix]-y[ix]))
                bins.append(dict(sample=sample,model=model,lower=k/10,upper=(k+1)/10,
                                 rows=int(ix.sum()),forecast=p[ix].mean(),observed=y[ix].mean()))
            records.append(dict(sample=sample,model=model,months=d.date.nunique(),rows=len(d),
                events=int(y.sum()),forecast=p.mean(),observed=y.mean(),bias=p.mean()-y.mean(),
                ece=absolute/len(d),brier=error,reduction=1-error/base,
                logLoss=-np.mean(y*np.log(p)+(1-y)*np.log1p(-p)),caught=hit,capture=hit/y.sum()))
    return pd.DataFrame(records),pd.DataFrame(bins)

def by_month(a):
    out = []
    for date,d in a.groupby('date'):
        for k in ['entry','asof','year','stress','decline','y_spy1','y_spy3']:
            valid(d[k].nunique()==1,'Inconsistent monthly data '+k)
        r = d.iloc[0]
        row = dict(date=date,year=r.year,asof=r['asof'],entry=r.entry,stress=int(r.stress),
                   spy1=r.y_spy1,spy3=r.y_spy3,decline=bool(r.decline),
                   rows=len(d),events=int(d.event.sum()),observed=d.event.mean())
        for k in MODELS:
            row[k] = d[k].mean()
            row[k+'_brier'] = ((d[k]-d.event)**2).mean()
        out.append(row)
    m = pd.DataFrame(out)
    warnings = []
    for sample,mask in [('main',m.year>=2021),('2022',m.year==2022),
                        ('outside2022',(m.year>=2021)&(m.year!=2022)),('earlier',m.year<2021)]:
        x = m[mask]
        warn = x.stress.eq(1)
        hit = int((warn & x.decline).sum())
        warnings.append(dict(sample=sample,months=len(x),warned=int(warn.sum()),
                             drops=int(x.decline.sum()),hits=hit,misses=int((~warn & x.decline).sum()),
                             falseAlerts=int((warn & ~x.decline).sum()),correctClear=int((~warn & ~x.decline).sum()),
                             precision=hit/warn.sum(),recall=hit/x.decline.sum()))
    return m,pd.DataFrame(warnings)

def intervals(main):
    # Jointly sum paired squared errors. Give each scored stock-month equal weight.
    monthly = main[MODELS].sub(main.event,axis=0).pow(2).groupby(main.date).sum()
    n = len(monthly)
    valid(n==58 and len(main)==28733,'Evaluation sample size')
    rng = np.random.default_rng(SEED)
    starts = rng.integers(n,size=(DRAWS,(n+BLOCK-1)//BLOCK))
    idx = (starts[:,:,None]+np.arange(BLOCK)).reshape(DRAWS,-1)[:,:n]%n
    losses = monthly.to_numpy()[idx].sum(axis=1)
    diff = 1-losses[:,1:]/losses[:,0:1]
    return np.quantile(diff,[.00625,.025,.975,.99375],axis=0).T

def compare(a,metrics):
    table = metrics.pivot(index='sample',columns='model',values='reduction')
    rows = []
    for k,(lo,lo95,hi95,hi) in zip(MODELS[1:],intervals(a[a.year>=2021]),strict=True):
        col = table[k]
        wins = sum(col[str(year)]>0 for year in range(2021,2026))
        passed = lo>0 and wins>=3 and col['2022']>0 and col.outside2022>0 and col.stress>=0
        rows.append(dict(model=k,reduction=col.main,low95=lo95,high95=hi95,
                         lowAdjusted=lo,highAdjusted=hi,improvedYears=int(wins),
                         in2022=col['2022'],outside2022=col.outside2022,
                         stress=col.stress,normal=col.normal,declines=col.declines,
                         earlier=col.earlier,annualRefresh=table.loc['main',k+'_annual' if k in CAL else k],
                         passes=bool(passed)))
    return pd.DataFrame(rows)
