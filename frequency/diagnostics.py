"""Post-study accounting diagnostics. No parameter selection or changes to registered paths."""
from collections import defaultdict
import csv
from math import fsum,prod
import numpy as np
from .run import HERE,risk,write,provenance
from .market import Market

DATA=HERE/'results'


def read(table):
    with (DATA/(table+'.csv')).open() as f:
        yield from csv.DictReader(f)


def key(r):
    return r['window'],r['rule'],r['mode'],int(r['freq'])


def history():
    reviews=defaultdict(list)
    holdings=defaultdict(list)
    for r in read('ledger'):
        reviews[key(r)].append(r)
    for p in read('positions'):
        holdings[key(p),p['entry']].append(p)
    return reviews,holdings


def pnl(reviews,holdings):
    # Account for every dollar gained or lost, normalized to each year's opening.
    contrib=defaultdict(float)
    expected=defaultdict(float)
    names=defaultdict(set)
    for k,entries in reviews.items():
        if k[2]!='rotate' or k[3] not in (1,12):continue
        for i,r in enumerate(entries):
            y=(k[0],k[1],r['year'])
            if i%k[3]==0:opening=float(r['opening'])
            t=(y,k[3])
            for p in holdings[k,r['entry']]:
                name=p['security']
                names[y,name].add(p['ticker'])
                contrib[t,name]+=float(p['invested'])*float(p['gross'])/opening
            names[y,'fees'].add('Fees')
            contrib[t,'fees']-=float(r['fees'])/opening
            expected[t]=float(r['closing'])/opening-1
    verified=defaultdict(float)
    rows=[]
    for (y,security),tickers in sorted(names.items()):
        a,b=[contrib[(y,n),security] for n in [1,12]]
        verified[y,1]+=a
        verified[y,12]+=b
        rows.append(dict(window=y[0],rule=y[1],year=y[2],security=security,tickers=' '.join(sorted(tickers)),
                         annual_contribution=a,monthly_contribution=b,monthly_minus_annual=b-a))
    for t,v in expected.items():assert abs(verified[t]-v)<1e-10
    write(DATA,'attribution',rows)


def account(market,targets,capital_share):
    # Fraction of wealth to invest is set using signals alone, before fills.
    nav=[10000.]
    book={}
    spent=0.
    for (entry,end,selected),w in zip(targets,capital_share,strict=True):
        r=0.001
        stake=w/len(selected) if selected else 0.
        positions={p['security']:market.value(p['ticker'],p['security'],entry,end) for p in selected}
        live={k:p for k,p in positions.items() if p.curve is not None}
        lo,hi=0.,nav[-1]
        for _ in range(52):
            mid=(lo+hi)/2.
            fee=r*fsum(abs((mid*stake if k in live else 0.)-book.get(k,0.)) for k in book.keys()|live.keys())
            if mid+fee>nav[-1]:hi=mid
            else:lo=mid
        spent+=nav[-1]-lo
        slot=lo*stake
        path=np.full(market.calendar.get_loc(end)-market.calendar.get_loc(entry),lo-len(live)*slot)
        book=defaultdict(float)
        for p in live.values():
            path+=slot*p.curve[1:]
            if p.successor:
                book[p.successor]+=slot*(p.curve[-1]-p.cash)
        nav.extend(path)
    return dict(**risk(np.array(nav)),fees=spent)


def diagnostic(reviews,holdings):
    # Measure the incremental contribution of selling specific names. A comparator
    # keeps the same cash target each month but spreads exposure across all eligible
    # names from the annual basket instead of picking which positions to exit.
    market=Market()
    output=[]
    for k,log in reviews.items():
        if k[2]!='exit':continue
        reset=(k[0],k[1],'reset',12)
        baskets=lambda key:[(r['entry'],r['end'],holdings[key,r['entry']]) for r in log]
        trend,base=baskets(k),baskets(reset)
        frac=[len(p[2])/12 for p in trend]
        for a,b in zip(trend,base):
            assert {p['security'] for p in a[2]}<={p['security'] for p in b[2]}
        for name,items,weight,truth in [
              ('exit',trend,frac,k),('same_cash',base,frac,None),
              ('reset',base,[len(p[2])/12 for p in base],reset)]:
            result=account(market,items,weight)
            if truth is not None:
                assert abs(result['total']-float(reviews[truth][-1]['closing'])/1e4+1)<1e-8
            output.append(dict(window=k[0],rule=k[1],control=name,avg_equity=np.mean(weight),**result))
    write(DATA,'cash_comparison',output)


if __name__=='__main__':
    initial=provenance()
    logs,items=history()
    pnl(logs,items)
    diagnostic(logs,items)
    assert initial==provenance()
    print('Annual P&L and matched cash checks passed.')
