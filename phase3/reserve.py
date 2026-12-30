"""Exploratory attribution for the highest-Sharpe trial. All original stock weights stay fixed."""
import numpy as np
import pandas as pd
from .stress import read,reconstruct
from .engine import BASE,Tape,ETFS,Row
from phase2.accounts import evaluate


def run():
    tape=Tape()
    winner=int(pd.read_csv(BASE/'summary.csv').set_index('id').sharpe.idxmax())
    assert winner==146
    t=read(BASE/'runs/trial-146.json')
    outputs=[]
    for reserve in ['cash',*ETFS]:
        orders=reconstruct(t)
        for o in orders:
            out=[]
            for r,w in o.targets:
                if r.security.startswith('ETF:'):
                    assert r.ticker=='GLD'
                    if reserve=='cash':continue
                    key='ETF:'+reserve
                    r=Row(**{**vars(r),'ticker':reserve,'sector':key,'security':key,'issuer':key})
                out.append((r,w))
            o.targets=out
        data=evaluate(tape,orders,t['spec'])
        if reserve=='GLD':
            np.testing.assert_allclose(t['output']['nav'],data['nav'],atol=1e-7,rtol=0)
        s=data['summary']
        row=dict(reserve=reserve,cagr=s['cagr'],drawdown=s['drawdown'],sharpe=s['sharpe'],
            recent=s['recent'],stressCagr=(1+s['stress'])**(1/15)-1,
            fees=s['fees'],wins=s['wins'],early=s['early'],middle=s['middle'])
        row.update({str(a['year']):a['net'] for a in data['annual']})
        outputs.append(row)
    df=pd.DataFrame(outputs)
    df.to_csv(BASE/'reserve.csv',index=False)
    print(df.iloc[:,:10].round(4).to_string(index=False))


if __name__=='__main__':run()

