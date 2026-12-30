"""Audit retained decimal returns, session dates, frequency differences, and SPY overlap."""
from datetime import date, timedelta
import json
from dateutil.easter import easter
from dateutil.relativedelta import relativedelta, MO, TH
import numpy as np
import pandas as pd
from .source import HERE, SPY, SOURCES, VINTAGE, digest, require, save, url

PINS = {
    'daily':'e005fc2686d2141e4ac9d24d0c17f959f0560cbe42c2c93dae61864348f8101d',
    'monthly':'b2c2498c242cbbbfd4760b83a3e9d274f352b2755e39167dbd801c03ef6fe213',
    'spy':'68747d29398d353ddcd42d56d3d2b6f51fc080cf90139654c7149ebdfa7ff4c9'
}
# Historical full-day exceptions alongside recurring holidays. See README.
SPECIAL = frozenset('''1980-11-04 1985-09-27 1994-04-27 2001-09-11 2001-09-12
    2001-09-13 2001-09-14 2004-06-11 2007-01-02 2012-10-29 2012-10-30 2018-12-05
    2025-01-09'''.split())


def calendar():
    def observed(d):
        return d + timedelta(days={5:-1,6:1}.get(d.weekday(),0))
    closed = {date.fromisoformat(d) for d in SPECIAL}
    for y in range(1980,2026):
        ny = date(y,1,1)
        # Saturday New Year's does not close the previous trading year early.
        if ny.weekday()!=5:
            closed.add(observed(ny))
        if y>=1998:
            closed.add(ny+relativedelta(weekday=MO(3)))
        if y>=2022:
            closed.add(observed(date(y,6,19)))
        closed.update({
            date(y,2,1)+relativedelta(weekday=MO(3)),
            easter(y)-timedelta(days=2),
            date(y,5,31)+relativedelta(weekday=MO(-1)),
            observed(date(y,7,4)),
            date(y,9,1)+relativedelta(weekday=MO(1)),
            date(y,11,1)+relativedelta(weekday=TH(4)),
            observed(date(y,12,25))
        })
    return [d.date().isoformat() for d in pd.bdate_range('1980-01-01','2025-12-31')
            if d.date() not in closed]


def validate_dates(d, m):
    for x in (d,m):
        require(x.index.is_monotonic_increasing and x.index.is_unique, 'Disordered observations')
        require(list(x.columns)==['market','rf'], 'Unexpected schema')
        require(np.isfinite(x.values).all() and (x.abs()<.5).all().all(), 'Invalid returns')
    require(len(d)==26151 and d.index[0]=='1926-07-01' and d.index[-1]=='2025-12-31',
            'Unexpected study range')
    session = pd.to_datetime(d.index,format='%Y-%m-%d')
    require(d.index.equals(session.strftime('%Y-%m-%d')), 'Invalid sessions')
    require(m.index.to_list()==pd.period_range('1926-07','2025-12',freq='M').astype(str).to_list(),
            'Monthly coverage')
    require(d.index.str[:7].unique().equals(m.index), 'Missing month')
    require(d.loc['1980':].index.to_list()==calendar(), 'Historical exchange calendar')
    gaps = session.to_series().diff().dt.days
    require(gaps[gaps>5].to_list()==[12,7] and
            gaps[gaps>5].index.strftime('%Y-%m-%d').to_list()==['1933-03-15','2001-09-17'],
            'Unexpected long closures')


def summary(d,m):
    estimate = (d+1).groupby(d.index.str[:7]).prod()-1
    gap = (estimate-m).abs()*10000
    require((gap.max() < [41,14]).all(), 'Monthly divergence')
    require((gap.loc['1980':].max() < [19,12]).all(), 'Study divergence')
    audit = m.add_prefix('reported_').join(estimate.add_prefix('compounded_')).join(gap.add_suffix('_abs_bp'))
    audit['sessions'] = d.groupby(d.index.str[:7]).size()
    audit.index.name = 'month'
    by_period = {}
    for start in ['1926','1980']:
        sub = gap.loc[start:]
        stats = dict(months=len(sub),sessions=int(audit.loc[start:,'sessions'].sum()))
        for field in d.columns:
            stats[field] = dict(meanAbsoluteBp=float(sub[field].mean()),maximumAbsoluteBp=float(sub[field].max()),
                                largestMonth=sub[field].idxmax(),
                                reportedCagr=float((1+m.loc[start:,field]).prod()**(12/len(sub))-1),
                                compoundedCagr=float((1+estimate.loc[start:,field]).prod()**(12/len(sub))-1))
        by_period[start] = stats
    return audit,by_period


def spy_overlap(d):
    require(digest(SPY.read_bytes())==PINS['spy'], 'Changed SPY file')
    spy = pd.read_parquet(SPY,columns=['SPY']).SPY.dropna().loc[:'2025-12-31']
    require(spy.index[0]=='2008-01-02' and spy.index[-1]=='2025-12-31', 'SPY range')
    require(d.loc[spy.index[0]:].index.equals(spy.index), 'SPY and market dates differ')
    r = spy.pct_change(fill_method=None).iloc[1:]
    x = d.loc[r.index,'market']
    diff = (r-x).abs()
    require(x.corr(r)>.98,'Low SPY correlation')
    return dict(start=r.index[0],end=r.index[-1],pairedReturns=len(r),correlation=x.corr(r),
                meanAbsoluteBp=diff.mean()*10000,largestAbsoluteBp=diff.max()*10000,
                largestDate=diff.idxmax(),missingDates=0,extraDates=0)


def audit():
    paths = [(HERE/(p+'.csv')) for p in SOURCES]
    for k,path in zip(SOURCES,paths,strict=True):
        require(digest(path.read_bytes())==PINS[k], k+' data changed')
    d,m = [pd.read_csv(path,index_col='date') for path in paths]
    validate_dates(d,m)
    report,stats = summary(d,m)
    body = report.to_csv(float_format='%.10f').encode()
    meta = dict(vintage=VINTAGE,source={k:{**v,'url':url(k)} for k,v in SOURCES.items()},
                inputs=PINS,frequency=stats,spy=spy_overlap(d),reconciliation=digest(body),
                scripts={p:digest((HERE/p).read_bytes()) for p in ['source.py','check.py']})
    return body,meta


if __name__=='__main__':
    body,meta = audit()
    save(HERE/'reconciliation.csv',body)
    save(HERE/'manifest.json',(json.dumps(meta,indent=2,sort_keys=True,allow_nan=False)+'\n').encode())
    print(json.dumps(meta['frequency']['1980'],indent=2))
    print(json.dumps(meta['spy'],indent=2))
