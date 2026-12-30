"""Post-test attribution. Hold all stock predictors fixed and toggle the regime features."""
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits
from observatory.run import put
from .models import history,HERE,KEYS,valid,ml
from .run import OUT

def contrasts(z,a):
    x = ml.predictors(z)[0]['base']
    design = np.column_stack((x,z.stress,z.stress*(z.x_beta-.5)))
    records = []
    for year in range(2016,2026):
        cut = z.loc[z.year==year,'date'].min()
        train,n = ml.prior.cohort(z,(1,3),cut)
        t = z[train]
        w = 1/t.groupby('date').date.transform('size').to_numpy()
        truth = ml.response(5,t)
        test = a[a.year==year]
        idx = test[KEYS].merge(z[KEYS].reset_index(),on=KEYS,how='left',validate='1:1')['index']
        off,on = design[idx].copy(),design[idx].copy()
        off[:,-2:] = 0
        on[:,-2] = 1
        on[:,-1] = z.loc[idx,'x_beta']-.5
        pair = 1-ml.lib.linear(design[train],truth,np.vstack([off,on]),w/w.mean(),True)
        p0,p1 = np.split(pair,2)
        valid(np.allclose(np.where(test.stress==1,p1,p0),test.regime,rtol=0,atol=1e-10),'Reconstruction')
        past = t[['date','stress']].assign(event=1-truth).groupby('date').mean()
        for flag in [0,1]:
            history_slice = past[past.stress==flag]
            selected = test.stress.eq(flag)
            current = test[selected]
            # Some years have no flagged decisions. Keep missing results explicit.
            records.append(dict(year=year,stress=flag,trainingMonths=len(history_slice),
                trainingRisk=history_slice.event.mean(),testMonths=current.date.nunique(),
                testRisk=current.groupby('date').event.mean().mean(),testRows=len(current),
                control=current.control.mean(),regime=current.regime.mean(),
                riskIfClear=p0[selected].mean() if selected.any() else np.nan,
                riskIfFlagged=p1[selected].mean() if selected.any() else np.nan))
    return pd.DataFrame(records)

def main():
    a = pd.read_parquet(OUT/'scored.parquet')
    with threadpool_limits(limits=1):
        r = contrasts(history(),a)
    put(HERE/'attribution.csv',r.to_csv(index=False).encode())
    print(r.round(5).to_string(index=False))

if __name__=='__main__':
    main()
