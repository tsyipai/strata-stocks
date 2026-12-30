"""Reviewed target histories. Prices that can be bought stay separate from payout marks."""
from pathlib import Path
import numpy as np
import pandas as pd
from lab.walk import D,R,prices,build_panel,KEYS
from lab.realized import ACTIONS
from lab.price_review import DISPUTED

OUT=R/'targets'
OUT.mkdir(exist_ok=True)
# Dated predecessor/successor pairs with an issuer match and matched quote histories.
# Ordered so VIAC's extension is available to older CBS rows. Only extend the old
# series, without reintroducing legacy JCI quotes into the JCI trading universe.
LINKS=[
 ('VIAC','PARA','2022-02-17'),('CBS','VIAC','2019-12-05'),
 ('CDAY','DAY','2024-02-01'),('COG','CTRA','2021-10-04'),
 ('DISCA','WBD','2022-04-11'),('DLPH','APTV','2017-12-05'),
 ('EQR','VMRK','2026-08-18'),('TYC','JCI','2016-09-06')]

def link_symbols(market,marks):
    px,nav=market.copy(),marks.copy()
    ids=pd.read_csv(D/'fund_ids.csv',keep_default_na=False)
    report=[]
    for old,new,start in LINKS:
        before=ids.loc[(ids.ticker==old)&(ids.end==start),'cik'].item()
        after=ids.loc[(ids.ticker==new)&(ids.start==start),'cik'].item()
        if not before or before!=after:raise ValueError('Inconsistent CIK '+old)
        reference=px[new] if old!='TYC' else pd.read_parquet(D/'quotes.parquet',columns=['JCI']).JCI
        both=pd.concat([px[old],reference],axis=1).loc[px.index<start].dropna().tail(90)
        change=both.pct_change(fill_method=None)
        corr=change.corr().iloc[0,1]
        delta=(change.iloc[:,0]-change.iloc[:,1]).abs().max()
        if not(len(both)==90 and corr>.999 and delta<.007):
            raise ValueError('Cannot verify price continuity '+old)
        anchor=both.index[-1]
        factor=both.iloc[-1,0]/both.iloc[-1,1]
        # No filling data after the latest possible one-year return for the old name.
        last=(pd.Timestamp(start)+pd.DateOffset(years=1)).strftime('%Y-%m-%d')
        days=px.index[(px.index>anchor)&(px.index<=last)]
        px.loc[days,old]=px.loc[days,new]*factor
        nav.loc[days,old]=nav.loc[days,new]*factor
        report.append(dict(previous=old,successor=new,cik=before,effective=start,
                           anchor=anchor,ratio=factor,correlation=corr,max_delta=delta))
    return px,nav,pd.DataFrame(report)

def series():
    from lab.exit_review import EXITS,reviewed_exits
    market,marks,links=link_symbols(*prices())
    # New archived deals can change the value of shares already owned. They
    # never supply a tradeable close for an otherwise ineligible candidate.
    marks=reviewed_exits(market,marks)
    events=pd.concat([ACTIONS,EXITS],ignore_index=True)
    events['stop_before']=events.stop_before.fillna('9999-12-31')
    # Exclude synthetic or stale prices after settlement. Keep a new user
    # of the ticker separate, without blocking trading of the new issue.
    for a in EXITS.itertuples():
        market.loc[(market.index>=a.effective)&(market.index<a.stop_before),a.ticker]=np.nan
    if not (events.filed>=events.effective).all():raise ValueError('Check event publication dates')
    return market,marks,events,links

def realized(panel,market,marks,events):
    calendar=market.index
    lookup=pd.Series(calendar,index=calendar).groupby(calendar.str[:7]).last()
    records=[]
    by_name={k:list(g.itertuples()) for k,g in events.groupby('ticker')}
    for day,g in panel.groupby('date'):
        entry=g.entry.unique().item()
        if entry!=calendar[calendar.get_loc(day)+1] or lookup[day[:7]]!=entry:
            raise ValueError('Not the next month-end close')
        end=lookup.get(str(int(day[:4])+1)+day[4:7])
        if not end or end[:7]==calendar[-1][:7]:continue
        names=g.ticker.tolist()
        window=marks.loc[entry:end,names]
        start=market.loc[entry,names]
        valid=start.notna() & (start>0) & window.iloc[-1].notna()
        missing=window.isna().sum()
        terminal=window.iloc[-1]/start-1
        available=pd.Series(end,index=names,dtype='str')
        category=pd.Series('observed',index=names,dtype='str')
        category.loc[missing>0]='gap'
        # Permit a confirmed liquidating payment even with missing intermediate
        # marks. A separate drawdown label requires the complete daily path.
        for t in names:
            for a in by_name.get(t,()):
                if (entry<a.effective and end>=a.stop_before) or a.effective<=entry<a.stop_before:
                    valid[t]=False
                if entry<a.effective<=end<a.stop_before:
                    available[t]=max(end,a.filed)
                    category[t]='settled'
            if t in DISPUTED and any(entry<=d<=end for d in DISPUTED[t]):valid[t]=False
        usable=valid&((missing==0)|(category=='settled')|(missing<=2))
        # Only two-sided gaps with reliable endpoints can be used for terminal labels.
        category.loc[(missing>0)&usable&(category!='settled')]='endpoints'
        category.loc[~usable]='unresolved'
        with np.errstate(invalid='ignore',divide='ignore'):
            loss=(1-window/window.cummax()).max().where(usable&(missing==0))
        total=terminal.where(usable)
        spy=float(market.at[end,'SPY']/market.at[entry,'SPY']-1)
        beat=(total>spy).astype(float).where(usable)
        if ((loss.dropna()<0)|(loss.dropna()>1)).any() or (total.dropna() < -1).any():raise ValueError('Invalid target')
        records.append(pd.DataFrame(dict(date=day,ticker=names,entry=entry,end=end,
            available=available.to_numpy(),status=category.to_numpy(),missing_sessions=missing.to_numpy(),
            total=total.to_numpy(),spy=spy,beat=beat.to_numpy(),loss=loss.to_numpy()),index=g.index))
    out=pd.concat(records).reindex(panel.index) if records else pd.DataFrame(index=panel.index,
        columns=['date','ticker','entry','end','available','status','missing_sessions','total','spy','beat','loss'])
    out['status']=out.status.fillna('pending')
    return out.assign(date=panel.date,ticker=panel.ticker,entry=panel.entry)

def data():
    from lab.identity import identity
    market,marks,events,links=series()
    p,_,members=build_panel(market,marks)
    p=identity(p)
    if p.duplicated(KEYS).any() or (p.classification_date.dropna()>p.loc[p.classification_date.notna(),'date']).any():
        raise ValueError('Invalid classification clock')
    z=realized(p,market,marks,events)
    if not p[KEYS].equals(z[KEYS]):raise ValueError('Outcome keys misaligned')
    return p,z,members,links

