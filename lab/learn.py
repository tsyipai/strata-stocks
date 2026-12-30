"""Monthly supervised ranking with full-horizon purging and a frozen test boundary."""
import os
for var in ('MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[var]='1'
import time, json, warnings
import numpy as np
import pandas as pd
from scipy.special import softmax
from sklearn.linear_model import Ridge
from sklearn.ensemble import RandomForestRegressor
from sklearn.neural_network import MLPRegressor
from sklearn.exceptions import ConvergenceWarning
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from lightgbm import LGBMRegressor
from xgboost import XGBRegressor
import optuna
import joblib
from threadpoolctl import threadpool_limits
from lab.features import D,R,load,guard

START='2010-12'
TEST='2020-12-30'
SEED=73
ALGORITHMS=['ridge','xgb','lgb','rf','mlp']
SIGNALS=['momentum','fundamental','value','sentiment']
CHECKS=['price','no_news','no_macro']
VARIANTS=ALGORITHMS+SIGNALS+CHECKS
GROUPS={'momentum':('p_',),'fundamental':('f_',),'value':('v_',),'sentiment':('n_',)}
def inputs(panel):
    """Uniform within-month percentiles. Only contemporaneous observations participate."""
    z=panel[[c for c in panel if c.startswith(('p_','n_','f_','v_'))]].replace([np.inf,-np.inf],np.nan)
    z=z.groupby(panel.date).rank(pct=True)-.5
    for k in ['f_roa','f_sales_yoy','v_book_float','n_tone','n_market_tone']:
        z[k+'_missing']=z[k].isna().astype(float)
    z=z.fillna(0.)
    # Macro variables do not vary in the cross-section. A fixed economic scale for
    # missing values avoids learning future means when building the feature store.
    macro=panel[[k for k in panel if k.startswith('m_')]].fillna(0.)
    return pd.concat([z,macro],axis=1).astype('float32')

def columns(x,k):
    if k in GROUPS:return [c for c in x if c.startswith(GROUPS[k])]
    if k=='price':return [c for c in x if c.startswith('p_')]
    if k=='no_news':return [c for c in x if not c.startswith('n_')]
    if k=='no_macro':return [c for c in x if not c.startswith('m_')]
    return list(x)

def model(name,pars):
    if name=='xgb':
        return XGBRegressor(n_estimators=80,max_depth=4,learning_rate=.045,min_child_weight=120,
            reg_lambda=8,subsample=.8,colsample_bytree=.7,random_state=SEED,n_jobs=3,tree_method='hist')
    if name=='rf':
        return RandomForestRegressor(n_estimators=55,min_samples_leaf=90,max_depth=8,max_features=.32,
                                     max_samples=.72,n_jobs=3,random_state=SEED)
    if name=='mlp':
        return make_pipeline(StandardScaler(),MLPRegressor(hidden_layer_sizes=(48,16),activation='tanh',
            max_iter=24,batch_size=512,alpha=.5,learning_rate_init=.002,tol=0,n_iter_no_change=30,random_state=SEED))
    if name=='ridge':
        return make_pipeline(StandardScaler(),Ridge(alpha=3000))
    # The ablations and single-family learners hold the tree specification constant.
    return LGBMRegressor(**pars,verbosity=-1,random_state=SEED,n_jobs=3,deterministic=True,
                        force_col_wise=True,reg_lambda=10,colsample_bytree=.8,max_bin=63)

def mask_for(panel,cut):
    return (panel.date>=START)&(panel.outcome_day<cut)&panel.label.notna()

def folds(p):
    # Each block is predicted by weights fixed for the next twelve monthly decisions.
    for year in range(2015,2019):
        lo=f'{year}-12'
        hi=f'{year+1}-12'
        valid=(p.date>=lo)&(p.date<hi)&p.label.notna()
        start=p.loc[valid,'date'].min()
        tr=mask_for(p,start)
        if not tr.any() or not valid.any() or p.loc[tr,'outcome_day'].max()>=start:raise ValueError('Fold timing')
        if p.loc[valid,'outcome_day'].max()>=TEST:raise ValueError('Test return in validation')
        yield tr,valid

def ic(pred,p):
    a=pd.Series(np.asarray(pred),index=p.index)
    ranked=a.groupby(p.date).rank(pct=True)
    actual=p.label.groupby(p.date).rank(pct=True)
    def demean(v):return v-v.groupby(p.date).transform('mean')
    x,y=demean(ranked),demean(actual)
    return ((x*y).groupby(p.date).sum()/np.sqrt((x*x).groupby(p.date).sum()*(y*y).groupby(p.date).sum())).fillna(0.)

def fit_one(k,pars,x,p,tr,val):
    col=columns(x,k)
    reg=model(k,pars)
    with warnings.catch_warnings():
        # Neural net uses an explicit fixed training budget, not a random validation split.
        warnings.filterwarnings('ignore',category=ConvergenceWarning)
        reg.fit(x.loc[tr,col],p.loc[tr,'label'].to_numpy('float32'))
    pred=reg.predict(x.loc[val,col])
    if not np.isfinite(pred).all():raise ValueError('Bad predictions '+k)
    return reg,pd.Series(pred,index=p.index[val])

def tune(x,p,blocks):
    optuna.logging.set_verbosity(optuna.logging.WARNING)
    def objective(trial):
        args={'n_estimators':trial.suggest_categorical('n_estimators',[35,70,110]),
              'num_leaves':trial.suggest_categorical('num_leaves',[7,15,31]),
              'min_child_samples':trial.suggest_categorical('min_child_samples',[100,200,400]),
              'learning_rate':trial.suggest_categorical('learning_rate',[.03,.06])}
        return float(np.mean([ic(fit_one('lgb',args,x,p,a,b)[1],p[b]).mean() for a,b in blocks[:2]]))
    search=optuna.create_study(direction='maximize',sampler=optuna.samplers.RandomSampler(seed=SEED))
    search.optimize(objective,n_trials=7)
    search.trials_dataframe().to_csv(R/'tuning.csv',index=False)
    return search.best_params

def score(raw,dates,weights):
    ranks=raw.groupby(dates).rank(pct=True)
    ranks['ensemble']=ranks[ALGORITHMS]@np.array([weights[k] for k in ALGORITHMS])
    return ranks

def train():
    tic=time.monotonic()
    p=load()
    guard(p)
    x=inputs(p)
    blocks=list(folds(p))
    final=mask_for(p,TEST)
    # No test label or observed future availability is consulted for prediction.
    predict=(p.date>=TEST)
    print('Training rows',int(final.sum()),'predictors',x.shape[1],flush=True)
    pars=tune(x,p,blocks)
    print('Optuna',pars,flush=True)
    info=dict(rows=int(final.sum()),features=list(x),trainMonths=int(p.loc[final,'date'].nunique()),
        companies=int(p.loc[final,'ticker'].nunique()),firstSignal=p.loc[final,'date'].min(),
        lastTrain=p.loc[final,'date'].max(),latestOutcome=p.loc[final,'outcome_day'].max(),
        test=TEST,params=pars,seed=SEED,
        folds=[{'training_labels_through':p.loc[a,'outcome_day'].max(),'validation_start':p.loc[b,'date'].min(),
                'validation_end':p.loc[b,'date'].max(),'n':int(a.sum())} for a,b in blocks])
    trained,validation,predictions,ics={},{},{},{}
    for k in VARIANTS:
        valid=pd.concat([fit_one(k,pars,x,p,a,b)[1] for a,b in blocks])
        validation[k]=valid
        ics[k]=ic(valid,p.loc[valid.index])
        trained[k],predictions[k]=fit_one(k,pars,x,p,final,predict)
        print(k,'validation',round(ics[k].mean(),4),'elapsed',round(time.monotonic()-tic,1),flush=True)
    # Shrink validation weights halfway back to equal, given correlated monthly outcomes.
    weights=dict(zip(ALGORITHMS,(.5/len(ALGORITHMS)+.5*softmax(np.array([ics[k].mean() for k in ALGORITHMS])/.05)).tolist()))
    val=pd.DataFrame(validation)
    ranks=score(val,p.loc[val.index,'date'],weights)
    ics['ensemble']=ic(ranks.ensemble,p.loc[val.index])
    pd.DataFrame(ics).to_csv(R/'validation.csv')
    pred=score(pd.DataFrame(predictions),p.loc[predict,'date'],weights)
    full=pd.concat([p.loc[predict,['date','ticker']],pred],axis=1)
    full.to_parquet(R/'scores.parquet',index=False,compression='zstd')
    info.update(weights=weights,ic={k:float(v.mean()) for k,v in ics.items()},fitSeconds=round(time.monotonic()-tic,2))
    joblib.dump(dict(models=trained,info=info),R/'frozen.joblib',compress=3)
    (R/'training.json').write_text(json.dumps(info,indent=2,allow_nan=False))
    print(info['weights'],info['fitSeconds'])
if __name__=='__main__':
    with threadpool_limits(limits=1,user_api='blas'):train()
