"""Assemble trades from lagged rows and historical observations. Returns are evaluated separately."""
from collections import Counter
from functools import lru_cache
from math import isfinite
from types import SimpleNamespace as Row
import numpy as np
import pandas as pd
from phase2.engine import orders as baskets,fingerprint
from phase2.plan import spec as base_spec
from phase2.quality.overlay import apply
from frequency.market import Market
from .plan import BASE,ETFS,controls,rules
from .defensive import load


class Tape(Market):
    def __init__(self):
        super().__init__()
        apply(self)
        self.funds=load()
        assert self.funds.index.equals(self.px.loc['2010':].index)
    @lru_cache(None)
    def value(self,ticker,security,entry,end):
        if ticker not in ETFS:return super().value(ticker,security,entry,end)
        assert security=='ETF:'+ticker
        a=self.funds.loc[entry:end,ticker].values
        assert len(a)==self.calendar.get_loc(end)-self.calendar.get_loc(entry)+1
        return Row(curve=a/a[0],successor=security,cash=0.,unresolved=False,status='observed',missing=0)


def features():
    d=pd.read_parquet(BASE.parent/'phase2/inputs.parquet')
    d=d.loc[d.date>='2010-12',~d.columns.str.startswith('y_')]
    x=pd.read_parquet(BASE/'models/scores.parquet')
    d=d.merge(x,on=['date','ticker'],validate='1:1')
    assert len(d)==88090 and d.filter(regex='^p[0-9]').shape[1]==25
    assert np.isfinite(d.filter(regex='^p[0-9]')).all().all()
    m=d.x_mom
    g,e=d.x_f_sales_yoy,d.x_f_earnings_yoy
    roa,margin,liq=d.x_f_roa,d.x_f_operating_margin,d.x_f_cash_assets
    debt,accr,asset=1-d.x_f_leverage,1-d.x_f_accruals,1-d.x_f_asset_growth
    cash,flow=d.x_v_cashflow_float,d.x_f_cashflow_assets
    ey,sy,book=d.x_v_earnings_float,d.x_v_sales_float,d.x_v_book_float
    d=d.assign(momentum=m,growth=g,growth_mom=(g+m)/2,cashflow=(cash+accr)/2)
    scores=dict(earn=e,margin=margin,roa=roa,debt=debt,cash=liq,accrual=accr,flow=flow,asset=asset,
        cashvalue=cash,earnvalue=ey,salesvalue=sy,accelerate=d.x_f_sales_accel,income=d.x_f_earnings_accel,
        quality=(roa+margin+debt)/3,cheap=(book+ey+sy)/3,growth=(g+e)/2,confirm=np.minimum(roa,flow),
        fundamental=(roa+asset)/2,sector=(g+e)/2,run=(d.x_worst+d.x_positive+cash)/3,
        dip=(1-d.x_ret21+d.x_f_earnings_accel)/2,lowrisk=(1-d.x_vol126+margin)/2,
        fresh=margin,defense=(debt+liq+d.x_worst)/3,tone=(d.x_n_tone+g)/2)
    for k,v in scores.items():
        d['mix_'+k]=((d.x_indmom if k=='sector' else m)+v)/2
    d['mix_fresh']=d.mix_fresh.where(d.f_filing_age<=60,-1)
    for i in [1,2,3,4,5,21,22,23,24,25]:
        k=f'p{i:02}'
        d['buy_'+k]=(m+d[k])/2
    for day,q in d.sort_values(['date','ticker']).groupby('date'):
        rows=list(q.itertuples(index=False))
        yield Row(day=day,entry=q.entry.unique().item(),byid={r.security:r for r in rows},rows=rows,ranking={})


def risk_inputs(months,tape):
    for i,m in enumerate(months):
        prices=tape.px.loc[:m.day].tail(253)
        spy=prices.SPY
        r=m.rows[0]
        short=spy.pct_change().tail(21)
        negative=short.clip(upper=0)
        prev=months[max(i-1,0)].rows[0]
        breadth=r.x_breadth
        downside=np.sqrt((negative**2).mean()*252)
        earnings=[s.f_earnings_yoy>0 for s in m.rows if isfinite(s.f_earnings_yoy)]
        assert earnings
        umin=min(z.rows[0].x_unemployment for z in months[max(i-11,0):i+1])
        stocks=prices[[x.ticker for x in m.rows]].tail(64).pct_change(fill_method=None).iloc[1:]
        correlations=stocks.corrwith(spy.pct_change().tail(63))
        m.risk=dict(none=1.,consensus=.5 if sum((r.x_market<0,r.x_vix>.25,r.x_spydd<=-.1))>=2 else 1.,
            target=min(1.,.15/max(.01,r.x_mvol)),
            short=.5 if spy.iloc[-1]<spy.tail(50).mean() else 1.,
            cross=.4 if spy.tail(50).mean()<spy.tail(200).mean() else 1.,
            medium=.35 if spy.iloc[-1]<spy.iloc[-127] else 1.,
            adaptive=float(np.clip(.75+.5*r.x_market/max(.05,r.x_mvol),.15,1)),
            tail=.5 if short.min()<-.03 else 1.,asymmetric=min(1.,.10/max(.01,downside)),
            skew=.75 if (negative**2).sum()>.6*(short**2).sum() else 1.,
            fragile=.6 if short.std()*np.sqrt(252)>1.25*r.x_mvol else 1.,
            implied=.5 if r.x_vix-r.x_mvol>.1 else 1.,fear=.5 if r.x_vix>1.30*prev.x_vix else 1.,
            breadth=.5 if breadth<prev.x_breadth-.15 else 1.,
            fragility=.5 if breadth<.5 and r.x_market>0 else 1.,
            sync=.6 if correlations.median()>.60 else 1.,
            diffusion=.5 if np.mean(earnings)<.5 else 1.,
            recession=.5 if r.x_payroll<.01 and r.x_production<0 else 1.,
            unemployment=.5 if r.x_unemployment>=umin+.50 else 1.,
            curve=.35 if r.x_spread<0 and r.x_spy63<0 else 1.,
            multi=1-.25*sum((breadth<.45,r.x_mvol>.2,r.x_production<0)),
            risk=.2 if short.min()<-.02 and breadth<.4 else 1.,
            rebound=.30 if r.x_market<0 and short.add(1).prod()<=1 else 1.)
        funds=tape.funds.loc[:m.day]
        m.shelter={k:[k] for k in ETFS}
        m.shelter.update(none=[],barbell=['BIL','TLT'],split=['IEF','GLD'],diversify=ETFS,
            trend=[(funds.iloc[-1]/funds.iloc[-64]).idxmax()],
            conservative=[(funds.iloc[-1]/funds.iloc[-127]).drop('GLD').idxmax()])


def fraction(code,r,age,gain,peak,prev,latched,falling=False):
    if not age or code=='none':return 1.
    if code.startswith('p') and code[1:].isdigit():return .5 if getattr(r,code)<.25 else 1.
    draw=1-gain/peak
    vol=max(.04,r.vol63/np.sqrt(12))
    stage=lambda loss:0. if loss>=.20 else .5 if loss>=.10 else 1.
    below=lambda test:0. if test else 1.
    trim=lambda test:.5 if test else 1.
    if code=='whipsaw':
        if r.ma200<-.05:latched.add(r.security)
        if r.ma200>.03:latched.discard(r.security)
        return below(r.security in latched)
    if code=='slow':
        if prev and r.ret21>0 and prev.ret21>0:latched.discard(r.security)
        elif gain<.85:latched.add(r.security)
        return below(r.security in latched)
    return dict(loss=stage(1-gain),trail=stage(draw),lock=trim(peak>=1.25 and draw>.10),
        bank=1/3 if gain>1.8 else 2/3 if gain>1.4 else 1.,
        giveback=below(peak>1.20 and gain<1+(peak-1)/2),scaled=stage(.1*draw/vol),
        recover=trim(draw>=.15 and r.ret21<=0),confirm=below(prev and prev.ma200<0 and r.ma200<0),
        lower=trim(falling and r.ma100<0),
        broken=below(r.ma200<0 and r.ind21<0),mean=trim(r.ma50>vol),
        decay=.25 if r.x_mom<.5 else .75 if r.x_mom<2/3 else 1.,
        peer=trim(r.ind21<0 and r.indmom<0),persistent=below(prev and prev.rel63<-.05 and r.rel63<-.05),
        cliff=below(r.ret63<0 and r.f_earnings_yoy<0 and r.f_sales_accel<0),
        weak=trim(r.x_f_roa<.33 and r.indmom<0),expansion=trim(r.x_f_asset_growth>.75 and r.x_f_cashflow_assets<.4),
        accrual=trim(r.x_f_accruals>.8 and r.ma100<0),fcf=trim(r.v_earnings_float>0 and r.x_f_cashflow_assets<.25),
        cluster=trim(r.vol21>1.5*r.vol126 and r.ret21<0),market=below(r.x_market<0 and r.rel63<0),
        beta=trim(r.beta>1.2 and r.x_spydd<-.05),season=below(age>=6 and gain<=1 and r.rel63<0),
        early=trim(age<=3 and gain<1 and r.rel63<0),late=below(age>=6 and gain>1 and peak-gain>.1),
        vote=below(sum((r.ma200<0,r.rel63<0,r.f_earnings_yoy<0,r.x_v_cashflow_float<.3))>=3),
        elastic=max(.25,1-2*draw),volume=min(1.,r.vol126/max(.01,r.vol21)))[code]


def normalize(w):
    assert np.isfinite(w).all() and w.min()>=0 and w.sum()>0
    return w/w.sum()


def proportions(code,rows,ranks,m,tape,age):
    n=len(rows)
    if not n:return []
    if code=='equal':return np.ones(n)/12
    x=np.array([ranks.get(r.security,1) for r in rows],float)
    get=lambda k:np.array([getattr(r,k) for r in rows],float)
    if code.startswith('p') and code[1:].isdigit():return normalize(.25+get(code))*n/12
    if code in ('cov','diversity','minvar','budget','guard'):
        px=tape.px.loc[:m.day,[r.ticker for r in rows]].tail(127)
        raw=px.pct_change(fill_method=None).iloc[1:]
        c=raw.cov().to_numpy()*252
        c=.8*c+.2*np.diag(np.diag(c))+1e-7*np.eye(n)
        if code=='guard':return np.ones(n)/12*min(1.,.16/max(.01,np.sqrt(c.mean())))
        if code=='cov':w=1/np.maximum(.005,c.mean(axis=0))
        if code=='diversity':w=np.maximum(.05,1-raw.corr().fillna(0.).to_numpy().mean(axis=1))
        if code=='minvar':
            w=np.ones(n)/n
            step=.5/np.linalg.eigvalsh(c)[-1]
            for _ in range(100):
                candidate=w-step*c@w
                z=np.sort(candidate)[::-1]
                threshold=((z.cumsum()-1)/np.arange(1,n+1)).max()
                w=np.maximum(0.,candidate-threshold)
        if code=='budget':
            w=np.ones(n)
            for _ in range(48):
                for i in range(n):
                    b=c[i]@w-c[i,i]*w[i]
                    w[i]=(-b+np.sqrt(b*b+4*c[i,i]/n))/(2*c[i,i])
        return normalize(w)*n/12
    if code=='industry':
        totals=Counter()
        for r,v in zip(rows,x):totals[r.sector]+=v
        return normalize(np.array([v/totals[r.sector] for r,v in zip(rows,x)]))*n/12
    if code=='capped':
        w=normalize(x)*n/12
        for _ in range(n):
            spare=(w-.12).clip(0).sum()
            if not spare:break
            mask=w<.12
            w=w.clip(max=.12)
            w[mask]+=spare*normalize(w[mask])
        return w
    if code=='deflate':return ((1-age/12)*normalize(x)+age/12/n)*n/12
    w=dict(rank=x,rescore=np.arange(n,0,-1),smooth=np.sqrt(x),
        rankvol=x/np.maximum(.1,get('vol126')),downrank=x/np.maximum(.07,get('downvol')),
        safety=(.25+get('x_f_roa'))/np.maximum(.07,get('downvol')),speed=.25+get('x_ret5'),
        reversal=1.25-get('x_ret5'),fresh=.25+get('x_peak'),
        stability=.25+get('x_positive')+get('x_worst'),cashflow=.25+get('cashflow'),
        quality=x*(.5+get('x_f_roa')+get('x_v_earnings_float')))[code]
    return normalize(w)*n/12


def schedule(spec,months,tape,cache):
    sig,freq,stop=spec['signal'],spec['freq'],spec['exit']
    key=(sig,freq)
    if key not in cache:
        cache[key]=baskets(months,tape.px,**base_spec(signal=sig,freq=freq,method=spec['method']))
    previous={}
    output=[]
    for ix,o in enumerate(cache[key]):
        k=ix*(12//freq)
        m=months[k]
        age=k%12
        assert o.signal==m.day
        rows=[r for r,w in o.targets]
        if not age:
            ranks={r.security:12-i for i,r in enumerate(rows)}
            start={r.security:(m.entry,r.ticker) for r in rows}
            peaks={s:1. for s in ranks}
            seen=set()
            tickers=set()
            latched=set()
        weights=proportions(spec['weight'],rows,ranks,m,tape,age)
        targets=[]
        cuts=[]
        scale=m.risk[spec['regime']]*(1-spec['reserve'])
        for r,w in zip(rows,weights,strict=True):
            s=r.security
            share=1.
            if age and stop!='none':
                day,symbol=start[s]
                assert day<m.day
                basis=tape.px.at[day,symbol]
                gain=tape.px.at[m.day,r.ticker]/basis if isfinite(basis) and symbol==r.ticker else 1.
                peaks[s]=max(peaks[s],gain)
                prev=months[k-1].byid.get(s)
                falling=(stop=='lower' and prev and prev.ticker==r.ticker and
                    tape.px.at[m.day,r.ticker]/(1+r.ma50)<tape.px.at[months[k-1].day,r.ticker]/(1+prev.ma50))
                share=fraction(stop,r,age,gain,peaks[s],prev,latched,falling)
                if share<1:cuts.append(dict(ticker=r.ticker,scale=float(share),reason=stop))
            target=w*share*scale
            if target>1e-10:targets.append((r,float(target)))
        cash=1-sum(w for r,w in targets)
        funds=m.shelter[spec['defense']]
        if cash>1e-9 and funds:
            for t in funds:
                sid='ETF:'+t
                fund=Row(ticker=t,security=sid,issuer=sid,sector=sid,filing_date=None,accession=None,**{sig:0.})
                targets.append((fund,cash/len(funds)))
        live={r.security:r.ticker for r,w in targets}
        seen.update(live)
        tickers.update(live.values())
        used=max(len(seen),len(tickers))
        assert used<=20 and len(live)==len(targets)<=spec['size'] and sum(w for r,w in targets)<=1+1e-9
        assert all(0<w<=1+1e-12 for r,w in targets)
        exits=[]
        for s,t in previous.items():
            if s not in live:
                why='Annual reselection' if not age else 'Rank or portfolio limit'
                if age and s not in m.byid and not s.startswith('ETF:'):why='No longer eligible'
                if age and any(c['ticker']==t and c['scale']==0 for c in cuts):why='Signal exit · '+stop
                exits.append(dict(ticker=t,reason=why))
        output.append(Row(year=o.year,signal=o.signal,entry=o.entry,end=o.end,exits=exits,targets=targets,
            used=used,reserved=max(o.reserved,used),budget=20 if funds else o.budget,cuts=cuts,scale=scale))
        previous=live
    return output


def preflight(tape):
    months=list(features())
    risk_inputs(months,tape)
    cache={}
    paths={name:schedule(s,months,tape,cache) for name,s in controls.items()}
    paths.update({str(t['id']):schedule(t['spec'],months,tape,cache) for t in rules})
    hashes={k:fingerprint(o) for k,o in paths.items()}
    import json
    past=json.loads((BASE.parent/'phase2/plan.json').read_text())['orderHashes']
    prior={v:'phase2 '+k for k,v in past.items()}
    unique={}
    for k,v in hashes.items():
        if v in unique or k.isdigit() and v in prior:
            raise ValueError(f'Duplicate plan {k} and {unique.get(v,prior.get(v))}')
        unique[v]=k
    return paths,hashes


if __name__=='__main__':
    tape=Tape()
    print('Distinct decisions',len(preflight(tape)[0]))

