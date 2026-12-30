"""Generate orders using dated signals only."""
from collections import Counter
import json
from types import SimpleNamespace as Row
import numpy as np
import pandas as pd
from phase2.engine import fingerprint
from phase3.engine import Tape
from .plan import BASE,ROOT,rules,controls,FILTERS,EXITS,RETURN

def market():
    from .quality.overlay import apply
    tape=Tape()
    apply(tape)
    return tape

def frame():
    x=pd.read_parquet(ROOT/'phase2/inputs.parquet')
    d=x.loc[x.date>='2010-12',~x.columns.str.startswith('y_')].copy()
    pred=pd.read_parquet(BASE/'models/scores.parquet')
    d=d.merge(pred,on=['date','ticker'],validate='1:1').sort_values(['date','ticker']).reset_index(drop=True)
    cols=[f'm{i:02}' for i in range(1,31)]
    assert len(d)==88090 and d.date.nunique()==180 and np.isfinite(d[cols]).all().all()
    assert not any(c.startswith('y_') for c in d)
    return signals(d)

def signals(d):
    m=d.x_mom
    sig={'momentum':m}
    age=lambda c:(pd.to_datetime(d.date)-pd.to_datetime(d[c])).dt.days
    complete=d[['f_sales_yoy','f_earnings_yoy','f_roa','f_cashflow_assets','f_operating_margin']].count(axis=1)
    screens=dict(recent=age('filing_date')<=75,seasoned=age('start_date')>=365,breadth=complete>=5,
                 dated=age('float_date').between(2,400),complete=True)
    for key,field in dict(quality='f_roa',profit='f_earnings_yoy',value='v_cashflow_float',
                          margin='f_operating_margin',sales='f_sales_yoy').items():
        base=.6*m+.4*d['x_'+field]
        sig['raw_'+key]=base
        for name in FILTERS:
            sig['dq_'+key+'_'+name]=base.where(np.isfinite(d[field])&screens[name],-100.)
    for i in range(7,13):
        c=f'm{i:02}'
        sig['entry_'+c]=(d[c]+m)/2
    return event_scores(d,sig)

def event_scores(d,sig):
    # Zero-centered percentile tilts. Missing stories have no effect on the first ten.
    z=d.filter(regex='^x_')-.5
    t=z.x_n_tone
    g=z.x_f_sales_yoy
    e=z.x_f_earnings_yoy
    a=z.x_f_earnings_accel
    rev=z.x_f_sales_accel
    cf=z.x_f_cashflow_assets
    mom=z.x_ret21
    coverage=d.n_log_clusters.fillna(0).clip(0,5)
    f=d.groupby('security',sort=False)
    prev=f.n_tone.shift()
    gap=(pd.to_datetime(d.date)-pd.to_datetime(f.date.shift())).dt.days
    newsAge=(pd.to_datetime(d.date)-pd.to_datetime(d.news_date)).dt.days
    peer=d.n_tone.groupby([d.date,d.sector]).rank(pct=True)-.5
    shifts=(d.n_tone-prev).where(gap.between(20,40)).groupby(d.date).rank(pct=True)-.5
    stories=[t*coverage/(1+coverage),peer,(t+mom)/2,shifts,t.where(newsAge<=14),
             (t+e)/2,(e+coverage/5-.5)/2,t.where(coverage>=1), (t-mom)/2,(t+cf)/2]
    filings=[e.where(d.f_filing_age<=45),(a+z.x_f_operating_margin)/2,(rev+cf)/2,a,
             (e-z.x_f_accruals)/2,(e-g)/2,(g+z.x_f_cash_assets)/2,(e+mom)/2,
             (z.x_f_roa-z.x_f_asset_growth)/2,(rev-z.x_f_leverage)/2]
    for i,v in enumerate(stories+filings,1):
        if i<=10:v=v.where(d.n_tone.notna())
        sig[f'event{i:02}']=d.x_mom+.45*v.fillna(0)
    assert all(np.isfinite(s).all() for s in sig.values())
    return d.assign(**sig)

def sell(reason,r):
    if reason.startswith('m'):return getattr(r,reason)<.20
    if reason=='trend':return r.ma200<-.04
    if reason=='lag':return r.rel63<-.09
    if reason=='break':return r.pull<=-.13
    if reason=='shock':return r.ret21<-.06 and r.vol21>1.2*r.vol126
    if reason=='peer':return r.ret21<0 and r.ind21<-.05
    raise ValueError(reason)

def restore(rule,r,previous,elapsed,market21,reason):
    if rule=='none':return False
    if rule=='median':return getattr(r,reason)>.50
    if rule.startswith('m'):return getattr(r,rule)>2/3
    if rule=='fast':return r.ma50>0
    if rule=='dual':return previous is not None and previous.ret21>0 and r.ret21>0
    if rule=='relative':return r.ind21>0 and r.ret21>market21
    if rule=='quiet':return r.ret21>0 and r.vol21<r.vol126
    if rule=='wait':return elapsed>=2 and r.ret5>0
    if rule=='high':return r.pull>=-.03
    raise ValueError(rule)

def allocate(code,rows,ranks,slots):
    n=len(rows)
    if not n:return []
    if code=='equal':return [1/slots]*n
    rank=np.array([ranks[r.security] for r in rows],float)
    col=lambda k:np.array([getattr(r,k) for r in rows])
    if code=='rank':w=rank
    elif code=='blend':w=.5*rank/rank.mean()+.5
    elif code=='tail':w=1/np.maximum(.10,-col('worst'))
    elif code in ('breadth','sectorvol'):
        w=rank if code=='breadth' else 1/np.maximum(.1,col('vol126'))
        sums=Counter()
        for r,a in zip(rows,w):sums[r.sector]+=a
        w=w/[sums[r.sector] for r in rows]
        if code=="breadth":w=.5*w/w.sum()+.5*rank/rank.sum()
    elif code=='residual':
        w=1/np.sqrt(np.maximum(.01,col('vol63')**2-(col('beta')*col('x_mvol'))**2))
    elif code=='bound':
        w=rank/rank.sum()
        for i in range(n):
            spare=np.maximum(0,w-1.25/n).sum()
            if spare<1e-12:break
            small=w<1.25/n
            w=np.minimum(w,1.25/n)
            w[small]+=spare/sum(small)
    elif code.startswith('m'):w=.25+col(code)**(1 if int(code[1:])<=6 else 2)
    else:raise ValueError(code)
    return w/w.sum()*n/slots

def periods(data,tape,full=True):
    out=[]
    for day,g in data.sort_values(['date','ticker']).groupby('date'):
        # A current window only. Every decision predates the next execution.
        spy=tape.px.SPY.loc[:day].tail(253)
        ret=spy.pct_change().tail(21)
        m=Row(day=day,entry=g.entry.unique().item(),rows=list(g.itertuples(index=False)),candidates={},
              market21=spy.iloc[-1]/spy.iloc[-22]-1,scales={'none':1.},funds={},risk={})
        m.byid={r.security:r for r in m.rows}
        assert len(m.byid)==len(m.rows) and day<m.entry and len(spy)==253
        if full:
            r=m.rows[0]
            prev=out[-1].rows[0] if out else r
            m.risk=dict(growth=(r.x_payroll<.012,r.x_production<.005,r.x_spread<0),
                tails=(ret.min()<-.021,r.x_vix>.245,r.x_spydd<-.075),
                trend=(r.x_market<0,m.market21<0,r.x_spy63<0),
                split=(r.x_breadth<.55,r.x_breadth<prev.x_breadth-.08,g.ret63.gt(0).mean()<.5),
                inflation=(r.x_cpi>.03,r.x_spread<.01,r.x_production<.02))
            for name,flags in m.risk.items():
                last=[sum(x.risk[name]) for x in out[-2:]]+[sum(flags)]
                n=last[-1]
                m.scales.update({name+'_'+k:float(v) for k,v in dict(phase=1-n/3,switch=.35 if n>=2 else 1.,
                    gradual=1-np.mean(last)/3,wait=.5 if max(last[-2:])>=2 else 1.,hedge=.7 if n else 1.).items()})
            funds=tape.funds.loc[:day,['BIL','SHY','GLD']]
            gains=funds.iloc[-1]/funds.iloc[-64]-1
            m.funds=dict(cushion={'BIL':.75,'GLD':.25},hedge={'SHY':.75,'GLD':.25},
                pair={'BIL':.5,'IEF':.5},ladder={'BIL':1/3,'SHY':1/3,'IEF':1/3},
                real={'GLD' if r.x_cpi>.03 else 'BIL':1.},safe={gains.idxmax() if gains.max()>0 else 'BIL':1.})
        out.append(m)
    return out

def basket(m,sig,slots,initial):
    key=(sig,slots,tuple(initial) if initial else ())
    if key not in m.candidates:
        sectors=Counter()
        chosen=[]
        issuers=set()
        pool=m.rows if initial is None else [m.byid[s] for s in initial if s in m.byid]
        for r in sorted(pool,key=lambda r:(-getattr(r,sig),r.ticker)):
            if getattr(r,sig)<=-100 or r.issuer in issuers or sectors[r.sector]>=2:continue
            chosen.append(r)
            sectors[r.sector]+=1
            issuers.add(r.issuer)
            if len(chosen)==slots:break
        m.candidates[key]=chosen
    return m.candidates[key]

def schedule(spec,months,last='2025-12-31'):
    sig,slots=spec['signal'],spec['slots']
    reason,reset=spec['exit'],spec['reentry']
    previous={}
    result=[]
    for i,m in enumerate(months):
        age=i%12
        if age==0:
            ranks=None
            paused={}
            seen,symbols=set(),set()
            year=int(m.day[:4])+1
        rows=basket(m,sig,slots,ranks)
        if age==0:
            ranks={r.security:slots-j for j,r in enumerate(rows)}
            assert ranks
        weights=allocate(spec['weight'],rows,ranks,slots)
        scale=m.scales[spec['regime']]*(1-spec['reserve'])
        targets=[]
        cuts=[]
        back=[]
        for r,w in zip(rows,weights,strict=True):
            s=r.security
            if age and reason!='none':
                if sell(reason,r):paused.setdefault(s,i)
                elif s in paused and restore(reset,r,months[i-1].byid.get(s),i-paused[s],m.market21,reason):
                    back.append(dict(ticker=r.ticker,elapsed=i-paused.pop(s),rule=reset))
                if s in paused:
                    cuts.append(dict(ticker=r.ticker,scale=0,reason=reason))
                    continue
            if w*scale>1e-10:targets.append((r,float(w*scale)))
        free=1-sum(w for r,w in targets)
        code=spec['defense']
        if code!='none' and free>1e-10:
            for ticker,part in m.funds.get(code,{code:1.}).items():
                k='ETF:'+ticker
                fund=Row(security=k,issuer=k,sector=k,ticker=ticker,accession=None,filing_date=None,**{sig:0.})
                targets.append((fund,float(free*part)))
        live={r.security:r.ticker for r,w in targets}
        seen.update(live)
        symbols.update(live.values())
        used=max(len(seen),len(symbols))
        assert used<=20 and len(live)==len(targets)<=20 and sum(w for r,w in targets)<=1+1e-10
        assert all(0<w<=1+1e-10 for r,w in targets)
        exits=[]
        for key,t in previous.items():
            if key not in live:
                why=('Annual reselection' if not age else 'Sell · '+reason if key in paused else
                     'Market exposure cut' if not scale else 'No longer eligible' if key not in m.byid else 'Rank or portfolio limit')
                exits.append(dict(ticker=t,reason=why))
        result.append(Row(year=year,signal=m.day,entry=m.entry,end=months[i+1].entry if i+1<len(months) else last,
            used=used,reserved=max(used,len(ranks)),budget=20,targets=targets,exits=exits,cuts=cuts,scale=scale,back=back))
        previous=live
    return result

def preflight(tape):
    months=periods(frame(),tape)
    designs={**controls,**{str(t['id']):t['spec'] for t in rules}}
    paths={k:schedule(s,months) for k,s in designs.items()}
    hashes={k:fingerprint(v) for k,v in paths.items()}
    prior={h:p+' '+i for p in ['phase2','phase3'] for i,h in json.loads((ROOT/p/'plan.json').read_text())['orderHashes'].items()}
    unique={}
    errors=[]
    for k,v in hashes.items():
        if v in unique or k.isdigit() and v in prior:errors.append((k,unique.get(v,prior.get(v))))
        unique[v]=k
    if errors:raise ValueError(f'Duplicate order streams {errors}')
    return paths,hashes

if __name__=='__main__':print('Distinct portfolios:',len(preflight(Tape())[1]))
