"""Decision engine. The only price lookup after candidate assembly is for past fills and current marks."""
from collections import Counter,defaultdict
from hashlib import sha256
from math import isfinite,sqrt
from types import SimpleNamespace as Item
import json
import pandas as pd
import numpy as np
from .plan import BASE,rules,controls

def candidates():
    d=pd.read_parquet(BASE/'inputs.parquet')
    d=d.loc[d.date>='2010-12',~d.columns.str.startswith('y_')]
    d=d.merge(pd.read_parquet(BASE/'models/scores.parquet'),on=['date','ticker'],validate='1:1')
    assert len(d)==88090 and not d.filter(regex='^ml').isna().any().any()
    mom,growth,quality,value=d.x_mom,d.x_f_sales_yoy,d.x_f_roa,d.x_v_book_float
    ey,eg=d.x_v_earnings_float,d.x_f_earnings_yoy
    signals=dict(momentum=mom,growth=growth,quality=quality,value=value,quiet=1-d.x_vol126,
      growth_mom=(growth+mom)/2,value_mom=(value+mom)/2,high=d.x_peak,dip=(mom+1-d.x_ret21)/2,
      revert=1-d.x_ind21,strength=d.x_ret63,
      quality_mix=(quality+d.x_f_operating_margin+1-d.x_f_leverage)/3,garp=(quality+ey+growth)/3,
      magic=(ey+quality)/2,cashflow=(d.x_v_cashflow_float+1-d.x_f_accruals)/2,
      accelerate=(eg+d.x_f_sales_accel+d.x_f_earnings_accel)/3,
      leaders=(eg+growth+mom+d.x_peak)/4,confirmed=(growth+d.x_indmom)/2,
      qualitydip=(quality+1-d.x_ret21)/2,steady=(mom+d.x_positive+d.x_worst)/3,
      news=(d.x_n_tone+mom)/2,drift=np.where(d.f_filing_age<=45,(eg+d.x_ret21)/2,0),
      growth_tail=(growth+d.ml04)/2,momentum_ml=(mom+d.ml07)/2,ml_pair=(d.ml07+d.ml04)/2)
    d=d.assign(**signals)
    assert len(set(d.date))==180 and np.isfinite(d[list(signals)]).all().all()
    months=[]
    for day,g in d.sort_values(['date','ticker']).groupby('date'):
        rows=list(g.itertuples(index=False))
        byid={r.security:r for r in rows}
        months.append(Item(day=day,entry=g.entry.unique().item(),byid=byid,rows=rows,ranking={}))
    return months


def risk(code,r):
    trend=r.x_market<0
    thin=r.x_breadth<.4
    stress=r.x_vix>.25
    drawdown=r.x_spydd<=-.1
    if code=='none':return 1.
    if code=='trend':return 0. if trend else 1.
    if code=='dual':return 0. if trend and thin else 1.
    if code=='vol':return min(1.,.15/max(r.x_mvol,.01))
    if code=='ramp':return min(1.,r.x_breadth/.6)
    alarm=dict(weak=r.x_spy63<0,breadth=thin,vix=stress,spread=r.x_spread<0,
        dd=drawdown,cpi=r.x_cpi>.04,employment=r.x_payroll<0,jobs=r.x_unemployment>6,
        output=r.x_production<0,stag=r.x_cpi>.02 and r.x_production<.01,
        fear=sum((trend,stress,drawdown))>=2)
    return .5 if alarm[code] else 1.


def trigger(code,r,gain,peak,age):
    if code=='none':return False
    if code.startswith('ml'):
        k=int(code[2:])
        delay=1 if k<16 else [1,3,6,1,3][k-16]
        score=getattr(r,code)
        return age>=delay and (score<.4 if k<=5 else score<.3 if k<=15 else score<=.5)
    fall=1-gain/peak
    return dict(basis=gain<=.85,trail=fall>=.15-1e-12,atr=fall>=max(.08,2*r.vol63/sqrt(12)),
        profit=peak>=1.25 and fall>=.10-1e-12,harvest=gain>=1.50,ma=r.ma200<0,cross=r.cross<0,
        lag=r.rel63<-.10,sector=r.ind21<-.08,rank=r.x_mom<.5,shock=r.vol21>2*r.vol126,
        failed=age>=3 and gain<1,sales=r.f_sales_yoy<0,earn=r.f_earnings_yoy<0,
        decel=r.f_sales_accel<0 and r.f_earnings_accel<0,
        leverage=r.x_f_leverage>.8 and r.x_f_roa<.4,cash=r.f_cashflow_assets<0,
        expensive=r.x_v_earnings_float<.2 and r.ret63<0,tone=r.x_n_tone<.1 and r.ret21<0,
        vote=sum((r.ma200<0,r.rel63<0,r.f_sales_yoy<0))>=2)[code]


def weights(code,targets,size,exposure):
    if not targets or not exposure:return []
    raw=[]
    by_sector=Counter()
    for i,r in enumerate(targets):
        v=dict(equal=1.,vol=1/max(.10,r.vol126),down=1/max(.07,r.downvol),
            beta=1/max(.5,abs(r.beta)),conviction=size-i,industry=1.,
            profit=.25+r.x_f_roa,value=.25+r.x_v_book_float,consistency=.25+r.x_worst,
            cashflow=.25+r.x_f_cashflow_assets,risk=1.,parity=1/max(.1,r.vol126))[code]
        raw.append(v)
        by_sector[r.sector]+=v
    if code in ('industry','parity'):
        raw=[w/by_sector[r.sector] for w,r in zip(raw,targets)]
    if code=='risk':exposure*=min(1.,.30/max(.01,sum(r.vol126 for r in targets)/len(targets)))
    factor=exposure*len(targets)/size/sum(raw)
    return [(r,w*factor) for r,w in zip(targets,raw)]


def orders(months,px,signal,freq,method,exit,weight,size,regime,limit):
    step=12//freq
    previous={}
    reason={r['spec']['exit']:r['title'] for r in rules[:20]}
    result=[]
    for i in range(0,len(months),step):
        m=months[i]
        j=i%12//step
        budget=size+(20-size)*j//(freq-1) if j else size
        if not j:
            seen,symbols,ban,initial,used,tickers=set(),set(),set(),set(),set(),set()
            cost={}
        if signal not in m.ranking:
            m.ranking[signal]=sorted(m.rows,key=lambda r:-getattr(r,signal))
        rank=m.ranking[signal]
        explanations={}
        if j and exit!='none':
            for key,(start,symbol,peak,index) in list(cost.items()):
                current=m.byid.get(key)
                if current is None:continue
                basis=px.at[start,symbol]
                if not isfinite(basis):continue
                assert start<m.day
                gain=px.at[m.day,current.ticker]/basis
                peak=max(peak,gain)
                cost[key]=(start,symbol,peak,index)
                if trigger(exit,current,gain,peak,i-index):
                    ban.add(key)
                    explanations[key]=reason.get(exit,exit.upper()+' forecast threshold')


        queue=rank
        if j and method=='hold':
            queue=[r for r in rank if r.security in initial]
        if j and method=='replace':
            queue=[r for r in rank if r.security in previous]+rank
        chosen=[]
        sectors=Counter()
        issuers=set()
        for r in queue:
            key=r.security
            if key in ban or r.issuer in issuers or sectors[r.sector]>=limit:continue
            if key not in seen and len(seen)>=budget:continue
            if r.ticker not in symbols and len(symbols)>=budget:continue
            chosen.append(r)
            issuers.add(r.issuer)
            sectors[r.sector]+=1
            seen.add(key)
            symbols.add(r.ticker)
            if len(chosen)==size:break
        if not j:initial=seen.copy()
        targets=weights(weight,chosen,size,risk(regime,m.rows[0]))
        live={r.security:r.ticker for r,w in targets}
        assert len(live)==len(targets)<=size and max(len(seen),len(symbols))<=budget<=20
        assert all(isfinite(w) and w>0 for r,w in targets) and sum(w for r,w in targets)<=1+1e-10
        used.update(live)
        tickers.update(live.values())
        cost={k:cost.get(k,(m.entry,t,1.,i)) for k,t in live.items()}
        exits=[]
        for key,symbol in previous.items():
            if key in live:continue
            label=('Annual reselection' if not j else 'No longer eligible' if key not in m.byid
                   else 'Market exposure cut' if not targets and chosen else 'Rank or portfolio limit')
            exits.append(dict(ticker=symbol,reason=explanations.get(key,label)))
        previous=live
        end=months[i+step].entry if i+step<len(months) else '2025-12-31'
        result.append(Item(year=2011+i//12,signal=m.day,entry=m.entry,end=end,exits=exits,
            used=max(len(used),len(tickers)),reserved=max(len(seen),len(symbols)),budget=budget,targets=targets))
    return result


def fingerprint(schedule):
    items=[(o.entry,sorted((r.security,r.ticker,round(w,10)) for r,w in o.targets)) for o in schedule]
    return sha256(json.dumps(items).encode()).hexdigest()


def preflight(px):
    months=candidates()
    scenarios={**controls,**{str(r['id']):r['spec'] for r in rules}}
    schedules={key:orders(months,px,**s) for key,s in scenarios.items()}
    prints={key:fingerprint(o) for key,o in schedules.items()}
    unique={}
    for key,stamp in prints.items():
        if stamp in unique:raise ValueError(f'Duplicate order set {key} and {unique[stamp]}')
        unique[stamp]=key
    return schedules,prints

