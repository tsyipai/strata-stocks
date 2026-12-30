"""Only dated inputs and trailing prices enter the selection step."""
from collections import Counter
import json
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import pandas as pd
from evidence.repairs import apply_fundamentals
from lab.identity import identity
from lab.walk import D

HERE=Path(__file__).resolve().parent
P=json.loads((HERE/'protocol.json').read_text())
N=P['position_limit']
CAP=P['distinct_limit']


def history(px):
    raw=pd.read_csv(D/'members.csv',usecols=['date','ticker','entry','start_date'])
    raw=raw[raw.date.str[:7].between(P['start'],P['last_signal'])]
    assert raw.date.nunique()==180 and raw.start_date.le(raw.date).all()
    raw=identity(raw.reset_index(drop=True))
    fin=apply_fundamentals(pd.read_csv(D/'fundamentals.csv.gz'),'confirmed')
    columns=['date','ticker','filing_date','accession','f_roa','f_sales_yoy','v_book_float']
    frame=raw.merge(fin[columns],on=['date','ticker'],how='left',validate='1:1')
    assert frame.loc[frame.filing_date.isna(),columns[4:]].isna().all().all()
    for c in ['filing_date','classification_date']:
        lag=(pd.to_datetime(frame.date)-pd.to_datetime(frame[c])).dt.days
        assert lag.dropna().ge(2).all(),c
    calendar=px.index
    result=[]
    for day,g in frame.groupby('date'):
        i=calendar.get_loc(day)
        entry=g.entry.unique().item()
        assert i>=252 and calendar[i+1]==entry and calendar[i+2][:7]!=entry[:7]
        ranked,coverage=scores(g,px.iloc[i-252:i+1])
        result.append(SimpleNamespace(day=day,entry=entry,ranked=ranked,coverage=coverage))
    return result


def scores(g,past):
    assert len(past)==253 and g.date.unique().item()==past.index[-1]
    data=g.set_index('ticker').sort_index()
    close=past[data.index]
    valid=close.notna().all() & (close>0).all()
    close=close.loc[:,valid]
    x=data.loc[close.columns].copy()
    ret=close.pct_change(fill_method=None).iloc[1:]
    mom=(close.iloc[-22]/close.iloc[0]-1).rank(pct=True)
    vol=(-ret.tail(126).std()*np.sqrt(252)).rank(pct=True)
    sales=x.f_sales_yoy.rank(pct=True).fillna(.5)
    book=x.v_book_float.rank(pct=True).fillna(.5)
    trend=bool(past.SPY.iloc[-1]>past.SPY.tail(200).mean())
    x['momentum_skip']=mom
    x['sales_growth']=sales
    x['low_vol']=vol
    x['roa']=x.f_roa.rank(pct=True).fillna(.5)
    x['book_value']=book
    x['trend_regime']=mom if trend else vol
    x['value_momentum']=(book+mom)/2
    x['growth_momentum']=(sales+mom)/2
    x['dual']=mom
    x['above']=close.iloc[-1]>close.tail(200).mean()
    x['positive']=close.iloc[-1]>close.iloc[0]
    coverage=dict(signal=past.index[-1],roster=len(g),eligible=len(x),
                  unmapped=int(x.issuer_id.str.startswith('UNKNOWN:').sum()),
                  above=trend,**{k:int(x[k].notna().sum()) for k in ['f_roa','v_book_float','f_sales_yoy']})
    x=x[~x.issuer_id.str.startswith('UNKNOWN:')]
    assert x.index.is_unique and np.isfinite(x[list(P['rules'])]).all().all()
    rows=list(x.reset_index().itertuples(index=False))
    # Input rows are ticker-sorted, including ties. Ranks are scoped to this signal.
    return {rule:sorted(rows,key=lambda r:-getattr(r,rule)) for rule in P['rules']},coverage


def pick(ranking,rule,mode,freq,j,initial,prior,seen,symbols):
    """Release eight potential new names over the remaining dates in the year."""
    budget=N if not j else CAP if mode=='immediate' else N+(CAP-N)*j//(freq-1)
    assert len(seen)<=budget and len(symbols)<=budget
    queue=ranking
    if j and mode=='buffer':
        keep=[x for x in ranking[:24] if x.security_id in prior]
        queue=keep+ranking
    if j and mode in ('reset','exit'):
        queue=[x for x in ranking if x.security_id in initial]
    basket=[]
    issuers=set()
    counts=Counter()
    for r in queue:
        if r.issuer_id in issuers or counts[r.historical_sector]>=P['industry_limit']: continue
        if (len(seen)>=budget and r.security_id not in seen) or (len(symbols)>=budget and r.ticker not in symbols):continue
        # First choose the ranked slots. Trend screens can leave a slot in cash.
        basket.append(r)
        seen.add(r.security_id)
        symbols.add(r.ticker)
        issuers.add(r.issuer_id)
        counts[r.historical_sector]+=1
        if len(basket)==N:break
    targets=[x for x in basket if (rule!='dual' or x.positive) and (mode!='exit' or x.above)]
    return targets,{x.security_id for x in basket},budget


def schedules(months):
    for rule in P['rules']:
        for mode,freqs in P['modes'].items():
            for freq in freqs:
                result=[]
                for k in range(0,len(months),12//freq):
                    y=2011+k//12
                    j=k%12//(12//freq)
                    if j==0:
                        seen,symbols,initial,prior=set(),set(),set(),set()
                        used_ids,used_names=set(),set()
                    m=months[k]
                    targets,pool,budget=pick(m.ranked[rule],rule,mode,freq,j,initial,prior,seen,symbols)
                    if not j:initial=pool
                    prior={x.security_id for x in targets}
                    used_ids.update(prior)
                    used_names.update(x.ticker for x in targets)
                    end=months[k+12//freq].entry if k+12//freq<len(months) else P['last_mark']
                    assert len(prior)==len(targets)<=N and max(len(seen),len(symbols))<=budget<=CAP
                    result.append(SimpleNamespace(year=y,signal=m.day,entry=m.entry,end=end,targets=targets,
                       used=max(len(used_ids),len(used_names)),reserved=max(len(seen),len(symbols)),budget=budget))
                yield rule,mode,freq,result
