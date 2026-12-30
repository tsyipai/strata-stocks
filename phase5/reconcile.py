"""Addendum. Replay additional verified terminal values without inventing daily bars."""
from collections import Counter
import pandas as pd
from .engine import market
from .plan import BASE
from .run import read
from phase4.quality.audit_extra import amounts
from .stress_check import close, EXCLUDED

def replay(tape,item,extra,omit,rate):
    value=10000.
    carry={}
    flags=hits=0
    for r in item['output']['reviews']:
        pay={}
        w={}
        for p in r['picks']:
            k=p['security']
            if not p['weight'] or omit and p['issuer'] in EXCLUDED:continue
            w[k]=p['weight']
            t=p['ticker']
            a,b=r['entry'],r['end']
            orig=tape.value(t,k,a,b)
            pay[k]=(p['gross'],p['successor'],orig.cash if p['successor'] else 1+p['gross'],p['unresolved'])
            if (t,a,b) in extra:
                ret=extra[t,a,b]
                assert p['unresolved']
                pay[k]=(ret,'SEC:0000783325:COMMON',(18.58+.21702)/71.91,False) if t=='TEG' else (ret,k,0.,False)
                hits+=1
            elif p['unresolved']:flags+=1
        value,carry,*_=close(value,carry,w,pay,rate,False)
        if not extra and not omit:assert abs(value-r['closing'])<1e-6,(item['id'],r['entry'],value,r['closing'])
    return (value/10000)**(1/15)-1,hits,flags

def main():
    extra={(t,a,b):float(ret) for t,a,b,ret in amounts()}
    tape=market()
    out=[]
    for t in pd.read_csv(BASE/'summary.csv').itertuples():
        if not t.unresolved:continue
        item=read(BASE/'runs'/f'trial-{t.id:03}.json')
        original,_,_=replay(tape,item,{},False,.001)
        net,n,left=replay(tape,item,extra,False,.001)
        joint,_,_=replay(tape,item,extra,True,.005)
        assert abs(original-t.cagr)<1e-12
        out.append(dict(id=t.id,verified=n,remaining=left,locked=original,updated=net,
                        change=net-original,combined=t.omitStress,combinedUpdated=joint))
    d=pd.DataFrame(out)
    assert all(d.verified+d.remaining==pd.read_csv(BASE/'summary.csv').set_index('id').loc[d.id,'unresolved'].to_numpy()) if len(d) else True
    d.to_csv(BASE/'reconciliation.csv',index=False)
    print(d.to_string(index=False))

if __name__=='__main__':main()
