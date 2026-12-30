"""Descriptive diagnostics only. No ranking or parameters from here feed the study."""
from types import SimpleNamespace
import pandas as pd
import numpy as np
from .run import BASE,DEFAULT,ROOT,read,primary,sha,PLAN,SOURCES
from .accounts import evaluate
from .engine import candidates,orders
from .quality.overlay import apply
from frequency.market import Market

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
    reviews=[read(DEFAULT/f'review-{i:03}.json') for i in range(10,101,10)]
    assert len(trials)==100 and len(controls)==15
    return trials,controls,reviews


def return_stats(nav):
    delta=nav[1:]/nav[:-1]-1
    return dict(total=nav[-1]/nav[0]-1,cagr=(nav[-1]/nav[0])**(1/15)-1,
        drawdown=(nav/np.maximum.accumulate(nav)-1).min(),
        sharpe=np.sqrt(252)*np.mean(delta)/np.std(delta,ddof=1))


def summarize(trials,controls,market):
    rows=[]
    annual=[]
    quality=[]
    old=pd.read_csv(ROOT/'study/references.csv').set_index('name').total
    for t in trials:
        s=primary(t)
        ref=primary(controls[t['control']])
        rows.append(dict(id=t['id'],group=t['group'],title=t['title'],control=t['control'],
            **s,stressCagr=(1+s['stress'])**(1/15)-1,zeroCagr=(1+s['zero'])**(1/15)-1,
            deltaCagr=s['cagr']-ref['cagr'],deltaDD=s['drawdown']-ref['drawdown'],
            recentVsStrata=s['recent']-old['blend'],recentVsPrevious=s['recent']-old['previous'],
            randomGroup=t['random'],percentile=t['percentile'],p=t['p'],holm=t['holm'],
            controlP=t['controlP'],controlHolm=t['controlHolm'],
            aspirations=s['cagr']>=.18 and s['sharpe']>1 and s['drawdown']>-.25 and s['wins']/15>.65,
            **t['spec'],hypothesis=t['hypothesis'],conclusion=t['conclusion']))
        for a,b in zip(t['output']['annual'],controls[t['control']]['output']['annual'],strict=True):
            annual.append(dict(id=t['id'],control=b['net'],**a))
        for o in t['output']['reviews']:
            for p in o['picks']:
                if p['unresolved'] or not p['weight']:
                    quality.append(dict(id=t['id'],entry=o['entry'],end=o['end'],**p))
    for name,items in [('summary',rows),('annual',annual),('flags',quality)]:
        pd.DataFrame(items).to_csv(BASE/(name+'.csv'),index=False)
    refs=[dict(control=k,**primary(t)) for k,t in controls.items()]
    px=market.px.loc['2010-12-31':'2025-12-31',['SPY','QQQ']]
    for k in px:
        a=px[k]
        refs.append(dict(control=k,**return_stats(a.values),recent=a.iloc[-1]/a.loc['2020-12-31']-1))
    pd.DataFrame(refs).to_csv(BASE/'controls.csv',index=False)


def coverage():
    panel=pd.read_csv(ROOT/'lab/data/members.csv',usecols=['date','ticker','start_date'])
    bounds=pd.read_csv(ROOT/'lab/data/intervals.csv',keep_default_na=False)
    panel=panel[panel.date.str[:7].between('2010-12','2025-11')]
    panel=panel.merge(bounds,on=['ticker','start_date'],validate='m:1')
    data=pd.read_parquet(BASE/'inputs.parquet')
    data=data[data.date>='2010-12'].copy()
    for h in ('1','3','6','12'):
        data['mature'+h]=data['y_end'+h].notna().astype(int)
        data['known'+h]=data['y_ret'+h].notna().astype(int)
    allrows=panel.merge(data,on=['date','ticker','start_date'],how='left',validate='1:1')
    assert len(data)==allrows.security.count()==88090
    allrows['removedBy2025']=allrows.end_date.between('2011-01-01','2025-12-31')
    # Membership spells are assessed retrospectively here, never in the predictor panel.
    allrows['rows']=1
    for key in ['security','f_sales_yoy','f_roa','v_book_float','n_tone']:
        allrows[key]=allrows[key].notna().astype(int)
    cols=['rows','security','f_sales_yoy','f_roa','v_book_float','n_tone']
    cols+=[c for c in data if c.startswith(('mature','known'))]
    allrows.groupby('removedBy2025')[cols].sum().astype(int).to_csv(BASE/'survival.csv')


def matched_cash(trials,controls,market,months):
    """Keep the reference basket at the trial's target equity level at each review."""
    rows=[]
    for t in trials:
        if t['spec']['exit']=='none' or t['spec']['method']!='hold':continue
        control=controls[t['control']]
        rules=control['spec']
        orders_ref=orders(months,market.px,**rules)
        for o,r in zip(orders_ref,t['output']['reviews'],strict=True):
            assert r['entry']==o.entry
            gross=sum(p['target'] for p in r['picks'])
            assert gross<=sum(w for x,w in o.targets)+1e-8
            o.targets=[(x,gross/len(o.targets)) for x,w in o.targets if gross>0]
        match=evaluate(market,orders_ref,rules)['summary']
        base=primary(t)
        rows.append(dict(id=t['id'],title=t['title'],actual=base['cagr'],reference=primary(control)['cagr'],
            sameRiskBudget=match['cagr'],selectionGap=base['cagr']-match['cagr'],
            actualExposure=base['exposure'],matchedExposure=match['exposure'],drawdown=base['drawdown'],
            matchedDrawdown=match['drawdown'],stress=base['stress'],matchedStress=match['stress']))
    pd.DataFrame(rows).to_csv(BASE/'matched_cash.csv',index=False)


def concentration(trials,controls,market,months):
    """Leave one issuer's slots in cash, without reallocating or looking for a new winner."""
    winner=max(trials,key=lambda t:primary(t)['cagr'])
    assert winner['id']==63 and winner['control']=='annual'
    challenger=orders(months,market.px,**winner['spec'])
    reference=orders(months,market.px,**controls['annual']['spec'])
    rows=[]
    for issuer in sorted({r.issuer for o in challenger for r,w in o.targets}):
        def omit(schedule,spec):
            updated=[SimpleNamespace(**{**vars(o),'targets':[(r,w) for r,w in o.targets if r.issuer!=issuer]})
                     for o in schedule]
            return evaluate(market,updated,spec)['summary']['cagr']
        a,b=omit(challenger,winner['spec']),omit(reference,controls['annual']['spec'])
        removed=[r.ticker for o in challenger for r,w in o.targets if r.issuer==issuer]
        rows.append(dict(issuer=issuer,symbols=' '.join(sorted(set(removed))),years=len(removed),
            rankCagr=a,equalCagr=b,delta=a-b))
    pd.DataFrame(rows).sort_values('rankCagr').to_csv(BASE/'concentration.csv',index=False)


if __name__=='__main__':
    trials,controls,_=records()
    market=apply(Market())
    summarize(trials,controls,market)
    coverage()
    months=candidates()
    matched_cash(trials,controls,market,months)
    concentration(trials,controls,market,months)

