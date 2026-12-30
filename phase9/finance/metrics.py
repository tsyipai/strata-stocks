"""Offline formulas and screens from lab/fundamentals.py, with no downloader or lab imports."""
from collections import defaultdict
from datetime import date
from functools import lru_cache
import numpy as np
import pandas as pd

FLOW = {
    'sales': ('RevenuesNetOfInterestExpense','Revenues', 'SalesRevenueNet',
              'RevenueFromContractWithCustomerExcludingAssessedTax',
              'RevenueFromContractWithCustomerIncludingAssessedTax'),
    'income': ('NetIncomeLoss','ProfitLoss','NetIncomeLossAvailableToCommonStockholdersBasic'),
    'operating': ('OperatingIncomeLoss',),
    'cashflow': ('NetCashProvidedByUsedInOperatingActivities',
                 'NetCashProvidedByUsedInOperatingActivitiesContinuingOperations'),
}
BALANCE = {
    'assets': ('Assets',),
    'liabilities': ('Liabilities',),
    'cash': ('CashAndCashEquivalentsAtCarryingValue',),
    'equity': ('StockholdersEquity','StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest'),
    'float': ('EntityPublicFloat',),
}
FIELDS = {**FLOW,**BALANCE}
ALLOW = {'10-K','10-Q','10-K/A','10-Q/A'}
LAG = 2   # calendar days from the later release date, avoiding same-day records
STALE = 210  # maximum age of statement end date at decision
FLOAT_AGE = 610


@lru_cache(maxsize=100000)
def day(s):
    return date.fromisoformat(s).toordinal()


NAN = float('nan')


def ratio(a,b):
    return a/b if b>0 else NAN


def difference(now,then,earnings=False):
    # A symmetric denominator is bounded even on a transition through zero.
    if earnings:
        return ratio(2*(now-then),abs(now)+abs(then))
    return ratio(now,then)-1


def compute(state,period,float_day,filing,accession,form):
    """Compute features from facts that have already been disclosed."""
    def get(q,quarters,field):
        return periods[q].get((quarters,field),NAN)

    def quarter(q,field):
        current=periods[q]
        if (1,field) in current:
            return current[(1,field)]
        for n in (4,3,2):
            if (n,field) in current:
                return current[(n,field)]-get(q+1,n-1,field)
        return NAN

    def trailing(field):
        # End of fiscal year, or most recent FY + YTD - corresponding prior YTD.
        current=periods[0]
        if (4,field) in current:
            return current[(4,field)]
        for n in (3,2,1):
            if (n,field) in current and (4,field) in periods[n] and (n,field) in periods[4]:
                return current[(n,field)]+get(n,4,field)-get(4,n,field)
        return sum(quarter(q,field) for q in range(4))

    # Match reporting dates, never the quarter number assigned in today's frame.
    periods=[]
    recent=[d for d in state if 0<=period-d<600 and len(state[d])>0]
    for q in range(7):
        target=period-round(q*365.25/4)
        closest=min(recent,key=lambda d:abs(target-d))
        periods.append(state[closest] if abs(closest-target)<=17 else {})

    def growth(q,field):
        return difference(quarter(q,field),quarter(q+4,field),field=='income')

    sales,ni,op,cfo=[trailing(f) for f in ('sales','income','operating','cashflow')]
    assets,equity,liabilities,cash=[get(0,0,f) for f in ('assets','equity','liabilities','cash')]
    if not np.isfinite(liabilities) and np.isfinite(equity):
        liabilities=assets-equity
    float_usd=state[float_day][0,'float'] if float_day else NAN
    syoy,eyoy=growth(0,'sales'),growth(0,'income')
    return {
        '_assets':assets, '_float':float_usd,
        'filing_date':filing, 'accession':accession, 'form':form,
        'period_end':date.fromordinal(period).isoformat(),
        'float_date':date.fromordinal(float_day).isoformat() if float_day else None,
        'f_sales_yoy':syoy,'f_sales_accel':syoy-growth(1,'sales'),
        'f_earnings_yoy':eyoy,'f_earnings_accel':eyoy-growth(1,'income'),
        'f_roa':ratio(ni,assets), 'f_operating_margin':ratio(op,sales),
        'f_leverage':ratio(liabilities,assets),'f_cash_assets':ratio(cash,assets),
        'f_asset_growth':difference(assets,get(4,0,'assets')),
        'f_cashflow_assets':ratio(cfo,assets), 'f_accruals':ratio(ni-cfo,assets),
        'v_book_float':ratio(equity,float_usd),'v_earnings_float':ratio(ni,float_usd),
        'v_sales_float':ratio(sales,float_usd),'v_cashflow_float':ratio(cfo,float_usd),
    }


def events(rows):
    """As-filed replay. Amendments and comparative figures affect later dates only."""
    state=defaultdict(dict)
    float_day=period=0
    last=('', '')
    for filed,acc,form,parts in rows:
        if (filed, acc)<last:
            raise ValueError('Unsorted accession history')
        last=(filed, acc)
        for end,n,key,priority,value in parts:
            end=day(end)
            if end>day(filed):
                raise ValueError('Fact after filing date')
            state[end][n,key]=value
            if key=='float':
                float_day=max(float_day,end)
            elif key in ('assets','income','sales'):
                period=max(period,end)
        if not period or day(filed)-period>STALE:
            continue
        yield compute(state,period,float_day,filed,acc,form)


def join_panel(members, observations):
    panel = members[['date','ticker','cik']].copy()
    panel['cutoff']=pd.to_datetime(panel.date)-pd.Timedelta(days=LAG)
    obs=observations.assign(filed=pd.to_datetime(observations.filing_date))
    # Later same-day accessions are ordered lexically in the normalized file.
    out=pd.merge_asof(panel.sort_values('cutoff'),obs.sort_values('filed',kind='stable'),
                      by='cik',left_on='cutoff',right_on='filed',direction='backward')
    dates=pd.to_datetime(out.date)
    age=(dates-pd.to_datetime(out.period_end)).dt.days
    out['f_filing_age']=(dates-out.filed).dt.days
    out['v_float_age']=(dates-pd.to_datetime(out.float_date)).dt.days
    stale=~age.between(0,STALE)
    out.loc[stale,[c for c in out if c not in ('date','ticker','cik','cutoff')]]=np.nan
    out.loc[~out.v_float_age.between(0,FLOAT_AGE),[c for c in out if c.startswith('v_')]+['float_date']]=np.nan
    if (out.filed>out.cutoff).any():
        raise ValueError('Look-ahead in SEC join')
    if len(out)!=len(members):
        raise ValueError('Membership coverage changed')
    return out.drop(columns=['cutoff','filed']).sort_values(['date','ticker'])


def screen(obs):
    """Drop ratios undermined by implausible XBRL units instead of scaling guesses."""
    cols=['f_roa','f_asset_growth','f_leverage','f_cash_assets','f_cashflow_assets','f_accruals']
    obs.loc[obs._assets<10_000_000,cols]=np.nan
    value=[c for c in obs if c.startswith('v_')]
    obs.loc[obs._float<10_000_000,value+['float_date']]=np.nan
    # Fixed magnitudes, specified independently of any return or future cross-section.
    bounds={'f_asset_growth':20,'f_leverage':6,'f_cashflow_assets':3,'f_roa':3,
            'f_accruals':3,'f_operating_margin':3,'f_sales_yoy':20,'f_sales_accel':20,
            'v_earnings_float':5,'v_cashflow_float':5,'v_book_float':20,'v_sales_float':60}
    for col,bound in bounds.items():
        obs.loc[obs[col].abs()>bound,col]=np.nan
    obs.loc[obs.f_sales_yoy<-1,'f_sales_yoy']=np.nan
    obs.loc[obs.v_sales_float<0,'v_sales_float']=np.nan
    return obs.drop(columns=['_assets','_float'])
