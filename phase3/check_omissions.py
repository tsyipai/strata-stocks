import pandas as pd, numpy as np
from math import fsum
from collections import Counter
from phase3.check import ExtendedTape, INPUT, RUNS, read, budget
tape=ExtendedTape(pd.read_parquet(INPUT).sort_values(['date','ticker']).reset_index(drop=True))
cases=pd.read_csv('phase3/stress/results.csv')
leaders=pd.read_csv('phase3/stress/leaders.csv')
top=leaders.set_index(['account','year']).issuer.to_dict()
deltas=[]
for i,g in cases.groupby('id'):
 record=read(RUNS/f'trial-{i:03}.json')
 for out in g.itertuples():
    wealth=np.full(3,10000.)
    carried=[Counter(),Counter(),Counter()]
    for row in record['output']['reviews']:
        omit=top[f'trial-{i:03}',row['year']]
        live=[p for p in row['picks'] if p['weight']>0 and
              not (p['ticker']=='NVDA' and out.scenario.startswith('without_nvda')) and
              not (p['ticker']=='AMD' and out.scenario=='without_nvda_amd') and
              not (p['issuer']==omit and out.scenario=='without_annual_top')]
        weights={p['security']:p['weight'] for p in live}
        paths=[(p['security'],tape.path(p['ticker'],row['entry'],row['end'])) for p in live]
        for j,rate in enumerate([.001,.005,.001]):
            net,turn,fee=budget(wealth[j],carried[j],weights,rate)
            cash=net*(1-fsum(weights.values()))
            book=Counter()
            for k,(px,sec,ratio,uncertain,_) in paths:
                if j==2 and uncertain:continue
                quantity=net*weights[k]
                cash+=quantity*ratio
                if sec:book[sec]+=quantity*(px[-1]-ratio)
            wealth[j]=cash+fsum(book.values())
            carried[j]=book
    diff=max(abs((wealth/10000.)**(1/15)-1-[out.cagr,out.stressCagr,out.zeroCagr]))
    assert diff<1e-10,(out.id,out.scenario,diff)
    deltas.append(diff)
print('Verified',len(deltas)*3,'annualized returns with independent fee and ETF calculations, max gap',max(deltas))

