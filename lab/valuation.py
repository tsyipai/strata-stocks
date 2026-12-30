"""Additional observations obtained after the fits. Only for measuring results."""
import numpy as np
import pandas as pd
from lab.target_data import series,realized,D
from lab.walk import digest

SUPPLEMENT=D/'valuation'

def audited(frame):
    # Restrict to the annual portfolios and validation dates. Do not change
    # training labels, forecasts, calibration, eligibility or candidate features.
    market,marks,events,_=series()
    for ticker,anchor,through in [('DISH','2022-12-30','2023-12-29'),('PARA','2024-12-20','2024-12-31')]:
        df=pd.read_csv(SUPPLEMENT/(ticker+'.csv'),index_col='date')
        original=market.at[anchor,ticker]
        if ticker=='PARA':
            overlap=df.loc[:anchor].tail(7)
            if not np.allclose(market.loc[overlap.index,ticker]/original,overlap.adj/overlap.adj.iloc[-1],atol=2e-6):
                raise ValueError('Mismatched Paramount history')
        history=df.close.loc[anchor:through]
        if not history.index.equals(market.loc[anchor:through].index) or not np.isclose(history.iloc[0],original):
            raise ValueError('Unverified return scale '+ticker)
        marks.loc[history.index,ticker]=original*(history/history.iloc[0])
    dre=pd.read_csv(SUPPLEMENT/'acquisition_prices.csv',index_col='date').adjusted
    if not np.isclose(market.at[dre.index[0],'DRE'],dre.iloc[0]) or not dre.index.equals(market.loc[dre.index[0]:dre.index[-1]].index):
        raise ValueError('Unverified DRE history')
    marks.loc[dre.index,'DRE']=dre
    extra=pd.read_csv(SUPPLEMENT/'acquisitions.csv',keep_default_na=False)
    extra['stop_before']='9999-12-31'
    for event in extra.itertuples():
        if not np.isclose(marks.at[event.reference_day,event.ticker],event.last_raw):
            raise ValueError('Settlement anchor changed')
        value=event.per_share
        if event.action=='stock':
            successor=marks.loc[event.effective:,event.successor]
            value=value*float(event.unadjusted_close)*successor/successor.iloc[0]
        marks.loc[event.effective:,event.ticker]=value
    events=pd.concat([events,extra],ignore_index=True)
    z=realized(frame.reset_index(drop=True),market,marks,events)
    return (market,marks,events),z,{f.name:digest(f) for f in SUPPLEMENT.glob('*.csv')}

