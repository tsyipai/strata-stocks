"""Phase 4 economic quotes only. Do not rewrite signal history or training labels."""
from pathlib import Path
from copy import copy
from types import SimpleNamespace
from hashlib import sha256
import numpy as np
import pandas as pd

HERE=Path(__file__).resolve().parent
DIGEST='474e2041745ccd94a31a9aad61cebc68a1bd3bbaa36c67290d56aa2a799ef056'
# Predecessor, last-trading-day quote, successor, first mark, document filing, exchange ratio, cash, successor ID.
DEALS=[
    ('FRX',99.,'ACT','2014-07-01','2014-07-03',.3306,26.04,'SEC:0001578845:COMMON'),
    ('LO',71.4,'RAI','2015-06-12','2015-06-12',.2909,50.50,'SEC:0001275283:COMMON'),
    ('TWC',209.56,'CHTR','2016-05-18','2016-05-19',.48908178,100.,'SEC:0001091667:COMMON'),
    ('BHI',57.68,'BHGE','2017-07-05','2017-07-28',1.,17.5,'SEC:0001701605:COMMON'),
    ('RAI',65.4,'BTI','2017-07-25','2017-07-25',.526,29.44,'external:NYSE:BTI'),
    ('ARNC',16.06,'HWM+ARNC','2020-04-01','2020-04-06',1.,0.,'bundle:HWM+0.25ARNC'),
]

def require(cond,reason):
    if not cond: raise ValueError(reason)

def apply(tape):
    path=HERE/'daily.csv'
    require(sha256(path.read_bytes()).hexdigest()==DIGEST,'Changed economic price data')
    require(tape.marks is not tape.px,'Require independent valuation tape')
    data=pd.read_csv(path,float_precision='round_trip')
    require(data[['close','volume']].gt(0).all().all(),'Invalid quote')
    require(not data.duplicated(['date','symbol']).any(),'Duplicate quote')
    marks=tape.marks.copy()
    entries=tape.px.copy()
    def series(symbol,first):
        q=data.loc[(data.symbol==symbol)&(data.date>=first)].set_index('date')
        require(q.index.equals(tape.calendar[(tape.calendar>=first)&(tape.calendar<=first[:4]+'-12-31')]),'Partial coverage '+symbol)
        if symbol in ('ARNC','LEG','TIF'):
            return q.close.iloc[0]*((q.close+q.distribution)/q.close.shift()).fillna(1.).cumprod()
        require(q.adjusted.gt(0).all(),'Adjusted close gap')
        return q.close.iloc[0]*(q.adjusted/q.adjusted.iloc[0])
    def patch(ticker,values):
        old=marks.loc[values.index,ticker]
        require((old.isna()|(old==values)).all(),'Conflicting marks '+ticker)
        marks.loc[values.index,ticker]=values

    for k in ('LEG','TIF'):
        p=series(k,'2020-04-01')
        anchor=entries.at[p.index[0],k]
        require(np.isclose(anchor,p.iloc[0]),'Bad bridge '+k)
        patch(k,anchor*(p.iloc[1:]/p.iloc[0]))

    # Original parent, cum distribution. The archived legacy ticker was already
    # rescaled for its last three closes. Use nominal prices for accounting only.
    parent=series('HWM','2020-03-26')
    pre=parent.loc['2020-03-27':'2020-03-31']
    require(np.allclose(entries.loc[pre.index,'ARNC'],[12.7852,12.5706,12.31]),'Unexpected legacy scale')
    require(np.allclose(pre,[16.68,16.4,16.06],atol=.0001),'Unexpected cum prices')
    require(np.isclose(entries.at['2020-03-26','ARNC'],parent.iloc[0]),'Wrong parent bridge')
    entries.loc[pre.index,'ARNC']=pre
    marks.loc[pre.index,'ARNC']=pre
    combo=parent.loc['2020-04-01':]+.25*series('ARNC','2020-04-01')
    require(np.isclose(entries.at['2020-04-01','ARNC'],13.2),'Unexpected orphan quote')
    marks.at['2020-04-01','ARNC']=combo.iloc[0]
    patch('ARNC',combo.iloc[1:])
    updates=[]
    for old,last,new,day,filed,ratio,cash,key in DEALS:
        prior=tape.calendar[tape.calendar.get_loc(day)-1]
        require(np.isclose(entries.at[prior,old],last),'Wrong settlement anchor '+old)
        if old!='ARNC':patch(old,cash+ratio*series(new,day))
        event=SimpleNamespace(ticker=old,effective=day,filed=filed,action='stock',successor=new,
                              cash_component=cash,reference_adjusted=last,last_raw=last,
                              stop_before=str(int(day[:4])+1)+'-01-01')
        require(not tape.deals.get(old) or tape.deals[old]==[event],'Conflicting event '+old)
        require(tape.keys.get((day,new),key)==key,'Conflicting successor '+old)
        updates.append((event,key))
    for event,key in updates:
        tape.keys[event.effective,event.successor]=key
        tape.deals[event.ticker]=[event]
    tape.marks=marks
    tape.valuation_entries=entries
    # Preserve the original tape.px for the decision engine. Bind the inherited
    # valuation method to a view with the three economic entry prices.
    tape.value.cache_clear()
    view=copy(tape)
    view.px=entries
    view.__dict__.pop('value',None)
    tape.value=view.value
    return tape
