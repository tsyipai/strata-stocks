"""Twenty-five purged annual refits. Model design stays independent of portfolio returns."""
from dataclasses import dataclass,asdict
from pathlib import Path
from hashlib import sha256
import json,os,platform,tempfile,warnings
import lightgbm as lgb
import numpy as np
import pandas as pd
import sklearn
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import Ridge,LogisticRegression
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits
from phase2 import ml as prior

BASE=Path(__file__).resolve().parent
ROOT=BASE.parent
INPUT=ROOT/'phase2/inputs.parquet'
OUT=BASE/'models'
KEYS=['date','ticker']
YEARS=range(2011,2026)
CASH_COST=.002
SEED=30041


@dataclass(frozen=True)
class Model:
    model:str
    horizons:tuple
    target:str
    method:str
    features:str='stocks'
    quantile:float=0.
    weight:str='equal_month'
    @property
    def binary(self):
        return self.method in ('logistic','classifier')
    @property
    def loss(self):
        return 'brier' if self.binary else 'pinball' if self.quantile else 'mse'


OBJECTIVES=(
    Model('p01',(3,),'Three-month industry-relative returns','ridge','relative'),
    Model('p02',(3,),'Top decile within industry over three months','logistic','relative'),
    Model('p03',(3,),'Three-month reward per unit of downside risk','boost'),
    Model('p04',(3,),'Lower quartile of quarterly excess return','quantile','stocks',.25),
    Model('p05',(3,),'Beat momentum alternatives after switching costs','classifier','balanced'),
    Model('p06',(6,),'Six-month rank within industry','boost','relative'),
    Model('p07',(6,),'Six-month excess among momentum leaders','ridge','balanced',weight='leaders'),
    Model('p08',(3,6),'Beat SPY at both horizons after costs','logistic','balanced'),
    Model('p09',(6,),'Capped six-month upside over the market','boost','stocks'),
    Model('p10',(6,),'Six-month utility with a double loss penalty','ridge','balanced'),
    Model('p11',(1,),'Avoid losses exceeding prior monthly volatility','classifier','stress'),
    Model('p12',(3,),'Lower tail of beta-adjusted returns','quantile','stocks',.10),
    Model('p13',(6,),'Downside squared per unit of volatility','boost','balanced'),
    Model('p14',(3,),'Avoid trailing the momentum cohort by ten points','logistic','relative'),
    Model('p15',(3,),'Three-month market shortfall under stress','ridge','stress',weight='turbulent'),
    Model('p16',(1,),'Hold versus switching to recent leaders','logistic','stocks'),
    Model('p17',(1,3),'Avoid reversing a lead by month three','classifier','balanced'),
    Model('p18',(1,3,6),'Consistent strength across three horizons','ridge','relative'),
    Model('p19',(3,6),'Later quarter versus first quarter of excess','boost','stocks'),
    Model('p20',(1,3,6),'Weakest excess return across three checkpoints','ridge','stress'),
    Model('p21',(3,),'Recent-weighted market-relative performance','boost','balanced',weight='recent'),
    Model('p22',(3,),'Fundamentals and a three-point market hurdle','logistic','financial'),
    Model('p23',(3,),'Industry strength adjusted for past volatility','boost','relative'),
    Model('p24',(3,),'Market-conditioned defensive outperformance','classifier','stress'),
    Model('p25',(3,),'Non-overlapping quarterly ranking ensemble','bag','balanced'),
)
MODEL_NAMES=[o.model for o in OBJECTIVES]


def check(value,why):
    if not value:raise ValueError(why)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


CORE=['x_mom','x_indmom','x_ret21','x_ret63','x_peak','x_vol126','x_downvol','x_beta',
      'x_worst','x_f_sales_yoy','x_f_earnings_yoy','x_f_roa','x_f_leverage','x_f_accruals',
      'x_v_cashflow_float','x_v_earnings_float']
MARKET=['x_vix','x_mvol','x_market','x_spy63','x_breadth','x_spydd','x_spread',
        'x_cpi','x_production','x_payroll','x_unemployment']


def predictors(z):
    """Compute tradable inputs within signal date. No outcome columns may enter."""
    base=sorted(c for c in z if c.startswith('x_'))
    check(len(base)==54 and 'x_mom' in base,'Unexpected input panel')
    stocks=sorted(set(base)-set(MARKET)-{'x_missing_n_tone','x_n_tone'})
    financial=[k for k in stocks if k.startswith(('x_f_','x_v_','x_missing_'))]
    peer=z[CORE]-z.groupby(['date','sector'],sort=False)[CORE].transform('mean')
    groups=dict(stocks=z[stocks],balanced=z[CORE],financial=z[financial],
                relative=peer.add_prefix('peer_'))
    stress=z[CORE+['x_vix','x_mvol','x_market','x_breadth']].copy()
    for k in ['x_mom','x_vol126','x_beta','x_downvol','x_f_roa','x_f_leverage']:
        stress[k+'_panic']=(z[k]-.5)*(z.x_vix-.2).clip(-.15,.3)
        stress[k+'_weak']=(z[k]-.5)*(.5-z.x_breadth)
    groups['stress']=stress
    arrays={k:np.ascontiguousarray(X.to_numpy(float)) for k,X in groups.items()}
    check(all(np.isfinite(X).all() for X in arrays.values()),'Non-finite predictors')
    return arrays,{k:list(X) for k,X in groups.items()}


def response(o,t):
    """Training t includes only records observed before that fit's cutoff."""
    r=lambda h:t[f'y_ret{h}']
    spy=lambda h:t[f'y_spy{h}']
    e=lambda h:r(h)-spy(h)
    rank=lambda h:r(h).groupby(t.date).rank(pct=True)
    group=[t.date,t.sector]
    sc=lambda h:r(h).groupby(group).rank(pct=True)
    peer=lambda h:r(h)-r(h).groupby(group).transform('median')
    def leaders(h):
        # Leader group at this signal. Outcomes and group average
        # are computed solely inside the eligible training subset.
        v=r(h).where(t.x_mom>.8).groupby(t.date).transform('mean')
        check(v.notna().all(),'Missing momentum cohort')
        return v
    def consistency():
        ranks=pd.concat([rank(h) for h in o.horizons],axis=1)
        return ranks.mean(axis=1)-(ranks.max(axis=1)-ranks.min(axis=1))/3.
    def later_quarter():
        # Log return spreads are additive. Bound complete losses before log.
        spread=lambda h:np.log1p(r(h).clip(lower=-.999))-np.log1p(spy(h))
        return (spread(6)-2*spread(3)).clip(-.5,.5)
    sigma=lambda h:t.vol126.clip(lower=.1)*np.sqrt(h/12)
    clip=lambda x:x.clip(-.5,.5)

    out={
        'p01':lambda:clip(peer(3)),
        'p02':lambda:sc(3)>.90,
        'p03':lambda:(e(3)/(.5*t.downvol.clip(lower=.07))).clip(-4,4),
        'p04':lambda:e(3),
        'p05':lambda:r(3)>leaders(3)+CASH_COST,
        'p06':lambda:sc(6),
        'p07':lambda:clip(e(6)),
        'p08':lambda:(e(3)>CASH_COST)&(e(6)>CASH_COST),
        'p09':lambda:e(6).clip(0,.5),
        'p10':lambda:clip(e(6))+e(6).clip(-.5,0),
        'p11':lambda:r(1)>=-sigma(1),
        'p12':lambda:r(3)-t.beta.clip(-1,3)*spy(3),
        'p13':lambda:-(e(6)/sigma(6)).clip(-3,0)**2,
        'p14':lambda:r(3)>=leaders(3)-.10,
        'p15':lambda:e(3).clip(-.5,0),
        'p16':lambda:r(1)>=leaders(1)-CASH_COST,
        'p17':lambda:~((e(1)>0)&(e(3)<-.05)),
        'p18':consistency,
        'p19':later_quarter,
        'p20':lambda:pd.concat([e(h) for h in o.horizons],axis=1).min(axis=1).clip(-.5,.5),
        'p21':lambda:np.arcsinh(e(3)/.1),
        'p22':lambda:e(3)>.03,
        'p23':lambda:(peer(3)/sigma(3)).clip(-3,3),
        'p24':lambda:r(3)>spy(3).clip(lower=0)+CASH_COST,
        'p25':lambda:rank(3),
    }[o.model]().to_numpy(float)
    check(np.isfinite(out).all(),'Undefined target '+o.model)
    return out


def weights(o,t):
    frequency=t.groupby('date').date.transform('size').to_numpy()
    w=1./frequency
    if o.weight=='leaders':w*=np.where(t.x_mom>.8,3.,1.)
    if o.weight=='turbulent':w*=np.where(t.x_mvol>.20,3.,1.)
    if o.weight=='recent':
        ordinal=pd.to_datetime(t.date).dt.to_period('M').astype(int).to_numpy()
        w*=np.exp2((ordinal-ordinal.max())/36.)
    return w/w.mean()


def linear(x,y,xt,w,logistic=False):
    scale=StandardScaler().fit(x,sample_weight=w)
    algo=(LogisticRegression(C=1./(.01*len(y)),max_iter=500,tol=1e-7) if logistic
          else Ridge(alpha=.02*len(y),solver='cholesky'))
    algo.fit(scale.transform(x),y,sample_weight=w)
    if logistic:return algo.predict_proba(scale.transform(xt))[:,1]
    return algo.predict(scale.transform(xt))


def estimate(o,t,x,y,xt,w):
    if o.method in ('ridge','logistic'):
        return linear(x,y,xt,w,o.binary)
    if o.method=='bag':
        # A phase contains labels at least three months apart, so no two
        # three-month training outcomes inside a phase overlap.
        number=pd.to_datetime(t.date).dt.month.to_numpy()%3
        ensemble=[]
        for i in range(3):
            use=number==i
            phase=t.loc[use].groupby('date').agg(start=('entry','min'),end=('y_end3','max'))
            check(len(phase)>=3 and (phase.end.iloc[:-1].values<=phase.start.iloc[1:].values).all(),
                  'Overlapping training windows')
            ensemble.append(linear(x[use],y[use],xt,w[use]/w[use].mean()))
        return np.mean(ensemble,axis=0)

    cfg=dict(num_leaves=7,max_depth=3,n_estimators=32,learning_rate=.055,
             min_child_samples=120,max_bin=31,reg_lambda=3.,deterministic=True,
             random_state=SEED,n_jobs=1,force_col_wise=True,verbosity=-1)
    if o.binary:tree=lgb.LGBMClassifier(objective='binary',**cfg)
    elif o.quantile:tree=lgb.LGBMRegressor(objective='quantile',alpha=o.quantile,**cfg)
    else:tree=lgb.LGBMRegressor(objective='regression',**cfg)
    tree.fit(pd.DataFrame(x),y,sample_weight=w)
    if o.binary:return tree.predict_proba(pd.DataFrame(xt))[:,1]
    return tree.predict(pd.DataFrame(xt))


def fit(o,t,X,ix,cut,year,count):
    y=response(o,t)
    w=weights(o,t)
    stats=dict(model=o.model,year=year,cutoff=cut,months=count,eligible_rows=len(y),
               earliest=t.date.min(),latest=t.date.max(),latest_end=max(t[f'y_end{h}'].max() for h in o.horizons),
               available=max(t[f'y_known{h}'].max() for h in o.horizons),observations=len(ix),
               loss=o.loss,baseline=float(np.quantile(y,o.quantile) if o.quantile else y.mean()),
               status='fitted',trained_rows=len(y))
    check(6<=count<=108 and len(np.unique(y))>=2 and
          max(stats['available'],stats['latest_end'],t.entry.max(),t.date.max())<cut,
          'Invalid or insufficient historical observations')
    pred=estimate(o,t,X[t.index],y,X[ix],w)
    check(np.isfinite(pred).all() and pred.shape==(len(ix),),'Invalid forecasts')
    return pred,stats


def build(frame,years=YEARS,objectives=OBJECTIVES,verbose=False):
    frame=frame.sort_values(KEYS).reset_index(drop=True)
    prior.validate(frame)
    X,features=predictors(frame)
    z=frame[KEYS+['entry','sector','x_mom','vol126','beta','downvol','x_mvol']+
            [c for c in frame if c.startswith('y_')]]
    windows=[]
    forecasts=[]
    with threadpool_limits(limits=1),warnings.catch_warnings():
        warnings.simplefilter('error',ConvergenceWarning)
        for year in years:
            mask=z.date.str[:7].between(f'{year-1}-12',f'{year}-11')
            ix=np.flatnonzero(mask)
            cut=z.date.iat[ix[0]]
            check(cut[:7]==f'{year-1}-12' and z.date[mask].nunique()==12,'Incomplete score calendar')
            raw=z.loc[mask,KEYS].copy()
            slices={}
            for o in objectives:
                if o.horizons not in slices:
                    valid,n=prior.cohort(z,o.horizons,cut)
                    check(not (valid&mask).any(),'Unpurged fit')
                    slices[o.horizons]=z.loc[valid],n
                t,n=slices[o.horizons]
                pred,stats=fit(o,t,X[o.features],ix,cut,year,n)
                raw[o.model]=pred
                windows.append(stats)
            forecasts.append(raw)
            if verbose:print(year,len(raw),'observations',len(objectives),'models',flush=True)
    raw=pd.concat(forecasts)
    models=[o.model for o in objectives]
    scores=raw[KEYS].join(raw.groupby('date')[models].rank(pct=True))
    check(scores[models].gt(0).all().all() and scores[models].le(1).all().all(),'Invalid monthly ranks')
    truth=z.loc[raw.index].reset_index(drop=True)
    return scores.reset_index(drop=True),raw.reset_index(drop=True),pd.DataFrame(windows),features,truth



def diagnostics(raw,windows,z):
    check(raw[KEYS].equals(z[KEYS]),'Truth keys differ')
    yearly=z.date.str[:4].astype(int)+z.date.str[5:7].eq('12').astype(int)
    rows=[]
    summaries=[]
    for o in OBJECTIVES:
        ok=prior.eligible(z,o.horizons,'2026-01-01')
        rows_y=z[ok]
        y=response(o,rows_y)
        forecast=raw.loc[ok,o.model].to_numpy()
        table=windows[windows.model==o.model].set_index('year')
        constant=yearly[ok].map(table.baseline).to_numpy()
        def loss(pred):
            return ((o.quantile-(y<pred).astype(float))*(y-pred) if o.quantile else (y-pred)**2)
        block=pd.DataFrame(dict(date=rows_y.date,year=yearly[ok],actual=y,forecast=forecast,
            model_loss=loss(forecast),constant_loss=loss(constant)))
        grouped=block.groupby('date')
        centered=grouped[['actual','forecast']].rank()
        centered-=centered.groupby(block.date).transform('mean')
        a,b=centered.actual,centered.forecast
        denom=np.sqrt((a*a).groupby(block.date).sum()*(b*b).groupby(block.date).sum())
        ic=(a*b).groupby(block.date).sum()/denom.replace(0,np.nan)
        monthly=grouped.agg(year=('year','first'),n=('year','size'),actual=('actual','mean'),
            forecast=('forecast','mean'),error=('model_loss','mean'),baseline_error=('constant_loss','mean'))
        monthly['rank_ic']=ic
        monthly['model']=o.model
        rows.append(monthly.reset_index())
        info=dict(model=o.model,target=o.target,method=o.method,features=o.features,loss=o.loss)
        for first,prefix in ((2011,''),(2021,'recent_')):
            scored=int(yearly.ge(first).sum())
            paired=block[block.year>=first]
            points=monthly[monthly.year>=first]
            err=paired.model_loss.mean()
            ref=paired.constant_loss.mean()
            stats=dict(scored=scored,paired=len(paired),unavailable=scored-len(paired),error=err,
                       baseline_error=ref,skill=1-err/ref,months=len(points),
                       mean_monthly_ic=points.rank_ic.mean(),ic_months=points.rank_ic.count())
            info.update({prefix+k:v for k,v in stats.items()})
        summaries.append(info)
    return pd.DataFrame(summaries),pd.concat(rows,ignore_index=True)


def sources():
    return {str(p.relative_to(ROOT)):digest(p) for p in (INPUT,BASE/'ml.py',ROOT/'phase2/ml.py')}


def run():
    lock=sources()
    scores,raw,windows,features,truth=build(pd.read_parquet(INPUT),verbose=True)
    summary,monthly=diagnostics(raw,windows,truth)
    check(lock==sources(),'Training source changed')
    check(len(scores)==88090 and len(windows)==375,'Study is incomplete')
    OUT.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=OUT) as temp:
        work=Path(temp)
        scores.to_parquet(work/'scores.parquet',index=False,compression='zstd')
        raw.to_parquet(work/'predictions.parquet',index=False,compression='zstd')
        windows.to_csv(work/'training.csv',index=False)
        summary.to_csv(work/'diagnostics.csv',index=False)
        monthly.to_csv(work/'reliability.csv',index=False)
        manifest=dict(source=lock,features=features,models=[asdict(o) for o in OBJECTIVES],
            max_months=108,min_months=6,observations=len(scores),
            environment=dict(python=platform.python_version(),numpy=np.__version__,pandas=pd.__version__,
                             sklearn=sklearn.__version__,lightgbm=lgb.__version__),
            artifacts={p.name:digest(p) for p in sorted(work.iterdir())})
        (work/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
        for p in sorted(work.iterdir(),key=lambda p:p.name=='manifest.json'):
            destination=OUT/p.name
            if destination.exists():
                check(p.read_bytes()==destination.read_bytes(),'Stored artifact differs. Preserve the original run.')
            else:os.link(p,destination)
    print('Forecast rows',len(scores),'annual fits',len(windows),'matched outcomes',summary.paired.sum())


if __name__=='__main__':run()

