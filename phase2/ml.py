"""Phase 2 monthly stock forecasts. Run with python -B -m phase2.ml.

Refit only at the December signal. Higher scores always favor holding the stock.
No future outcomes enter a model until both their horizon and availability pass.
"""
from dataclasses import asdict, dataclass
import hashlib
import json
import os
from pathlib import Path
import platform
import tempfile
import warnings

import lightgbm as lgb
import numpy as np
import pandas as pd
import sklearn
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

HERE=Path(__file__).resolve().parent
INPUT=HERE/'inputs.parquet'
OUT=HERE/'models'
FOLD_MIN=6
FOLD_MAX=108
YEARS=range(2011,2026)
KEYS=['date','ticker']
FINAL='2025-12-31'


@dataclass(frozen=True)
class Objective:
    model: str
    horizons: tuple
    target: str
    method: str
    quantile: float=0.

    @property
    def classification(self):
        return self.method in ('logistic','boost_binary')

    @property
    def loss(self):
        return 'brier' if self.classification else 'pinball' if self.quantile else 'mse'


OBJECTIVES=(
    Objective('ml01',(1,), 'Avoid a 1m loss','logistic'),
    Objective('ml02',(3,), 'Avoid lagging SPY by more than 5pp over 3m','boost_binary'),
    Objective('ml03',(3,), '3m excess return','ridge'),
    Objective('ml04',(6,), 'Avoid the worst 6m return quintile','boost_binary'),
    Objective('ml05',(3,), 'Avoid a 3m loss exceeding 10%','logistic'),
    Objective('ml06',(1,), '1m return percentile','boost'),
    Objective('ml07',(3,), 'Top quintile of 3m return','logistic'),
    Objective('ml08',(6,), '6m excess return','boost'),
    Objective('ml09',(12,), '12m return percentile','ridge'),
    Objective('ml10',(3,), '80th percentile of 3m return','boost_quantile',.80),
    Objective('ml11',(1,), '10th percentile of 1m return','boost_quantile',.10),
    Objective('ml12',(6,), 'Avoid a 6m loss exceeding 15%','logistic'),
    Objective('ml13',(3,), 'Negative portion of 3m return','boost'),
    Objective('ml14',(6,), 'Negative squared 6m shortfall versus SPY','ridge'),
    Objective('ml15',(6,), '20th percentile of 6m return','boost_quantile',.20),
    Objective('ml16',(1,3), '3m excess exceeds 1m','logistic'),
    Objective('ml17',(3,6), '6m excess exceeds 3m','boost_binary'),
    Objective('ml18',(6,12), '12m excess less 6m excess','ridge'),
    Objective('ml19',(1,3,6), 'Mean 1m, 3m and 6m excess','boost'),
    Objective('ml20',(1,3,6,12), 'Best of 6m or 12m excess exceeds best of 1m or 3m','logistic'),
)
MODEL_NAMES=[o.model for o in OBJECTIVES]


def ensure(ok,why):
    if not ok:raise ValueError(why)


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def validate(frame):
    """Check clocks at the boundary. No target or metadata column is a feature."""
    ensure(not frame.duplicated(KEYS).any() and not frame[KEYS].isna().any().any(),'Duplicate or missing identity')
    ensure((frame.date<frame.entry).all(),'Unlagged trade')
    months=pd.period_range('2009-12','2025-11',freq='M').astype(str).tolist()
    ensure(list(frame.date.drop_duplicates().str[:7])==months,'Unexpected monthly signal calendar')
    ensure(frame.groupby('date').entry.nunique().eq(1).all(),'Inconsistent entry')
    features=sorted(c for c in frame if c.startswith('x_'))
    ensure('x_mom' in features and frame.x_mom.between(0,1).all(),'Missing momentum rank')
    ensure(np.isfinite(frame[features].to_numpy(dtype=float)).all(),'Non-finite feature')
    for h in (1,3,6,12):
        known=frame[f'y_known{h}']
        end=frame[f'y_end{h}']
        gross=frame[f'y_ret{h}']
        spy=frame[f'y_spy{h}']
        good=gross.notna()
        ensure((known.notna()&end.notna()&spy.notna())[good].all(),f'Unknown {h}m maturity')
        ensure((frame.entry[good]<end[good]).all() and end[good].le(known[good]).all(),f'Invalid {h}m clock')
        ensure((gross[good]>=-1).all() and np.isfinite(gross[good]).all() and np.isfinite(spy[good]).all(),f'Invalid {h}m return')
    return features


def eligible(z,horizons,cut):
    """Only mature monthly cohorts, including every operand in composite targets."""
    valid=z.date.lt(cut)&z.entry.lt(cut)
    for h in horizons:
        valid &= (z[f'y_known{h}'].lt(cut)&z[f'y_end{h}'].lt(cut)&
                  z[f'y_ret{h}'].notna()&z[f'y_spy{h}'].notna()).fillna(False)
    return valid


def cohort(z,horizons,cut):
    valid=eligible(z,horizons,cut)
    months=sorted(z.loc[valid,'date'].unique())[-FOLD_MAX:]
    return valid&z.date.isin(months),len(months)


def response(o,t):
    """Compute rank targets inside the as-of eligible set, never on a full future cohort."""
    r=lambda h:t[f'y_ret{h}']
    e=lambda h:r(h)-t[f'y_spy{h}']
    q=lambda h:r(h).groupby(t.date).rank(method='average',pct=True)
    return {
        'ml01':lambda:r(1)>=0, 'ml02':lambda:e(3)>=-.05, 'ml03':lambda:e(3),
        'ml04':lambda:q(6)>.20, 'ml05':lambda:r(3)>=-.10, 'ml06':lambda:q(1),
        'ml07':lambda:q(3)>.80, 'ml08':lambda:e(6), 'ml09':lambda:q(12),
        'ml10':lambda:r(3), 'ml11':lambda:r(1), 'ml12':lambda:r(6)>=-.15,
        'ml13':lambda:r(3).clip(upper=0), 'ml14':lambda:-e(6).clip(upper=0)**2,
        'ml15':lambda:r(6), 'ml16':lambda:e(3)>e(1), 'ml17':lambda:e(6)>e(3),
        'ml18':lambda:e(12)-e(6), 'ml19':lambda:(e(1)+e(3)+e(6))/3,
        'ml20':lambda:np.maximum(e(6),e(12))>np.maximum(e(1),e(3)),
    }[o.model]().to_numpy(dtype=float)


def estimator(o):
    if o.method=='ridge':
        return make_pipeline(StandardScaler(),Ridge(alpha=150.,solver='cholesky'))
    if o.method=='logistic':
        return make_pipeline(StandardScaler(),LogisticRegression(C=.02,max_iter=500,tol=1e-6))
    cfg=dict(num_leaves=12,max_depth=4,n_estimators=36,learning_rate=.06,
             min_child_samples=100,max_bin=63,reg_lambda=1.0,
             random_state=8441,n_jobs=1,deterministic=True,force_col_wise=True,verbosity=-1)
    if o.method=='boost_binary':return lgb.LGBMClassifier(objective='binary',**cfg)
    if o.method=='boost_quantile':return lgb.LGBMRegressor(objective='quantile',alpha=o.quantile,**cfg)
    return lgb.LGBMRegressor(objective='regression',**cfg)


def fit(o,x,features,z,mask,nmonths,ix,cut,year):
    train=z[mask]
    model=estimator(o)
    t=response(o,train)
    stats=dict(model=o.model,year=year,cutoff=cut,months=nmonths,eligible_rows=len(t),
               earliest=train.date.min() if len(t) else '',latest=train.date.max() if len(t) else '',
               latest_end=max(train[f'y_end{h}'].max() for h in o.horizons) if len(t) else '',
               available=max(train[f'y_known{h}'].max() for h in o.horizons) if len(t) else '',
               observations=len(ix),loss=o.loss)
    if nmonths<FOLD_MIN or len(np.unique(t))<2:
        return None,{**stats,'status':'momentum_fallback','trained_rows':0,'baseline':None}
    ensure(stats['latest_end']<cut and stats['available']<cut,'Fit chronology')
    mean=float(np.quantile(t,o.quantile) if o.quantile else t.mean())
    xt=x[mask.to_numpy()]
    test=x[ix]
    if o.method.startswith('boost'):
        xt=pd.DataFrame(xt,columns=features)
        test=pd.DataFrame(test,columns=features)
    model.fit(xt,t)
    pred=model.predict_proba(test)[:,1] if o.classification else model.predict(test)
    ensure(np.isfinite(pred).all(),'Invalid predictions')
    return pred,{**stats,'status':'fitted','trained_rows':len(t),'baseline':mean}


def build(frame,objectives=OBJECTIVES,years=YEARS):
    z=frame.sort_values(KEYS).reset_index(drop=True)
    features=validate(z)
    x=np.ascontiguousarray(z[features].to_numpy(dtype=float))
    momentum=z.x_mom
    z=z[KEYS+['entry']+[k for k in z if k.startswith('y_')]]
    folds=[]
    predictions=[]
    ranks=[]
    for year in years:
        start=f'{year-1}-12'
        test=z.date.str[:7].between(start,f'{year}-11')
        ix=np.flatnonzero(test.to_numpy())
        cut=z.date.iat[ix[0]]
        ensure(cut[:7]==start and z.loc[test,'date'].nunique()==12,'Missing forecast dates')
        ready={}
        raw=z.loc[test,KEYS].copy()
        scores=z.loc[test,KEYS].copy()
        for o in objectives:
            if o.horizons not in ready:
                ready[o.horizons]=cohort(z,o.horizons,cut)
            valid,nmonths=ready[o.horizons]
            ensure(not (valid&test).any(),'Overlapping test and estimation dates')
            pred,info=fit(o,x,features,z,valid,nmonths,ix,cut,year)
            folds.append(info)
            if pred is None:
                raw[o.model]=np.nan
                scores[o.model]=momentum.loc[ix]
            else:
                raw[o.model]=pred
                scores[o.model]=raw[o.model].groupby(raw.date).rank(pct=True)
        predictions.append(raw)
        ranks.append(scores)
        print('Scored',year,'fitted',sum(f['status']=='fitted' for f in folds if f['year']==year),
              'models for',len(ix),'candidates',flush=True)
    scores=pd.concat(ranks)
    raw=pd.concat(predictions)
    names=[o.model for o in objectives]
    ensure((scores[names].gt(0)&scores[names].le(1)).all().all(),'Unranked row')
    ensure(len(scores)==len(raw) and scores[KEYS].equals(raw[KEYS]),'Score alignment')
    return scores.reset_index(drop=True),raw.reset_index(drop=True),pd.DataFrame(folds),features,z.loc[scores.index].reset_index(drop=True)


def loss(o,p,y):
    if o.quantile:
        return np.maximum(o.quantile*(y-p),(o.quantile-1)*(y-p))
    return (p-y)**2


def diagnostics(raw,folds,z):
    """Score forecasts after the final usable horizon. Monthly rank IC is descriptive."""
    rows=[]
    overview=[]
    for o in OBJECTIVES:
        histories=folds[folds.model.eq(o.model)].set_index('year')
        ready=eligible(z,o.horizons,'2026-01-01')
        paired=ready&raw[o.model].notna()
        target=response(o,z[paired])
        block=z.loc[paired,['date']].copy()
        year=block.date.str[:4].astype(int)+block.date.str[5:7].eq('12').astype(int)
        actual=raw.loc[paired,o.model].to_numpy()
        base=year.map(histories.baseline).to_numpy()
        ensure(np.isfinite(base).all(),'Missing training-only comparator')
        block['label']=target
        block['forecast']=actual
        block['loss']=loss(o,actual,target)
        block['loss_base']=loss(o,base,target)
        block['base']=base
        block['year']=year
        within=block.groupby('date')
        a=within.forecast.rank(method='average')
        b=within.label.rank(method='average')
        def center(r):return r-r.groupby(block.date).transform('mean')
        a=center(a)
        b=center(b)
        ic=(a*b).groupby(block.date).sum()/np.sqrt((a*a).groupby(block.date).sum()*(b*b).groupby(block.date).sum()).replace(0,np.nan)
        per=within.agg(n=('label','size'),year=('year','first'),actual=('label','mean'),
                       forecast=('forecast','mean'),baseline=('base','mean'),
                       error=('loss','mean'),baseline_error=('loss_base','mean'))
        per['rank_ic']=ic
        per['model']=o.model
        rows.append(per.reset_index())
        overview.append(dict(model=o.model,target=o.target,loss=o.loss,scored=len(z),
            learned=int(raw[o.model].notna().sum()),fallback=int(raw[o.model].isna().sum()),
            paired=len(block),unavailable=int((~ready&raw[o.model].notna()).sum()),
            error=block.loss.mean(),baseline_error=block.loss_base.mean(),
            skill=1-block.loss.mean()/block.loss_base.mean(),months=len(per),
            mean_monthly_ic=ic.mean(),ic_months=ic.count()))
    return pd.DataFrame(overview),pd.concat(rows,ignore_index=True)


def run():
    OUT.mkdir(parents=True,exist_ok=True)
    sources={p.name:digest(p) for p in (INPUT,Path(__file__))}
    frame=pd.read_parquet(INPUT)
    with warnings.catch_warnings(),threadpool_limits(limits=1):
        warnings.simplefilter('error',ConvergenceWarning)
        scores,raw,folds,features,truth=build(frame)
        summary,monthly=diagnostics(raw,folds,truth)
    ensure(sources=={p.name:digest(p) for p in (INPUT,Path(__file__))},'Inputs changed while training')
    with tempfile.TemporaryDirectory(dir=OUT) as temp:
        work=Path(temp)
        scores.to_parquet(work/'scores.parquet',index=False,compression='zstd')
        raw.to_parquet(work/'predictions.parquet',index=False,compression='zstd')
        folds.to_csv(work/'training.csv',index=False)
        summary.to_csv(work/'diagnostics.csv',index=False)
        monthly.to_csv(work/'reliability.csv',index=False)
        evidence={'source':sources,'features':features,'min_months':FOLD_MIN,'max_months':FOLD_MAX,
                  'observations':len(scores),'models':[asdict(o) for o in OBJECTIVES],
                  'environment':{'python':platform.python_version(),'pandas':pd.__version__,
                    'numpy':np.__version__,'sklearn':sklearn.__version__,'lightgbm':lgb.__version__},
                  'artifacts':{p.name:digest(p) for p in sorted(work.iterdir())}}
        (work/'manifest.json').write_text(json.dumps(evidence,indent=2)+'\n')
        for p in sorted(work.iterdir(),key=lambda f:f.name=='manifest.json'):
            os.replace(p,OUT/p.name)
    print('Forecast rows',len(scores),'fit windows',len(folds),'fitted',int(folds.status.eq('fitted').sum()))


if __name__=='__main__':
    run()
