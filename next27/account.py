"""Fractional close-to-close accounting. All P&L is per portfolio, before its trade costs."""
from collections import Counter, defaultdict
from math import fsum, isfinite
from forward27.book import solve, empty, require
from .strategy import NAMES,OPENING

BASE=.001
HIGH=.005


def step(old,px,day,targets,rate):
    def quote(t,d):
        return float(px.at[d,t])
    def valid(v):
        return isfinite(v) and v>0
    marks={}
    gains={}
    stale={}
    warnings=[]
    for t,p in old['holdings'].items():
        a,b=quote(t,p['observed']),quote(t,day)
        if not valid(a) or not valid(b):
            marks[t]=p.copy()
            stale[t]=p['value']
            warnings.append(f"{t} carried at its {p['observed']} close. Check missing prices and corporate actions.")
        else:
            marks[t]=dict(p,value=p['value']*b/a,observed=day)
        gains[t]=marks[t]['value']-p['value']
    cash=old['cash']
    book={t:p['value'] for t,p in marks.items()}
    equity=cash+fsum(book.values())
    charge=0.
    trades={}
    if stale and targets is not None:
        warnings.append('Entire rebalance skipped because an existing holding lacked a current price.')
    elif targets is not None:
        live={}
        for p in targets:
            t=p['ticker']
            if valid(quote(t,day)):
                live[t]=p
            else:
                warnings.append(t+' lacks an executable close. Its slot stays in cash.')
        w={t:p['weight'] for t,p in live.items()}
        require(fsum(w.values())<=1. and len(w)<=12,'Unexpected leverage or stock count')
        funded,charge=solve(equity,book,w,rate)
        marks={t:dict(ticker=t,name=live[t]['name'],observed=day,value=funded*weight)
               for t,weight in w.items()}
        cash=funded*(1-fsum(w.values()))
        trades={t:w.get(t,0.)*funded-book.get(t,0.) for t in sorted(set(w)|set(book))}
        require(abs(charge-fsum(abs(x) for x in trades.values())*rate)<1e-7,'Incorrect fees')
    value=cash+fsum(p['value'] for p in marks.values())
    require(cash>=0 and value>0 and isfinite(value) and
            abs(old['value']+fsum(gains.values())-charge-value)<1e-6,'Inconsistent daily attribution')
    return dict(value=value,holdings=marks,fees=old['fees']+charge,charged=charge,trades=trades,
                cash=cash,warnings=warnings,pnl=gains,zeroRecovery=value-fsum(stale.values()))


def advance(history,orders,px,days):
    """Skip a missed decision. Only stored orders may affect the valuation ledger."""
    current=history[-1] if history else None
    out=[]
    for day in days:
        if current is None:
            require(day==OPENING and day in orders,'No original opening orders')
        row=dict(date=day)
        for key,rate in [('accounts',BASE),('stress',HIGH)]:
            row[key]={code:step(current[key][code] if current else empty(),px,day,
                                orders[day][code] if day in orders else None,rate)
                      for code in NAMES}
        out.append(row)
        current=row
    return out


def attribution(amounts):
    return [dict(ticker=t,pnl=v) for t,v in sorted(amounts.items(),key=lambda pair:(-pair[1],pair[0]))]


def reports(rows,code):
    months=defaultdict(list)
    total=Counter()
    for r in rows:
        months[r['date'][:7]].append(r)
        total.update(r['accounts'][code]['pnl'])
    prior=10000.
    entries=[]
    for month,days in months.items():
        local=Counter()
        for r in days:local.update(r['accounts'][code]['pnl'])
        fees=fsum(r['accounts'][code]['charged'] for r in days)
        end=days[-1]['accounts'][code]['value']
        require(abs(prior+fsum(local.values())-fees-end)<1e-6,'Monthly return discrepancy')
        entries.append(dict(month=month,value=end,net=end/prior-1,through=days[-1]['date'],
                            fees=fees,attribution=attribution(local)))
        prior=end
    return dict(attribution=attribution(total),monthly=entries)

