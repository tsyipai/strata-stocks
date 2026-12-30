"""Fit annual downside classifiers and recalibrate only earlier walk-forward forecasts."""
from pathlib import Path
import warnings

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit
from sklearn.exceptions import ConvergenceWarning
from threadpoolctl import threadpool_limits

from phase5 import ml
from observatory.parse import valid

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
KEYS = ['date','ticker']
BASE = ['control','regime']
CAL = {'calibration':'control','both':'regime','conditional':'control'}
MODELS = BASE + list(CAL)
MONTHS = 60
PRIOR = 12

def history():
    z = ml.clean(ml.data())
    m = pd.read_csv(HERE/'market.csv')
    valid((m['asof']<m.date).all() and m.date.tolist()==z.date.unique().tolist(),'Market clock')
    z = z.merge(m[['date','asof','stress','vol21']].rename(columns={'vol21':'spy_vol'}),
                on='date',how='left',validate='many_to_one')
    valid(z.stress.isin([0,1]).all() and z.spy_vol.gt(0).all(),'Invalid market state')
    z['year'] = z.date.str[:4].astype(int)+z.date.str[5:7].eq('12').astype(int)
    return z

def clock(t,cut):
    stamps = ['date','entry','y_end1','y_known1','y_end3','y_known3']
    valid(t[stamps].notna().all().all() and t[stamps].max().max()<cut,'Label timing')
    return dict(cutoff=cut,first=t.date.min(),last=t.date.max(),months=t.date.nunique(),
                rows=len(t),latestEnd=max(t.y_end1.max(),t.y_end3.max()),
                latestKnown=max(t.y_known1.max(),t.y_known3.max()))

def annual(z):
    base = ml.predictors(z)[0]['base']
    # Percentile beta exposure is interacted with the binary broad-market state.
    x = np.column_stack((base,z.stress,z.stress*(z.x_beta-.5)))
    out = []
    audit = []
    for year in range(2011,2026):
        test = z.year.eq(year)
        cut = z.loc[test,'date'].iloc[0]
        train,n = ml.prior.cohort(z,(1,3),cut)
        t = z[train]
        valid(6<=n<=108 and not (train&test).any() and cut[5:7]=='12','Unexpected annual cohort')
        audit.append(dict(year=year,**clock(t,cut)))
        w = 1/t.groupby('date').date.transform('size').to_numpy()
        y = ml.response(5,t)
        frame = z.loc[test,KEYS].copy()
        for name,features in zip(BASE,[base,x],strict=True):
            frame[name] = 1-ml.lib.linear(features[train],y,features[test],w/w.mean(),True)
        out.append(frame)
    preds = pd.concat(out,ignore_index=True)
    ref = pd.read_parquet(ROOT/'phase5/models/predictions.parquet',columns=KEYS+['m26'])
    valid(preds[KEYS].equals(ref[KEYS]) and np.allclose(preds.control,1-ref.m26,atol=1e-10,rtol=0),
          'Archived forecast mismatch')
    return preds,pd.DataFrame(audit)

def design(frame,name):
    p = frame[CAL[name]].to_numpy(float)
    valid(((p>0)&(p<1)).all(),'Invalid input probability')
    cols = [np.ones(len(frame)),logit(p)]
    if name=='conditional':
        cols.extend([frame.stress,np.clip(np.log(frame.spy_vol/.15),-1,1)])
    return np.column_stack(cols)

def platt(x,y,w,months):
    """Constrained logistic calibration with prior soft labels equal to input risks."""
    valid(48<=months<=MONTHS and np.isclose(w.sum(),months),'Calibration window')
    valid(np.isfinite(x).all() and np.isin(y,[0.,1.]).all() and (w>0).all(),'Invalid observations')
    prior = PRIOR/months
    y_weighted = w*(y+prior*expit(x[:,1]))
    weight = w*(1+prior)
    def objective(coef):
        eta = x@coef
        penalty = .5*np.dot(coef[2:],coef[2:])
        cost = weight@np.logaddexp(0,eta)-y_weighted@eta+penalty
        grad = x.T@(weight*expit(eta)-y_weighted)
        grad[2:] += coef[2:]
        return cost,grad
    init = np.zeros(x.shape[1])
    init[1] = 1.
    bounds = [(None,None)]*len(init)
    bounds[1] = (.05,None)
    result = minimize(objective,init,method='L-BFGS-B',jac=True,bounds=bounds,
                      options={'ftol':1e-12,'gtol':1e-8,'maxiter':250})
    valid(result.success and np.isfinite(result.x).all(),str(result.message))
    return result.x

def earlier(d,cut):
    mask = ml.prior.eligible(d,(1,3),cut)
    dates = d.loc[mask,'date'].unique()[-MONTHS:]
    t = d[mask & d.date.isin(dates)]
    valid(48<=len(dates)<=60 and t.date.max()<cut,'Missing walk-forward history')
    return t

def fit_maps(d,cut):
    t = earlier(d,cut)
    info = clock(t,cut)
    w = 1/t.groupby('date').date.transform('size').to_numpy()
    y = 1-ml.response(5,t)
    coefs,log = {},[]
    for name in CAL:
        b = platt(design(t,name),y,w,info['months'])
        coefs[name] = b
        log.append(dict(model=name,**info,intercept=b[0],slope=b[1],
                        stress=b[2] if len(b)>2 else 0.,vol=b[3] if len(b)>2 else 0.,
                        events=int(y.sum()),trainingRisk=np.average(y,weights=w)))
    return coefs,log

def adjust(d):
    valid(d.date.is_monotonic_increasing and d.date.nunique()==180,'Forecast history order')
    out,clocks = [],[]
    for cut,now in d[d.year>=2016].groupby('date',sort=True):
        coefs,rows = fit_maps(d,cut)
        clocks.extend(rows)
        if cut[5:7]=='12':
            frozen = coefs
        res = now[KEYS+['year','entry','asof','stress','spy_vol']+BASE].copy()
        for name in CAL:
            x = design(now,name)
            res[name] = expit(x@coefs[name])
            res[name+'_annual'] = expit(x@frozen[name])
        out.append(res)
    f = pd.concat(out,ignore_index=True)
    cols = MODELS+[k+'_annual' for k in CAL]
    valid(((f[cols]>0)&(f[cols]<1)).all().all(),'Output outside probability range')
    return f,pd.DataFrame(clocks)

def fit(z):
    with threadpool_limits(limits=1), warnings.catch_warnings():
        warnings.simplefilter('error',ConvergenceWarning)
        preds,folds = annual(z)
        d = z[z.year>=2011].merge(preds,on=KEYS,validate='1:1',how='left')
        f,clocks = adjust(d)
    return preds,folds,f,clocks

def scoreable(z,f):
    """Maturity and forward returns are applied only after forecasts are issued."""
    mature = ml.prior.eligible(z,(1,3),'2026-01-01') & z.year.ge(2016)
    t = z[mature]
    labels = t[KEYS+['y_spy1','y_spy3']].copy()
    labels['event'] = 1-ml.response(5,t)
    labels['decline'] = (labels.y_spy1<=-.05)|(labels.y_spy3<=-.10)
    a = f.merge(labels,on=KEYS,validate='1:1')
    valid(a[KEYS].equals(labels[KEYS].reset_index(drop=True)),'Missing issued forecasts')
    main = a[a.year>=2021].reset_index(drop=True)
    old = pd.read_parquet(ROOT/'alternatives/comparison/forecasts.parquet',
                          columns=KEYS+['year','event','reference'])
    valid(main[KEYS+['year','event']].equals(old[KEYS+['year','event']]) and
          np.allclose(main.control,old.reference,atol=1e-10,rtol=0),'Main cohort changed')
    return a
