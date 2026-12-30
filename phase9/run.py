"""Run selection before the final historical test. No portfolio writes or network calls."""
import argparse
import json
import hashlib

import numpy as np
import pandas as pd

from .policies import HERE, read_panel, registry, train
from .sim import simulate, screen, measures, metrics
from .inference import compare, CONTROLS

OUT = HERE/'results'


def digest(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def load():
    files=json.loads((HERE/'inputs.json').read_text())
    for name,h in files.items():
        if digest(HERE/name)!=h:
            raise ValueError('Changed input '+name)
    OUT.mkdir(exist_ok=True)
    reference=pd.read_csv(HERE/'data/controls.csv',parse_dates=['date'],index_col='date')
    labels=pd.read_parquet(HERE/'prices/outcomes.parquet')
    return read_panel(),registry(),labels,reference


def select(panel,rules,labels,ref):
    sample,_,_=train(panel,labels,2020)
    daily,costly,_,_=simulate(sample,rules,labels,ref,range(2015,2021))
    stage1,short=screen(daily.loc[:'2017'],costly.loc[:'2017'],ref,list(rules.index),5)
    stage2,locked=screen(daily.loc['2018':],costly.loc['2018':],ref,short,1)
    return stage1,stage2,dict(short=short,locked=locked,through=2020,
        design=digest(HERE/'DESIGN.md'),inputs=digest(HERE/'inputs.json'))


def freeze():
    first,last,choice=select(*load())
    frozen=OUT/'locked.json'
    if frozen.exists() and json.loads(frozen.read_text())!=choice:
        raise ValueError('Choices changed. Preserve the original lock.')
    frozen.write_text(json.dumps(choice,indent=2)+'\n')
    first.to_csv(OUT/'development.csv')
    last.to_csv(OUT/'validation.csv')
    print(choice['locked'])


def assess():
    choice=json.loads((OUT/'locked.json').read_text())
    panel,rules,labels,ref=load()
    if choice!=select(panel,rules,labels,ref)[-1]:
        raise ValueError('Failed pre-2021 replay')
    locked=choice['locked']
    sample,folds,forecasts=train(panel,labels,2025)
    folds.to_csv(OUT/'folds.csv',index=False)
    forecasts.to_csv(OUT/'forecasts.csv',index=False)
    sample.to_parquet(OUT/'scored.parquet',index=False)
    base,stress,annual,picks=simulate(sample,rules,labels,ref,range(2015,2026))
    ids=list(rules.index)
    main=base.loc['2021':]
    comp=ref.loc[main.index,list(CONTROLS)]
    bench=measures(comp,ref.RF)
    bench['y2022']=(1+comp.loc['2022']).prod()-1
    bench.to_csv(OUT/'controls.csv')
    evidence=compare(main.join(comp),ids)
    evidence.to_csv(OUT/'inference.csv',index=False)
    rules['origin']=''
    rules['partition']='main'
    transfers=[]
    for k in range(4):
        group=panel.loc[panel.bucket==k]
        if set(sample.issuer_id)&set(group.issuer_id):
            raise ValueError('Overlapping issuer groups')
        policies=rules.loc[[i for i in locked if i[0]!='M']].copy()
        policies['origin']=policies.index
        policies['partition']='reserve '+str(k)
        policies.index=pd.Index(['T%03d'%(k*5+i+1) for i in range(5)],name='id')
        policies['family']='T'
        transfers.append(policies)
        b,s,a,p=simulate(group,policies,labels,ref,range(2021,2026))
        base,stress=base.join(b),stress.join(s)
        annual,picks=pd.concat([annual,a]),pd.concat([picks,p])
    all_rules=pd.concat([rules,*transfers])
    if len(all_rules)!=250 or picks.groupby(['year','id']).size().max()>20 or picks.duplicated(['year','id','issuer']).any():
        raise ValueError('Invalid annual holdings')
    test=base.loc['2021':]
    score=metrics(test,stress.loc['2021':],ref)
    score['y2022']=(1+test.loc['2022']).prod()-1
    score['finalist']=score.index.isin(locked)
    score['beats_spy']=score.cagr>bench.at['SPY','cagr']
    table=all_rules.join(score)
    table.to_csv(HERE/'Trials.csv')
    decision=table.loc[locked,['target','cagr','max_dd','sharpe','stress_cagr','y2022']].copy()
    wins=table[table.family=='T'].groupby('origin').beats_spy.sum()
    decision['transfer_wins']=wins.reindex(locked).astype('Int64')
    decision['above_controls']=decision.cagr>bench.cagr.max()
    decision['stress_above_spy']=decision.stress_cagr>bench.at['SPY','cagr']
    decision['supported']=evidence.groupby('id').support.all()
    decision['advance']=(decision.target & decision.above_controls & decision.stress_above_spy &
                         decision.supported & decision.transfer_wins.fillna(0).ge(3))
    decision.to_csv(OUT/'assessment.csv')
    annual.to_csv(OUT/'annual.csv',index=False)
    picks.to_parquet(OUT/'picks.parquet',index=False)
    base.join(ref[list(CONTROLS)]).to_parquet(OUT/'daily.parquet')
    stress.to_parquet(OUT/'stress.parquet')
    print(bench.round(4).to_string())
    print(decision.round(4).to_string())


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('step',choices=['freeze','assess'])
    args=ap.parse_args()
    (freeze if args.step=='freeze' else assess)()
