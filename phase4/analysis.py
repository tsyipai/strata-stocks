"""Descriptive diagnostics only. No ranking or parameters from here feed the study."""
from types import SimpleNamespace
import pandas as pd
import numpy as np
from .run import BASE,DEFAULT,ROOT,read,primary,sha,PLAN,SOURCES
from phase2.accounts import evaluate
from phase3.stress import reconstruct,NVDA,AMD
from .run import save
from .engine import market

def records():
    state=read(DEFAULT/'manifest.json')
    assert sha(PLAN)==state['lock']
    plan=read(PLAN)
    assert plan['sources']=={s:sha(BASE/s) for s in SOURCES}
    assert all(sha(DEFAULT/k)==h for k,h in state['files'].items())
    controls={k:read(DEFAULT/f'control-{k}.json') for k in plan['controls']}
    trials=[]
    for tests in read(DEFAULT/'family.json'):
        t=read(DEFAULT/f"trial-{tests['id']:03}.json")
        assert t['id']==tests['id']==len(trials)+1
        trials.append({**t,**tests})
    reviews=[read(DEFAULT/f'review-{i:03}.json') for i in range(10,201,10)]
    assert len(trials)==200 and len(controls)==23
    return trials,controls,reviews


def return_stats(nav):
    delta=nav[1:]/nav[:-1]-1
    return dict(total=nav[-1]/nav[0]-1,cagr=(nav[-1]/nav[0])**(1/15)-1,
        drawdown=(nav/np.maximum.accumulate(nav)-1).min(),
        sharpe=np.sqrt(252)*np.mean(delta)/np.std(delta,ddof=1))


def annualized(total):return (1+total)**(1/15)-1

def exclude(tape,t,spread):
    orders=reconstruct(t)
    for o in orders:
        stocks=[(r,w) for r,w in o.targets if not r.security.startswith('ETF:')]
        kept=sum(w for r,w in stocks if r.issuer not in {NVDA,AMD})
        factor=sum(w for r,w in stocks)/kept if spread and kept else 1.
        o.targets=[(r,w if r.security.startswith('ETF:') else w*factor) for r,w in o.targets if r.issuer not in {NVDA,AMD}]
        assert sum(w for r,w in o.targets)<=1+1e-10
    s=evaluate(tape,orders,t['spec'])['summary']
    return s['cagr'],annualized(s['stress'])

def stocks(o):
    return sorted((p['security'],p['target']) for p in o['picks'] if not p['security'].startswith('ETF:'))

def ranking(rows):
    a=pd.DataFrame(rows)
    a['rank']=0
    ordered=a.sort_values(['worstGap','drawdown','id'],ascending=[False,False,True]).index
    a.loc[ordered,'rank']=range(1,len(a)+1)
    first=a.loc[ordered[0]]
    nomination=dict(lock=sha(PLAN),trial=int(first.id),title=first.title,spec=read(PLAN)['trials'][int(first.id)-1]['spec'],
        window='First three complete future calendar years with timely pre-trade archives, per PROTOCOL.md',
        status='Research only. No new accounts or order schedules.')
    save(BASE/'nomination.json',nomination,True)
    a.to_csv(BASE/'summary.csv',index=False)

def summarize(trials,controls,market):
    rows=[]
    annual=[]
    quality=[]
    old=pd.read_csv(ROOT/'study/references.csv').set_index('name').total
    for t in trials:
        s=primary(t)
        ref=primary(controls[t['control']])
        om,om50=exclude(market,t,False)
        spread,spread50=exclude(market,t,True)
        if t['spec']['defense']!='none':
            assert all(stocks(a)==stocks(b) for a,b in zip(t['output']['reviews'],controls[t['control']]['output']['reviews'],strict=True))
        worst=min(s['cagr'],annualized(s['stress']),annualized(s['zero']),om,om50)-annualized(s['spy'])
        weight=np.mean([sum(p['weight'] for p in o['picks'] if not p['security'].startswith('ETF:'))
                        for o in t['output']['reviews']])
        rows.append(dict(id=t['id'],group=t['group'],title=t['title'],control=t['control'],
            **s,stressCagr=(1+s['stress'])**(1/15)-1,zeroCagr=(1+s['zero'])**(1/15)-1,
            deltaCagr=s['cagr']-ref['cagr'],deltaDD=s['drawdown']-ref['drawdown'],
            worstGap=worst,omit=om,omitStress=om50,redistributed=spread,redistributedStress=spread50,
            restores=sum(len(o['back']) for o in t['output']['reviews']),
            recentVsStrata=s['recent']-old['blend'],recentVsPrevious=s['recent']-old['previous'],
            stockWeight=weight,etfWeight=s['exposure']-weight,p=t['p'],holm=t['holm'],
            controlP=t['controlP'],controlHolm=t['controlHolm'],
            aspirations=s['cagr']>=.18 and s['sharpe']>1 and s['drawdown']>-.25 and s['wins']/15>.65 and s['stress']>s['spy'],
            **t['spec'],hypothesis=t['hypothesis'],conclusion=t['conclusion']))
        for a,b in zip(t['output']['annual'],controls[t['control']]['output']['annual'],strict=True):
            annual.append(dict(id=t['id'],control=b['net'],**a))
        for o in t['output']['reviews']:
            for p in o['picks']:
                if p['unresolved'] or not p['weight']:
                    quality.append(dict(id=t['id'],entry=o['entry'],end=o['end'],**p))
    ranking(rows)
    for name,items in [('annual',annual),('flags',quality)]:
        pd.DataFrame(items).to_csv(BASE/(name+'.csv'),index=False)
    refs=[dict(control=k,**primary(t)) for k,t in controls.items()]
    px=market.px.loc['2010-12-31':'2025-12-31',['SPY','QQQ']]
    for k in px:
        a=px[k]
        refs.append(dict(control=k,**return_stats(a.values),recent=a.iloc[-1]/a.loc['2020-12-31']-1))
    pd.DataFrame(refs).to_csv(BASE/'controls.csv',index=False)



def matched(trials,controls,tape):
    """Repeat each monthly trim policy using its target gross exposure on all original eligible slots."""
    records=[]
    for t in trials[55:85]:
        if t['spec']['exit']=='none':continue
        control=controls['reset']
        orders=reconstruct(control)
        assert t['spec']['defense']=='none'
        for o,r in zip(orders,t['output']['reviews'],strict=True):
            assert o.entry==r['entry']
            w=sum(p['target'] for p in r['picks'])
            assert w<=len(o.targets)/12+1e-8
            o.targets=[(stock,w/len(o.targets)) for stock,_ in o.targets if w>0]
        replay=evaluate(tape,orders,control['spec'])['summary']
        s=primary(t)
        assert abs(replay['exposure']-s['exposure'])<1e-9
        records.append(dict(id=t['id'],title=t['title'],exposure=s['exposure'],cagr=s['cagr'],
            matchedCagr=replay['cagr'],selectionGap=s['cagr']-replay['cagr'],drawdown=s['drawdown'],
            matchedDrawdown=replay['drawdown'],matchedCosts=replay['fees'],actualCosts=s['fees']))
    assert len(records)==30
    pd.DataFrame(records).to_csv(BASE/'exposure.csv',index=False)


if __name__=='__main__':
    trials,controls,_=records()
    tape=market()
    summarize(trials,controls,tape)
    matched(trials,controls,tape)

