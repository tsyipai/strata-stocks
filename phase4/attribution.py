"""Post-selection test of how much information the tone assignment supplied.

Preserve all dates, coverage, sectors and price ranks. Only reassign observed
tone within industry among companies on the formation date. No new nomination.
"""
import pandas as pd
import numpy as np
from .plan import BASE,ROOT,spec
from .engine import periods,schedule,market
from .run import read,save
from .boundary import extended,candidates,score
from phase2.accounts import evaluate
from phase3.stress import reconstruct
from types import SimpleNamespace as Row

def panel(tape,year):
    if year:
        d=candidates(tape,year)
        d=d.merge(pd.read_csv(ROOT/'lab/data/news.csv.gz'),on=['date','ticker'],validate='1:1')
        d.loc[d.news_date.isna()|(d.news_date<d.start_date),'n_tone']=np.nan
        assert (pd.to_datetime(d.date)-pd.to_datetime(d.news_date)).dt.days.dropna().ge(2).all()
        d['x_ret21']=d.groupby('date').ret21.rank(pct=True)
        d['x_n_tone']=d.groupby('date').n_tone.rank(pct=True).fillna(.5)
    else:
        d=pd.read_parquet(ROOT/'phase2/inputs.parquet')
        d=d.loc[d.date>='2010-12',~d.columns.str.startswith('y_')].copy()
        d['momentum']=d.x_mom
    for k in ['filing_date','accession']:
        if k not in d:d[k]=None
    columns='date entry security ticker sector issuer momentum x_ret21 x_n_tone n_tone filing_date accession'.split()
    months=periods(d[columns],tape,False)
    for m in months:
        m.rows=[Row(**r._asdict()) for r in m.rows]
        m.byid={r.security:r for r in m.rows}
        dct={}
        for r in m.rows:
            if np.isfinite(r.n_tone):dct.setdefault(r.sector,[]).append(r)
        m.groups=list(dct.values())
    return months

def variant(tape,months,year,kind,rng):
    for m in months:
        m.candidates.clear()
        for r in m.rows:r.event03=r.momentum
        for group in m.groups:
            tone=[r.x_n_tone-.5 for r in group]
            if kind=='permutation':rng.shuffle(tone)
            for r,t in zip(group,tone):
                p=r.x_ret21-.5
                if kind=='price':t=0
                if kind=='tone':p=0
                if kind!='control':r.event03+=.45*((t+p)/2)
    cfg=spec(signal='event03')
    if year:
        orders=schedule(cfg,months,'2026-12-24' if year==2026 else '2010-12-31')
        a=score(tape,orders)
        return dict(net=a['net'],drawdown=a['worst'],unresolved=len(a['flags']))
    orders=schedule(cfg,months)
    x=evaluate(tape,orders,cfg)
    if kind in ('full','control'):
        ref=read(BASE/'runs'/('trial-163.json' if kind=='full' else 'control-reset.json'))['output']
        assert np.allclose(ref['nav'],x['nav'],atol=1e-7,rtol=0)
    s=x['summary']
    return dict(net=s['total'],cagr=s['cagr'],drawdown=s['drawdown'],unresolved=s['unresolved'],
                cost=(1+s['stress'])**(1/15)-1,**{str(a['year']):a['net'] for a in x['annual']})


def joint(tape):
    # Also zero out stale holdings under the combined concentration and cost shock.
    t=read(BASE/'runs/trial-163.json')
    orders=reconstruct(t)
    for o in orders:o.targets=[(r,w) for r,w in o.targets if r.ticker not in ('NVDA','AMD')]
    def value(*args):
        p=tape.value(*args)
        if p.unresolved and p.curve is not None:
            a=p.curve.copy()
            a[-1]=0.
            return Row(**{**vars(p),'curve':a,'successor':None,'cash':0.})
        return p
    x=evaluate(Row(value=value,calendar=tape.calendar,px=tape.px),orders,t['spec'])
    return (1+x['summary']['stress'])**(1/15)-1

def main():
    assert read(BASE/'nomination.json')['trial']==163
    rng=np.random.default_rng(404163)
    a=market()
    print('Combined plus write-offs',joint(a),flush=True)
    rows=[]
    b=extended()
    for yr in [2010,2026,0]:
        tape=b if yr else a
        months=panel(tape,yr)
        for n,mode in enumerate(['control','price','tone','full']+([] if yr else ['permutation']*199)):
            rows.append(dict(period=str(yr) if yr else '2011–25',version=mode,iteration=n,**variant(tape,months,yr,mode,rng)))
            if n<4:print(list(rows[-1].items())[:7],flush=True)
    d=pd.DataFrame(rows)
    d.to_csv(BASE/'attribution.csv',index=False)
    p=d.query("version=='permutation'")
    print('Placebos at least as strong',sum(p.cagr>=rows[11]['cagr']-1e-12),len(p),p.cagr.median())
    save(BASE/'sensitivity.json',dict(joint=joint(a),seed=404163,shuffles=len(p),median=p.cagr.median(),
            asStrong=int(sum(p.cagr>=rows[11]['cagr']-1e-12))),True)
if __name__=='__main__':main()
