"""Train on earlier fully observed outcomes. Save predictions, never any paper orders."""
from contextlib import redirect_stdout
import sys,json
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge,HuberRegressor,LogisticRegression
from sklearn.ensemble import RandomForestRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from lightgbm import LGBMClassifier,LGBMRegressor,LGBMRanker
from threadpoolctl import threadpool_limits
from lab.targets import P,START,fit_mask,calibrate,logit
from .bridge import ROOT,need,verify,training_data

def prepare(x,rule):
    exclude={'no_accounts':'f_','no_valuation':'v_','no_news':'n_','no_macro':'m_'}.get(rule)
    if rule=='prices_only':return x.filter(regex='^p_')
    if rule=='no_flags':return x.loc[:,~x.columns.str.endswith('_missing')]
    if exclude:return x.loc[:,~x.columns.str.startswith(exclude)]
    return x

def sample(z,day,rule):
    mask=fit_mask(z,day)
    if rule=='expanding':
        mask=(z.date>=START)&(z.date<day)&z.end.notna()&(z.end<day)&(z.available<day)
    if rule=='quarterly_sampling':mask=mask&z.date.str[5:7].isin(['03','06','09','12'])
    if rule=='complete_paths':mask=mask&z.loss.notna()
    need(z.loc[mask,'available'].max()<day and z.loc[mask,'end'].max()<day,'Training horizon')
    return mask&z.total.notna(),mask&z.loss.notna()

def weights(labels,rule):
    if rule!='year_balanced':return None
    groups=labels.date.str[:4]
    inv=1/groups.map(groups.value_counts()).to_numpy(float)
    return inv/inv.mean()

def blend(rule,x,z,years):
    prior=pd.DataFrame()
    result={}
    for year,day in years.items():
        if year<2017:continue
        valid,risk=sample(z,day,rule)
        cut=z.date==day
        tr,te=x[valid],x[cut]
        pars=P['lightgbm']
        w=weights(z[valid],rule)
        cls=LGBMClassifier(objective='binary',**pars).fit(tr,z.beat[valid],sample_weight=w)
        raw=cls.predict_proba(te)[:,1]
        cal,folds=calibrate(prior,day)
        if year>=2021:
            need(len(folds)==3 and max(folds)<year-1,'Calibration')
            chance=cal.predict_proba(logit(raw))[:,1]
            up=LGBMRegressor(objective='quantile',alpha=.8,**pars).fit(tr,z.total[valid],sample_weight=w)
            down=LGBMRegressor(objective='regression',**pars).fit(x[risk],z.loss[risk],sample_weight=weights(z[risk],rule))
            rank=lambda a:pd.Series(a).rank(pct=True).to_numpy()
            score=50*rank(chance)+25*rank(np.maximum(-1.,up.predict(te)))+25*rank(-np.clip(down.predict(te),0,1))
            result[year]=pack(z,day,valid,score,risk_rows=int(risk.sum()),calibration=folds,features=x.shape[1])
        # Truths are only ever used in later folds, after their availability date.
        prior=pd.concat([prior,z.loc[cut,['date','end','available','beat']].assign(year=year,raw_prob=raw)],ignore_index=True)
    return result

def pack(z,day,valid,pred,**extra):
    names=z.loc[z.date==day,'ticker']
    need(len(names)==len(pred) and names.is_unique and np.isfinite(pred).all(),'Prediction quality')
    return dict(cutoff=day,known=z.loc[valid,'available'].max(),through=z.loc[valid,'end'].max(),
                n=int(valid.sum()),values=dict(zip(names,map(float,pred))),**extra)

def alternatives(x,z,years):
    results={}
    for year,day in years.items():
        if year<2021:continue
        mask,_=sample(z,day,'base')
        tr,te=x[mask],x[z.date==day]
        g=z[mask]
        qs=g.groupby('date').total.rank(pct=True)
        need(g.date.is_monotonic_increasing,'Group order')
        pars=P['lightgbm']
        estimators={
          'ridge_rank':(make_pipeline(StandardScaler(),Ridge(alpha=500.)),qs),
          'huber_excess':(make_pipeline(StandardScaler(),HuberRegressor(alpha=.1,max_iter=1000)),g.total-g.spy),
          'logistic_beat':(make_pipeline(StandardScaler(),LogisticRegression(C=.01,max_iter=1000)),g.beat),
          'rf_rank':(RandomForestRegressor(n_estimators=80,max_depth=7,min_samples_leaf=150,
                       max_features=.5,random_state=496,n_jobs=3),qs),
          'boost_rank':(LGBMRegressor(objective='regression',**pars),qs),
          'pairwise_rank':(LGBMRanker(objective='lambdarank',label_gain=list(range(11)),**pars),(qs*10).astype(int)),
          'median':(LGBMRegressor(objective='quantile',alpha=.5,**pars),g.total),
          'lower_quantile':(LGBMRegressor(objective='quantile',alpha=.2,**pars),g.total),
          'tail_classifier':(LGBMClassifier(objective='binary',**pars),(qs>.8).astype(int))}
        estimates={}
        for name,(model,target) in estimators.items():
            kwargs={'group':g.groupby('date',sort=False).size().to_numpy()} if name=='pairwise_rank' else {}
            model.fit(tr,target,**kwargs)
            pred=model.predict_proba(te)[:,1] if name in ('tail_classifier','logistic_beat') else model.predict(te)
            estimates[name]=pred
        estimates['consensus']=pd.DataFrame(estimates)[['ridge_rank','rf_rank','boost_rank']].rank(pct=True).mean(axis=1).to_numpy()
        for name,pred in estimates.items():
            results.setdefault(name,{})[year]=pack(z,day,mask,pred,features=x.shape[1])
    return results

def execute(request):
    before=verify()
    x,z=training_data(before)
    years={year:z.loc[z.date.str.startswith(str(year-1)+'-12'),'date'].unique().item() for year in range(2017,2026)}
    if request=='alternative':
        results=alternatives(x,z,years)
    else:
        plan=json.loads((ROOT/'plan.json').read_text())
        need(request in [t['spec']['rule'] for t in plan[20:30]],'Unknown research rule')
        inputs=prepare(x,request)
        need(inputs.shape[1]>0,'No features')
        if request.startswith('no_') or request=='prices_only':need(inputs.shape[1]<x.shape[1],'Empty exclusion')
        results={request:blend(request,inputs,z,years)}
    need(before==verify(),'Data drift')
    return dict(state=before,results=results)

if __name__=='__main__':
    with redirect_stdout(sys.stderr),threadpool_limits(limits=1,user_api='blas'):
        obj=execute(sys.argv[1])
    print(json.dumps(obj,allow_nan=False,separators=(',',':')))
