"""Outside-window diagnostics for every dedicated re-entry policy, starting in cash each time."""
from collections import defaultdict
from math import fsum
import pandas as pd
import numpy as np
from lab.identity import identity
from lab.valuation import audited
from phase2.check import budget
from phase2.accounts import invest
from .engine import schedule,periods
from .plan import ROOT,BASE,rules,controls
from .run import PLAN,DEFAULT,read,sha,save

def extended():
    from frequency.market import Market
    tape=Market()
    df=pd.read_parquet(ROOT/'lab/results/targets/rolling.parquet').query('year<=2025')
    (tape.px,tape.marks,events),_,_=audited(df)
    tape.calendar=tape.px.index
    for r in events.query("action=='stock' and effective>'2025-12-31'").itertuples():
        k=pd.DataFrame([dict(ticker=r.successor,date=r.effective)])
        tape.keys[r.effective,r.successor]=identity(k).security_id.item()
    return tape

def candidates(tape,year):
    d=pd.read_csv(ROOT/'lab/data/members.csv',usecols=['date','entry','ticker','start_date'])
    d=identity(d.loc[d.date.str[:7].between(f'{year-1}-12',f'{year}-11')].reset_index(drop=True))
    d=d.rename(columns={'historical_sector':'sector','security_id':'security','issuer_id':'issuer'})
    parts=[]
    for day,g in d.groupby('date'):
        j=tape.calendar.get_loc(day)
        assert j>=252 and g.entry.eq(tape.calendar[j+1]).all() and (g.start_date<=day).all()
        x=tape.px.iloc[j-252:j+1]
        p=x[g.ticker]
        p=p.loc[:,p.gt(0).all()]
        q=g.set_index('ticker').loc[p.columns].copy()
        q['momentum']=(p.iloc[-22]/p.iloc[0]-1).rank(pct=True)
        for n in (5,21,63):q['ret'+str(n)]=p.iloc[-1]/p.iloc[-1-n]-1
        for n in (50,200):q['ma'+str(n)]=p.iloc[-1]/p.tail(n).mean()-1
        for n in (21,126):q['vol'+str(n)]=p.pct_change(fill_method=None).tail(n).std()*np.sqrt(252)
        q['pull']=p.iloc[-1]/p.tail(63).max()-1
        q['rel63']=q.ret63-(x.SPY.iloc[-1]/x.SPY.iloc[-64]-1)
        q['ind21']=q.ret21-q.groupby('sector').ret21.transform('median')
        parts.append(q[~q.issuer.str.startswith('UNKNOWN:')].reset_index(names='ticker'))
    assert len(parts)==12
    return pd.concat(parts,ignore_index=True)

def score(tape,orders):
    value=10000.
    held={}
    nav=[value]
    gaps=[]
    journal=[]
    for o in orders:
        prices=[(r,w,tape.value(r.ticker,r.security,o.entry,o.end)) for r,w in o.targets]
        valid=[(r.security,w,p) for r,w,p in prices if p.curve is not None]
        gaps.extend((r.ticker,o.entry,p.status) for r,w,p in prices if p.unresolved or p.curve is None)
        targets={k:w for k,w,p in valid}
        cash,volume,fee=budget(value,held,targets,.001)
        assert np.allclose([cash,volume,fee],invest(value,held,targets,.001),atol=1e-7,rtol=0)
        curve=np.full(tape.calendar.get_loc(o.end)-tape.calendar.get_loc(o.entry),cash*(1-fsum(targets.values())))
        held=defaultdict(float)
        for k,w,p in valid:
            curve+=cash*w*p.curve[1:]
            if p.successor:held[p.successor]+=cash*w*(p.curve[-1]-p.cash)
        nav.extend(curve)
        value=curve[-1]
        journal.append(dict(signal=o.signal,entry=o.entry,end=o.end,targets=targets,closing=value,fee=fee,back=o.back))
    return dict(net=value/10000-1,worst=min(nav/np.maximum.accumulate(nav)-1),flags=gaps,ledger=journal)

def main():
    lock=sha(PLAN)
    assert lock==read(DEFAULT/'manifest.json')['lock']
    tape=extended()
    rows=[]
    for year,close in [(2010,'2010-12-31'),(2026,'2026-12-24')]:
        months=periods(candidates(tape,year),tape,False)
        entry=months[0].entry
        stats={k:score(tape,schedule(s,months,close)) for k,s in controls.items() if k=='reset' or k.startswith('sell_')}
        bench={k:tape.px.at[close,k]/tape.px.at[entry,k]-1 for k in ['SPY','QQQ']}
        for t in rules[55:85]:
            key=t['id']
            stats[str(key)]=x=score(tape,schedule(t['spec'],months,close))
            rows.append(dict(year=year,trial=key,entry=entry,end=close,net=x['net'],drawdown=x['worst'],
                permanent=stats[t['control']]['net'],hold=stats['reset']['net'],gaps=len(x['flags']),**bench))
        save(BASE/f'boundary-{year}.json',dict(lock=lock,accounts=stats,**bench))
    a=pd.DataFrame(rows)
    a.to_csv(BASE/'boundary.csv',index=False)
    print(a.groupby('year').agg({'net':['min','median','max'],'SPY':'first','hold':'first','gaps':'sum'}))

if __name__=='__main__':main()
