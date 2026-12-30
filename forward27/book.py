"""Paper accounting for independent portfolios. No broker, no position sizing from future prices."""
from collections import Counter
from math import fsum, isfinite, isclose
from datetime import datetime
from zoneinfo import ZoneInfo

NY=ZoneInfo('America/New_York')
START='2026-12-31'
END='2027-12-31'
NAMES={'A':'Original ML portfolio','B':'Rank-weighted momentum','C':'Eight-stock momentum',
       'D':'Cash-backed value','E':'ML downside protection','F':'SPY · S&P 500','G':'QQQ · Nasdaq-100'}
RANGE={'B':12,'C':8,'D':12,'E':12,'F':1,'G':1}
BENCH={'F':[{'ticker':'SPY','weight':1.}],'G':[{'ticker':'QQQ','weight':1.}]}

def require(value,why):
    if not value:raise ValueError(why)


def calendar(days):
    pairs={}
    for j in range(12):
        month='2026-12' if j==0 else f'2027-{j:02}'
        signal,entry=[d for d in days if d.startswith(month)][-2:]
        pairs[signal]=dict(entry=entry,month=j)
    require(pairs.get('2026-12-30',{}).get('entry')==START,'Calendar differs from mandate')
    return pairs


def open_window(now,signal,entry):
    begin=datetime.fromisoformat(signal+'T16:15').replace(tzinfo=NY)
    stop=datetime.fromisoformat(entry+'T09:30').replace(tzinfo=NY)
    return begin<=now<stop


def verify_targets(spec,month,seen):
    expected=set('BCDE' if month==0 else 'DE' if month%3==0 else 'E')
    require(set(spec)==expected,'Unexpected trading accounts')
    for code,orders in spec.items():
        n=len(orders)
        require(n<=RANGE[code] and (month>0 or n==RANGE[code]),'Wrong slot count')
        require(all(len({p[k] for p in orders})==n for k in ('ticker','security','issuer')),'Duplicate issuer')
        require(max(Counter(p['sector'] for p in orders).values(),default=0)<=2,'Industry limit')
        for j,p in enumerate(orders):
            w=(12-j)/78 if code=='B' else 1/RANGE[code]
            require(isclose(p['weight'],w,abs_tol=1e-10),'Weight drift')
        for field in ('ticker','security'):
            bucket=seen.setdefault((code,field),set())
            additions={p[field] for p in orders}
            if month and code=='E':require(additions<=bucket,'Unexpected E purchase')
            bucket.update(additions)
            require(len(bucket)<=20,'Annual purchasing limit')


def empty():
    return dict(cash=10000.,holdings={},fees=0.,value=10000.,warnings=[])


def solve(net,book,weights,rate):
    reserve=net
    for i in range(15):
        traded=fsum(abs(reserve*weights.get(k,0.)-book.get(k,0.)) for k in book.keys()|weights.keys())
        fee=rate*traded
        if abs(reserve+fee-net)<1e-10:break
        reserve=net-fee
    require(reserve>0 and abs(reserve+fee-net)<1e-7,'Unfunded trade')
    return reserve,fee


def step(code,book,quotes,day,orders=None):
    """Chain observed total returns within the same feed revision. Never sell at a stale price."""
    cash=book['cash']
    current={}
    alerts=[]
    blocked=False
    def price(d,t):
        return float(quotes.at[d,t]) if d in quotes.index and t in quotes.columns else float('nan')
    def valid(p):return isfinite(p) and p>0
    for t,old in book['holdings'].items():
        a=price(old['observed'],t)
        b=price(day,t)
        value=old['value']
        if valid(a) and valid(b):
            current[t]=dict(old,value=value*b/a,observed=day)
        else:
            blocked=True
            alerts.append(f"{t} carried at its {old['observed']} mark. Check quotes and corporate actions.")
            current[t]=old.copy()
    values={t:p['value'] for t,p in current.items()}
    net=fsum(values.values())+cash
    fee=0.
    trades={}
    if orders is not None and blocked:
        alerts.append('Rebalance skipped because an existing holding could not be priced.')
    if orders is not None and not blocked:
        live={}
        for p in orders:
            t=p['ticker']
            if valid(price(day,t)):live[t]=p
            else:alerts.append(t+' has no entry close. Slot held in cash.')
        if code in BENCH:require(len(live)==1,'ETF benchmark missing')
        weights={t:p['weight'] for t,p in live.items()}
        require(fsum(weights.values())<=1+1e-10,'Leverage')
        capital,fee=solve(net,values,weights,0. if code in BENCH else .001)
        current={t:dict(ticker=t,name=p.get('name') or t,value=capital*weights[t],observed=day)
                 for t,p in live.items()}
        cash=capital*max(0.,1-fsum(weights.values()))
        trades={t:capital*weights.get(t,0.)-values.get(t,0.) for t in set(values)|set(live)}
    end=cash+fsum(p['value'] for p in current.values())
    require(isfinite(end) and end>0 and abs(end+fee-net)<1e-6,'Balance mismatch')
    return dict(cash=cash,holdings=current,value=end,fees=book['fees']+fee,
                charged=fee,trades=trades,warnings=alerts)


def advance(snapshots,targets,px,days):
    """Replay missed valuation dates using only already dated, precommitted orders."""
    account=snapshots[-1]['accounts'] if snapshots else {}
    result=[]
    for day in days:
        orders=targets.get(day,{}).copy()
        if day==START:orders.update(BENCH)
        account={c:step(c,account.get(c,empty()),px,day,orders.get(c))
                 for c in sorted(set(account)|set(orders))}
        require(set(BENCH)<=set(account),'Benchmarks not started')
        result.append(dict(date=day,accounts=account))
    return result

