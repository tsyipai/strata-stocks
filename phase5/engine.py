"""Selection and monthly state. Price outcomes never enter the order panel."""
import json
import numpy as np
import pandas as pd
from phase4.engine import schedule, periods, market, fingerprint
from .plan import BASE,ROOT,rules,controls,EARN,ADJUST,DISCLOSURES,STATES

KEYS=['date','ticker']

def frame():
    x=pd.read_parquet(ROOT/'phase2/inputs.parquet')
    d=x.loc[x.date>='2010-12',~x.columns.str.startswith('y_')].copy()
    for source in ['insiders/panel.parquet','models/scores.parquet']:
        other=pd.read_parquet(BASE/source)
        assert len(other)==len(d)
        d=d.merge(other,on=KEYS,validate='1:1')
    d=d.sort_values(KEYS).reset_index(drop=True)
    cols=[f'm{i:02}' for i in range(1,41)]
    assert len(d)==88090 and d.date.nunique()==180 and np.isfinite(d[cols]).all().all()
    assert d[cols].min().min()>=0 and d[cols].max().max()<=1
    assert not any(c.startswith('y_') for c in d)
    for col in ['filing_date','classification_date','news_date']:
        delta=pd.to_datetime(d.date)-pd.to_datetime(d[col])
        assert delta.dt.days.dropna().ge(2).all()
    return signals(d)

def signals(d):
    mom=d.x_mom
    sig={'momentum':mom}
    z=d.filter(regex='^x_')-.5
    metrics=dict(growth=z.x_f_earnings_yoy,accel=z.x_f_earnings_accel,cash=z.x_f_cashflow_assets,
                 margin=z.x_f_operating_margin,quality=-z.x_f_accruals)
    assert metrics.keys()==EARN.keys()
    for k,metric in metrics.items():
        base=.65*mom+.35*metric
        sig['fund_'+k]=base
        for name in DISCLOSURES:
            v=(d.i_net30-d.i_net180)/2 if name=='change' else d['i_'+name]
            sig['ins_'+k+'_'+name]=base+.15*v

    # Missing snapshots remove both the base adjustment and the text term.
    covered=d.n_tone.notna()
    tone=z.x_n_tone
    prior=d.groupby('security',sort=False)
    lag=(pd.to_datetime(d.date)-pd.to_datetime(prior.date.shift())).dt.days
    adjacent=lag.between(20,40)
    old=prior.n_tone.shift().where(adjacent)
    diff=(d.n_tone-old).groupby(d.date).rank(pct=True)-.5
    peers=d.n_tone.groupby([d.date,d.sector]).rank(pct=True)-.5
    count=d.n_log_clusters.fillna(0).clip(0,5)
    age=(pd.to_datetime(d.date)-pd.to_datetime(d.news_date)).dt.days
    prev=tone.where(covered).groupby(d.security).shift().where(adjacent)
    tones=[tone,peers,diff,tone*count/(1+count),((tone+prev)/2).where(tone*prev>0),
           tone*2**(-age/10),tone.where(tone*(mom-.5)>0),-tone]
    adjustments=dict(signal21=z.x_ret21,profits=metrics['growth'],conservative=metrics['quality'],
                     stable=-z.x_vol63,industry=z.x_ind21)
    assert adjustments.keys()==ADJUST.keys()
    for k,adjust in adjustments.items():
        base=mom+.18*adjust.where(covered,0.)
        sig['covered_'+k]=base
        for j,tilt in enumerate(tones):sig[f'news_{k}_{j}']=base+.26*tilt.where(covered).fillna(0.)
    for i in range(1,11):
        code=f'm{i:02}'
        sig['entry_'+code]=(mom+d[code])/2

    fund=.12*(metrics['growth']+metrics['cash'])
    news=.16*tone.where(covered,0.)
    inside=.08*d.i_net90
    tilt=fund+news+inside
    sig.update(combined=mom+tilt,noFund=mom+news+inside,noNews=mom+fund+inside,
               noFilings=mom+fund+news,shrink=mom+.5*tilt,
               lagged=mom+tilt.groupby(d.security).shift().where(adjacent).fillna(0))
    assert all(np.isfinite(s).all() for s in sig.values())
    return pd.concat([d,pd.DataFrame(sig)],axis=1)

def economic(months):
    for i,m in enumerate(months):
        r=m.rows[0]
        flags=dict(curve=r.x_spread<0,slump=r.x_production<0,
                   jobs=i>=3 and r.x_unemployment-months[i-3].rows[0].x_unemployment>=.3-1e-10,
                   squeeze=r.x_cpi>.03 and r.x_payroll<.012,disinflation=r.x_cpi<.02)
        assert flags.keys()==STATES.keys()
        m.scales.update({k:.5 if v else 1. for k,v in flags.items()})
    return months
def preflight(tape):
    months=economic(periods(frame(),tape))
    designs={**controls,**{str(t['id']):t['spec'] for t in rules}}
    paths={k:schedule(s,months) for k,s in designs.items()}
    hashes={k:fingerprint(v) for k,v in paths.items()}
    prior={h:p+' '+i for p in ['phase2','phase3','phase4'] for i,h in json.loads((ROOT/p/'plan.json').read_text())['orderHashes'].items()}
    unique={}
    errors=[]
    for k,v in hashes.items():
        if v in unique or k.isdigit() and v in prior:errors.append((k,unique.get(v,prior.get(v))))
        unique[v]=k
    if errors:raise ValueError(f'Duplicate order streams {errors}')
    return paths,hashes

if __name__=='__main__':print('Distinct portfolios:',len(preflight(market())[1]))
