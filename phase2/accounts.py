"""Replay precomputed targets using independent books for each cost and loss assumption."""
from collections import defaultdict
from math import fsum
import numpy as np

def invest(opening,book,targets,rate):
    capital=opening
    total=fsum(book.values())
    for _ in range(12):
        traded=total+sum(capital*w-2*min(capital*w,book.get(k,0.)) for k,w in targets.items())
        fees=max(0.,traded)*rate
        if abs(capital+fees-opening)<1e-10:break
        capital=opening-fees
    assert 0<capital<=opening and abs(capital+fees-opening)<1e-7
    return capital,max(traded,0.),fees


def record(r,w,p,spec):
    filled=p.curve is not None
    return dict(ticker=r.ticker,security=r.security,issuer=r.issuer,sector=r.sector,
        weight=w if filled else 0.,target=w,gross=float(p.curve[-1]-1) if filled else 0.,
        status=p.status,unresolved=bool(p.unresolved),missing=p.missing,successor=p.successor,
        score=getattr(r,spec['signal']),filing=r.filing_date if isinstance(r.filing_date,str) else None,
        accession=r.accession if isinstance(r.accession,str) else None)


def evaluate(market,schedule,spec):
    rates={'net':.001,'stress':.005,'zero':.001,'free':0.}
    funds=dict.fromkeys(rates,10000.)
    books={key:{} for key in rates}
    nav=[10000.]
    reviews=[]
    annual=[]
    for i,o in enumerate(schedule):
        if i%spec['freq']==0:
            year_open=funds.copy()
            year_entry=o.entry
        priced=[(r,w,market.value(r.ticker,r.security,o.entry,o.end)) for r,w in o.targets]
        live=[(r.security,w,p) for r,w,p in priced if p.curve is not None]
        targets={k:w for k,w,p in live}
        assert len(targets)==len(live)
        item=dict(year=o.year,signal=o.signal,entry=o.entry,end=o.end,opening=funds['net'],
            picks=[record(r,w,p,spec) for r,w,p in priced],exits=o.exits,used=o.used,
            reserved=o.reserved,budget=o.budget,exposure=fsum(targets.values()))
        for s,rate in rates.items():
            opening=funds[s]
            capital,volume,fees=invest(opening,books[s],targets,rate)
            reserve=capital*max(0.,1.-item['exposure'])
            closing=reserve
            if s=='net':
                item.update(fees=fees,cash=reserve,turnover=volume/opening)
                daily=np.full(market.calendar.get_loc(o.end)-market.calendar.get_loc(o.entry),reserve)
            book=defaultdict(float)
            for key,w,p in live:
                if s=='zero' and p.unresolved:continue
                position=capital*w
                closing+=position*p.curve[-1]
                if p.successor:
                    residual=position*(p.curve[-1]-p.cash)
                    assert residual>=-1e-7
                    book[p.successor]+=max(0.,residual)
                if s=='net':daily+=position*p.curve[1:]
            assert closing>0 and sum(book.values())<=closing+1e-7
            funds[s]=closing
            books[s]=book
            item[s]=closing/opening-1
        item['closing']=funds['net']
        assert abs(daily[-1]-item['closing'])<1e-7
        reviews.append(item)
        nav.extend(daily)
        if (i+1)%spec['freq']==0:
            passive={b.lower():market.px.at[o.end,b]/market.px.at[year_entry,b]-1 for b in ['SPY','QQQ']}
            annual.append(dict(year=o.year,**passive,**{s:funds[s]/year_open[s]-1 for s in rates}))


    assert len(annual)==15 and len(nav)==len(market.px.loc[schedule[0].entry:schedule[-1].end])
    nav=np.array(nav)
    delta=np.diff(nav)/nav[:-1]
    positions=[r for row in reviews for r in row['picks']]
    def window(a,b,key='net'):
        return np.prod([1+r[key] for r in annual[a:b]])-1
    stats=dict(total=funds['net']/10000-1,cagr=(funds['net']/10000)**(1/15)-1,
        stress=funds['stress']/10000-1,zero=funds['zero']/10000-1,free=funds['free']/10000-1,
        drawdown=(nav/np.maximum.accumulate(nav)-1).min(),
        sharpe=np.sqrt(252)*delta.mean()/delta.std(ddof=1),volatility=delta.std(ddof=1)*np.sqrt(252),
        turnover=sum(row['turnover'] for row in reviews)/15,
        fees=sum(row['fees'] for row in reviews),maxUsed=max(row['used'] for row in reviews),
        exposure=np.mean([row['exposure'] for row in reviews]),
        unresolved=sum(p['unresolved'] for p in positions),unfilled=sum(p['weight']==0 for p in positions),
        wins=sum(int(r['net']>r['spy']) for r in annual),qqqWins=sum(int(r['net']>r['qqq']) for r in annual),
        early=window(0,5),middle=window(5,10),recent=window(10,15),
        recentSpy=window(10,15,'spy'),recentQqq=window(10,15,'qqq'),
        spy=window(0,15,'spy'),qqq=window(0,15,'qqq'),count=len(positions),
        triggers=sum(x['reason'] not in ('Rank or portfolio limit','No longer eligible',
            'Market exposure cut','Annual reselection') for row in reviews for x in row['exits']))
    return dict(summary=stats,reviews=reviews,annual=annual,nav=nav.tolist())

