"""Identical-label forecast comparison, no simulated orders or policy changes."""
import json
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits
from phase5 import ml
from observatory.run import digest,encode,put
from .official import BASE,ROOT,valid
DIR=BASE/'comparison'
DESIGN='f6f62ea72f7eed6e61173ce23de2b900ffe5e5d0965adb9f1bf2c185117df62b'
SEC=['e_filing90','e_earnings90','e_leadership90','e_financing90','e_risk90','e_earnings30']
RISK=['VVIX','SKEW','vix3m_less_vix','10Y','slope10y2y_bp']
SHORT=['finra_ratio']
FEATURES={'Reference':[],'SEC events':SEC,'FINRA volume':SHORT,'Cboe and Treasury':RISK,
          'All three':SEC+SHORT+RISK}

def combined():
    e=pd.read_parquet(BASE/'events/panel.parquet')
    f=pd.read_parquet(BASE/'finra/panel.parquet')
    r=pd.read_csv(BASE/'risk/panel.csv')
    key=ml.KEYS
    valid(all((r[k]<r.date).all() for k in r if k.endswith('_asof')),'Lookahead on risk data')
    valid((f.finra_date<f.date).all(),'FINRA timing')
    valid(e.loc[e.e_available!=1,SEC].isna().all().all(),'Unexpected unverified filing')
    z=ml.clean(ml.data())
    old=z.loc[z.date>='2010-12',key].reset_index(drop=True)
    for d in (e,f):
        valid(d[key].reset_index(drop=True).equals(old),'Changed cohort')
    joined=e.merge(f,on=key,validate='1:1').merge(r,on='date',validate='m:1')
    valid(joined[key].equals(old),'Missing observations')
    return z,joined

def impute(x,train,test):
    # Fit every imputation within the training fold. Preserve original missingness on disk.
    m=np.nanmedian(x[train],axis=0)
    valid(np.isfinite(m).all(),'No usable training observations')
    return tuple(np.where(np.isnan(x[s]),m,x[s]) for s in (train,test))

def compare(z,joined):
    base=ml.predictors(z)[0]['base']
    extra=z[ml.KEYS].merge(joined,on=ml.KEYS,validate='1:1',how='left')
    valid(extra[ml.KEYS].equals(z[ml.KEYS]),'Join changed order')
    extra[SEC]=np.log1p(extra[SEC].astype(float))
    original=pd.read_parquet(BASE.parent/'phase5/models/predictions.parquet',columns=ml.KEYS+['m26'])
    all_rows=[]
    clocks=[]
    for year in range(2021,2026):
        test=z.date.str[:7].between(f'{year-1}-12',f'{year}-11')
        cut=z.loc[test,'date'].iloc[0]
        train,n=ml.prior.cohort(z,(1,3),cut)
        t=z[train]
        known=max(t.y_known1.max(),t.y_known3.max(),t.y_end1.max(),t.y_end3.max())
        valid(n==108 and known<cut and not (train&test).any() and t.date.min()>='2010-12','Invalid training window')
        clocks.append(dict(year=year,cutoff=cut,trainingMonths=n,trainingRows=len(t),first=t.date.min(),latestOutcome=known))
        w=1/t.groupby('date').date.transform('size').to_numpy()
        y=ml.response(5,t)
        outcome=test&ml.prior.eligible(z,(1,3),'2026-01-01')
        res=z.loc[test,ml.KEYS].copy()
        res['year']=year
        for name,fields in FEATURES.items():
            a,b=base[train],base[test]
            if fields:
                part=extra[fields].to_numpy(dtype=float,na_value=np.nan)
                u,v=impute(part,train,test)
                a,b=np.column_stack([a,u]),np.column_stack([b,v])
            res[name]=1-ml.lib.linear(a,y,b,w/w.mean(),True)
            if not fields:
                expected=res.merge(original,on=ml.KEYS,validate='1:1',how='left')
                valid(np.allclose(1-expected.m26,res[name],atol=1e-10,rtol=0),'Reference changed')
        res=res.loc[outcome[test]].copy()
        res['loss_event']=1-ml.response(5,z[outcome])
        valid(res[list(FEATURES)].apply(lambda x:x.between(0,1)).all().all(),'Bad probabilities')
        all_rows.append(res)
    return pd.concat(all_rows,ignore_index=True),clocks

def summary(a):
    result=[]
    for label,group in [('2021–2025',a),*a.groupby('year')]:
        y=group.loss_event
        base=((group.Reference-y)**2).mean()
        for name in FEATURES:
            err=((group[name]-y)**2).mean()
            result.append(dict(period=label,inputs=name,pairs=len(group),months=group.date.nunique(),observed=y.mean(),
                forecast=group[name].mean(),brier=err,relativeReduction=1-err/base,
                meanMonthlyBrier=((group[name]-y)**2).groupby(group.date).mean().mean()))
    return pd.DataFrame(result)

def main():
    valid(digest((BASE/'DESIGN.md').read_bytes())==DESIGN,'Changed comparison')
    files=['enrichment/compare.py','enrichment/DESIGN.md','enrichment/risk/panel.csv','enrichment/events/panel.parquet',
           'enrichment/finra/panel.parquet','phase2/inputs.parquet','phase5/models/predictions.parquet',
           'phase5/insiders/panel.parquet','phase2/ml.py','phase3/ml.py','phase5/ml.py']
    hashes=lambda:{f:digest((ROOT/f).read_bytes()) for f in files}
    lock=hashes()
    z,joined=combined()
    put(DIR/'plan.json',encode(dict(sources=lock,fields=FEATURES)))
    with threadpool_limits(limits=1):a,clocks=compare(z,joined)
    s=summary(a)
    valid(hashes()==lock,'Source changed')
    outputs={'results.csv':s.to_csv(index=False).encode(),'folds.json':encode(clocks),
             'forecasts.parquet':a.to_parquet(index=False,compression='zstd'),
             'research.parquet':joined.to_parquet(index=False,compression='zstd')}
    for name,body in outputs.items():put(DIR/name,body)
    put(DIR/'manifest.json',encode({k:digest(v) for k,v in outputs.items()}))
    print(s.head().to_string(index=False))
if __name__=='__main__':main()
