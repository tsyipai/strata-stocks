"""Keep observable market quotes separate from actual merger proceeds."""
from pathlib import Path
import numpy as np
import pandas as pd
from lab.features import D

ACTIONS=pd.read_csv(D/'acquisitions.csv',keep_default_na=False)
if (ACTIONS.ticker.duplicated().any() or not (ACTIONS.effective<=ACTIONS.filed).all()
        or not (ACTIONS.per_share>0).all() or not ACTIONS.action.isin(['cash','stock']).all()):
    raise ValueError('Invalid acquisition manifest')

def market_prices(base):
    """Attach dated archived closes to a common anchor. No successor or cash values here."""
    px=base.copy()
    for ticker,df in pd.read_csv(D/'acquisition_prices.csv').groupby('ticker'):
        prior=df.set_index('date').sort_index()
        anchor=prior.index[0]
        if not np.isclose(px.at[anchor,ticker],prior.adjusted.iloc[0],rtol=1.e-7):
            raise ValueError('Acquisition quote scale changed for '+ticker)
        if not prior.index.is_unique or not prior.index.isin(px.index).all():
            raise ValueError('Acquisition calendar mismatch')
        px.loc[prior.index,ticker]=prior.adjusted
    # Zero-volume or placeholder observations on or after a completed acquisition
    # are not valid market prices. Preserve Twitter's last real closing session.
    for item in ACTIONS.itertuples():
        if item.reference_day==item.effective:
            px.loc[px.index>item.effective,item.ticker]=np.nan
        else:
            px.loc[px.index>=item.effective,item.ticker]=np.nan
    return px

def realized_marks(market):
    """Economic value of one previously purchased adjusted unit, for labels and NAV only."""
    marks=market.copy()
    for a in ACTIONS.itertuples():
        if a.effective>market.index[-1]:continue
        if a.effective not in market.index or a.reference_day not in market.index:
            raise ValueError('Missing reference date for '+a.ticker)
        base=market.at[a.reference_day,a.ticker]
        if not np.isclose(base,a.last_raw,rtol=1e-6):
            raise ValueError('Last nominal and adjusted prices differ for '+a.ticker)
        price=base/a.last_raw*a.per_share
        if a.action=='stock':
            successor=market.loc[a.effective:,a.successor]
            if not pd.notna(successor.iloc[0]) or float(a.unadjusted_close)<=0:raise ValueError('Bad conversion price')
            price=price*float(a.unadjusted_close)*(successor/successor.iloc[0])
        marks.loc[a.effective:,a.ticker]=price
    return marks

def assign_labels(features,market,marks):
    """Same last-session-to-last-session horizon as the account. Never fill unknown exits."""
    dates=market.index
    sessions=pd.Series(dates,index=dates).groupby(dates.str[:7]).last().to_dict()
    output=[]
    for day,g in features.groupby('date',sort=True):
        entry=g.entry.iloc[0]
        i=dates.get_loc(day)
        if g.entry.nunique()!=1 or dates[i+1]!=entry or sessions[day[:7]]!=entry:
            raise ValueError('Signal must immediately precede the month-end execution')
        end=sessions.get(str(int(entry[:4])+1)+entry[4:7])
        if end and end[:7]==dates[-1][:7]:end=None  # partial current month
        names=g.ticker.tolist()
        row=g[['date','ticker','entry']].copy()
        row['end']=end
        row['available']=end
        row['observed_return']=np.nan
        row['status']='pending'
        if end:
            period=marks.loc[entry:end,names]
            start=market.loc[entry,names]
            good_entry=start.notna()&(start>0)
            complete=period.notna().all()&good_entry
            valid_end=period.iloc[-1].notna()
            result=period.iloc[-1]/start-1
            why=pd.Series('observed',index=names,dtype='str')
            for a in ACTIONS.itertuples():
                if a.ticker in names and entry<a.effective<=end:
                    why[a.ticker]='merger'
                    row.loc[row.ticker==a.ticker,'available']=max(a.filed,end)
                    # A short halt inside an identified deal does not obscure the
                    # realized endpoint. Never infer prices for a missing entry.
                    if good_entry[a.ticker] and valid_end[a.ticker]:
                        complete[a.ticker]=True
                if a.ticker in names and entry>=a.effective:good_entry[a.ticker]=False
            why.loc[~complete]='interior gap'
            why.loc[~valid_end]='unknown exit'
            why.loc[~good_entry]='missing entry'
            row['observed_return']=result.where(complete&good_entry).to_numpy()
            row['status']=why.to_numpy()
        output.append(row)
    out=pd.concat(output).sort_index()
    if not out.index.equals(features.index):raise ValueError('Label key mismatch')
    # All ranks for a month must wait for the last label included in the ranking.
    out['available']=out.groupby('date').available.transform('max')
    out[['end','available']]=out[['end','available']].astype('str')
    out['target']=out.groupby('date').observed_return.rank(pct=True)-.5
    return out
