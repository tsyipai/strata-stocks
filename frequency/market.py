"""Economic prices are used only after a dated basket has been selected."""
from collections import defaultdict
from functools import lru_cache
from types import SimpleNamespace
import numpy as np
import pandas as pd
from lab.identity import identity
from lab.ledger import _marks
from lab.price_review import DISPUTED
from lab.valuation import audited
from .selection import HERE,P,N


class Market:
    def __init__(self):
        annual=pd.read_parquet(HERE.parent/'lab/results/targets/rolling.parquet').query('year<=2025')
        (px,marks,events),_,_=audited(annual)
        self.px=px.loc[:P['last_mark']]
        self.marks=marks.loc[:P['last_mark']]
        self.calendar=self.px.index
        self.deals=defaultdict(list)
        stock=events.query("action=='stock' and effective<='2025-12-31'")[['effective','successor']]
        stock=identity(stock.set_axis(['date','ticker'],axis=1).reset_index(drop=True))
        self.keys={(r.date,r.ticker):r.security_id for r in stock.itertuples()}
        for e in events.itertuples():
            self.deals[e.ticker].append(e)

    @lru_cache(None)
    def value(self,ticker,security,entry,end):
        start=self.px.at[entry,ticker]
        marks=self.marks.loc[entry:end,ticker]
        missing=int(marks.isna().sum())
        if not np.isfinite(start) or start<=0:
            return SimpleNamespace(curve=None,successor=None,cash=0.,unresolved=False,
                                   status='entry unavailable, cash',missing=missing)
        values,status,last=_marks(marks,ticker)
        assert values is not None and np.isclose(values[0],start) and len(values)>=2
        successor=security
        cash=0.
        stale=last!=end and 'write off' not in status
        suspect=any(entry<=d<=end for d in DISPUTED.get(ticker,()))
        for e in self.deals[ticker]:
            if not entry<e.effective<=end: continue
            assert end<e.stop_before
            if e.action=='cash':
                successor=None
                status='cash settlement'
            else:
                successor=self.keys[e.effective,e.successor]
                status='shares of '+e.successor
                if e.cash_component>0:
                    cash=e.cash_component*e.reference_adjusted/e.last_raw/start
        if suspect:status+=' / disputed'
        if stale and 'last mark' not in status:status+=' / last mark held flat'
        return SimpleNamespace(curve=values/start,successor=successor,cash=cash,
                              unresolved=stale or suspect,status=status,missing=missing)


def allocate(opening,book,keys,rate):
    """Net old positions before deducting transaction costs. Cash slots earn zero."""
    inherited=sum(book.values())
    prev=[book.get(k,0.) for k in keys]
    after=opening
    for _ in range(20):
        slot=after/N
        volume=inherited+len(prev)*slot-2*sum(min(slot,p) for p in prev)
        volume=max(0.,volume)
        new=opening-volume*rate
        if abs(new-after)<1e-10:break
        after=new
    assert abs(new-after)<1e-7
    return new/N,volume,volume*rate


def run_path(market,orders,rule):
    # Each scenario carries its own shares and costs into the next review.
    rates=[P['bps']/1e4,P['stress_bps']/1e4,P['bps']/1e4,0.]
    funds=[float(P['capital'])]*4
    books=[{} for _ in rates]
    nav=[funds[0]]
    previous={}
    log=[]
    positions=[]
    for o in orders:
        targets=o.targets
        mark=[market.value(r.ticker,r.security_id,o.entry,o.end) for r in targets]
        live=[(r,p) for r,p in zip(targets,mark) if p.curve is not None]
        keys={r.security_id:r.ticker for r,p in live}
        assert len(keys)==len(live)<=N
        n=market.calendar.get_loc(o.end)-market.calendar.get_loc(o.entry)+1
        begin=funds.copy()
        for scenario,rate in enumerate(rates):
            slot,vol,fee=allocate(begin[scenario],books[scenario],keys,rate)
            uninvested=slot*(N-len(live))
            assert abs(slot*len(live)+uninvested+fee-begin[scenario])<1e-6
            next_book=defaultdict(float)
            close=uninvested
            if scenario==0:
                daily=np.full(n,uninvested,dtype=float)
                base_fee=fee
                volume=vol
                base_slot=slot
                cash=uninvested
            for r,p in live:
                amount=0. if scenario==2 and p.unresolved else float(slot*p.curve[-1])
                if p.successor and amount>0:
                    remaining=amount-slot*p.cash
                    assert remaining>=-1e-7
                    next_book[p.successor]+=max(remaining,0.)
                close+=amount
                if scenario==0:daily+=slot*p.curve
            assert sum(next_book.values())<=close+1e-6 and close>0
            funds[scenario]=close
            books[scenario]=next_book
        assert abs(daily[-1]-funds[0])<1e-6
        nav.extend(daily[1:])
        names=' '.join(keys.values())
        buys=' '.join(t for k,t in keys.items() if k not in previous)
        sells=' '.join(t for k,t in previous.items() if k not in keys)
        previous=keys
        log.append(dict(year=o.year,signal=o.signal,entry=o.entry,end=o.end,opening=begin[0],
            closing=funds[0],fees=base_fee,turnover=volume/begin[0],cash=cash,
            unresolved=sum(int(p.unresolved) for r,p in live),used=o.used,reserved=o.reserved,
            budget=o.budget,names=names,buys=buys,sells=sells,
            net=funds[0]/begin[0]-1,stress=funds[1]/begin[1]-1,zero=funds[2]/begin[2]-1,
            free=funds[3]/begin[3]-1))
        for r,p in zip(targets,mark):
            filled=p.curve is not None
            positions.append(dict(year=o.year,entry=o.entry,ticker=r.ticker,issuer=r.issuer_id,
                security=r.security_id,sector=r.historical_sector,weight=(1/N if filled else 0.),
                invested=base_slot if filled else 0.,gross=float(p.curve[-1]-1) if filled else 0.,
                status=p.status,unresolved=bool(p.unresolved),missing=p.missing,
                score=getattr(r,rule),filing=r.filing_date,accession=r.accession,
                successor=p.successor,cash_ratio=p.cash))
    assert len(nav)==market.calendar.get_loc(orders[-1].end)-market.calendar.get_loc(orders[0].entry)+1
    return log,positions,np.array(nav)
