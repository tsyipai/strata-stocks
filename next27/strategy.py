"""Fixed Phase 4 trading policies. Price ranks and GDELT scores use only dated inputs."""
from collections import Counter
from math import isfinite
import numpy as np
import pandas as pd

from forward27.book import require, calendar
from forward27 import prices
from forward27.signals import universe, context

NAMES={'H':'News and momentum', 'I':'Momentum without news tone', 'J':'Shock exit and recovery'}
FRACTION=1/12
FIRST='2026-12-30'
OPENING='2026-12-31'
END='2027-12-31'


def dates():
    return calendar(prices.sessions('2026-12-01', END))


def score(frame, market21):
    """Dense price factors, with both news variants using identical missingness."""
    z=frame.copy()
    rank=lambda s:s.rank(pct=True,method='average')
    z['momentum']=rank(z.mom)
    z['priceRank']=rank(z.ret21)
    z['toneRank']=rank(z.n_tone)
    price=z.priceRank-.5
    tone=z.toneRank-.5
    z['H']=z.momentum+.45*((tone+price)/2).fillna(0)
    z['I']=z.momentum+.225*price.where(tone.notna(),0)
    z['J']=z.momentum
    z['shock']=(z.ret21 < -.06)&(z.vol21 > 1.2*z.vol126)
    z['market21']=market21
    z['industry21']=z.groupby('sector').ret21.transform('median')
    z['relative']=(z.ret21>z.industry21)&(z.ret21>market21)
    require(np.isfinite(z[['H','I','J','industry21','market21']]).all().all(),'Invalid signal factor')
    return z.sort_values('ticker').reset_index(drop=True)


def rank(px, day):
    roster=context(day)
    symbols=list(roster.ticker)
    require(px.columns.is_unique and set(symbols+['SPY'])<=set(px.columns),'Missing roster columns')
    require(px.index.is_unique and px.index.is_monotonic_increasing and len(px)>=253
            and list(px.index)==prices.sessions(px.index[0],day),'Incomplete or future calendar')
    x=px.loc[:,symbols+['SPY']].tail(253).astype(float)
    require(not np.isinf(x.to_numpy()).any() and x.SPY.gt(0).all(),'Invalid quotes or SPY gap')
    p=x[symbols]
    p=p.loc[:,p.gt(0).all()]
    require(p.shape[1]>=450,'Insufficient complete price histories')
    a=roster.set_index('ticker').loc[p.columns,['issuer','security','name','sector','n_tone']].copy()
    a['mom']=p.iloc[-22]/p.iloc[0]-1
    a['ret21']=p.iloc[-1]/p.iloc[-22]-1
    r=p.pct_change(fill_method=None).iloc[1:]
    for k in [21,126]:
        a[f'vol{k}']=r.tail(k).std()*np.sqrt(252)
    require(a.n_tone.notna().any(),'No contemporaneously covered issuers')
    return score(a.reset_index(names='ticker'),x.SPY.iloc[-1]/x.SPY.iloc[-22]-1)


def opening(q, code):
    equities=[]
    counts=Counter()
    company=set()
    for row in q.sort_values([code,'ticker'],ascending=[False,True]).itertuples(index=False):
        if row.issuer in company or counts[row.sector]>=2:
            continue
        equities.append(row.ticker)
        counts[row.sector]+=1
        company.add(row.issuer)
        if len(equities)==12:
            break
    require(len(equities)==12,'Not enough eligible issuers')
    return equities


def explain(code,row,first,paused,was_paused):
    if row is None:
        return 'The full trailing price history is unavailable. Leave the slot in cash.'
    if first:
        base=f"Momentum percentile {row.momentum:.1%}."
        if code=='J':
            return base+' Selected in the initial momentum basket.'
        if not isfinite(row.toneRank):
            return base+' No matched news in the sample. Both adjustments are zero.'
        detail=(f" Sampled tone percentile {row.toneRank:.1%}." if code=='H' else
                ' Matched coverage, with the news tone adjustment fixed at zero.')
        return base+f" Recent price percentile {row.priceRank:.1%}."+detail
    if code!='J':
        return 'Eligible in the initial basket. Reset the slot to one twelfth.'
    if row.shock:
        return (f"21-session return {row.ret21:+.2%}, below −6%. Short volatility {row.vol21:.2%} "
                f"exceeds 1.2 times the 126-session level of {row.vol126:.2%}.")
    rel=(f"21 sessions returned {row.ret21:+.2%}, versus {row.industry21:+.2%} for the industry "
         f"median and {row.market21:+.2%} for SPY.")
    if paused:
        return 'Waiting to beat both comparisons. '+rel
    if was_paused:
        return 'Shock cleared and relative strength recovered. '+rel
    return 'No active shock. Restore the eligible slot to one twelfth. '+rel

def verify(targets,initial):
    require(set(targets)==set(initial)==set(NAMES),'Wrong account list')
    for code,holdings in targets.items():
        for field in ('ticker','issuer','security'):
            reserved={p[field] for p in initial[code]}
            current={p[field] for p in holdings}
            require(len(reserved)==12 and len(current)==len(holdings) and current<=reserved,
                    'Invalid cohort, replacement or duplicate name')
        require(max(Counter(p['sector'] for p in holdings).values(),default=0)<=2,'Industry limit')
        require(all(p['weight']==FRACTION and isfinite(p['score']) for p in holdings),'Invalid weights')


def decide(px,day,prior=None):
    review=dates()[day]
    first=review['month']==0
    require(first==(prior is None),'Invalid prior state')
    if prior:
        require(prior['date']<day and prior['entry']<day,'Repeated or unordered decision')
    ranked=rank(px,day)
    q={r.ticker:r for r in ranked.itertuples(index=False)}
    paused=set() if first else set(prior['paused'])
    targets={}
    details={}
    for code in NAMES:
        if first:
            choices=[]
            for idx,symbol in enumerate(opening(ranked,code),1):
                r=q[symbol]
                choices.append(dict(ticker=r.ticker,name=r.name,security=r.security,issuer=r.issuer,sector=r.sector,
                                    score=float(getattr(r,code)),rank=idx,weight=FRACTION))
        else:
            choices=prior['initial'][code]
        targets[code]=[]
        details[code]={}
        for selected in choices:
            t=selected['ticker']
            r=q.get(t)
            was_paused=code=='J' and t in paused
            if r is not None:
                for k in ('security','issuer','sector'):
                    require(selected[k]==getattr(r,k),'Identity changed within fixed cohort')
                if not first and code=='J':
                    if r.shock:paused.add(t)
                    elif r.relative:paused.discard(t)
            blocked=code=='J' and t in paused
            reason=explain(code,r,first,blocked,was_paused)
            if r is not None and not blocked:
                targets[code].append(selected)
            details[code][t]=dict(reason=reason,eligible=r is not None,paused=blocked,
                returned=was_paused and not blocked)
    initial=targets if first else prior['initial']
    verify(targets,initial)
    return dict(entry=review['entry'],targets=targets,details=details,paused=sorted(paused),
                eligible=len(q),covered=int(ranked.toneRank.notna().sum()),initial=initial)


def actions(card,code,held):
    result=[]
    active={p['ticker'] for p in card['targets'][code]}
    for p in card['initial'][code]:
        t=p['ticker']
        if t in active:
            action='HOLD' if t in held else 'BUY'
        elif t in held:
            action='SELL'
        else:
            continue
        result.append(dict(ticker=t,name=p['name'],action=action,weight=FRACTION if t in active else 0.,
                           signal=card['date'],entry=card['entry'],score=p['score'],
                           reason=card['details'][code][t]['reason']))
    return result

