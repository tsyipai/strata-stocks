"""Annual disclosure-aware classifiers and two transparent forecast combinations."""
from dataclasses import asdict,dataclass
from pathlib import Path
import json,platform,tempfile,warnings

import lightgbm as lgb
import numpy as np
import pandas as pd
import sklearn
from sklearn.exceptions import ConvergenceWarning
from threadpoolctl import threadpool_limits

from phase2 import ml as prior
from phase3 import ml as lib
from phase3.ml import INPUT,KEYS,CORE,YEARS,check,digest
from phase4.ml import persist

BASE=Path(__file__).resolve().parent
ROOT=BASE.parent
OUT=BASE/'models'
INSIDE=BASE/'insiders'/'panel.parquet'
INSIDE_HASH='768c28f9fd4c72060aa380bfbc7581e75dda5f67dd335d363aa198f9e9208e89'
TASKS=[
 ('Entry','Dual leadership',(3,6),'Beat SPY by more than 0.20 points over both three and six months.'),
 ('Entry','Durable growth',(1,3,6),'Earn positive returns at all three checkpoints and beat SPY at six months.'),
 ('Sizing','Quarterly leaders',(3,),'Rank in the top quarter of three-month returns.'),
 ('Sizing','Industry strength',(1,3),'Beat the eligible industry median over both one and three months.'),
 ('Selling','Relative protection',(1,3),'Avoid trailing SPY by more than eight points at either checkpoint.'),
 ('Selling','Loss protection',(1,3),'Avoid a 7% one-month loss or a 12% quarterly loss.'),
 ('Re-entry','Early rebound',(1,3),'Earn more than 0.20% in one month and beat SPY over three months.'),
 ('Re-entry','Follow-through',(1,3),'Earn over 0.20% in one month and gain more than 1% during months two and three.')]
TITLES=['Price and filings','With disclosures','Boosted trees','Equal ensemble','Adaptive ensemble']
METHODS=['baseline','enriched','tree','equal','stack']
@dataclass(frozen=True)
class Policy:
    model:str
    title:str
    target:str
    method:str
    role:str
    horizons:tuple
    task:int
    loss:str='brier'
OBJECTIVES=tuple(Policy(f'm{5*i+j+1:02}',label+' · '+TITLES[j],target,method,role,h,i)
    for i,(role,label,h,target) in enumerate(TASKS) for j,method in enumerate(METHODS))
MODEL_NAMES=[x.model for x in OBJECTIVES]
TREE=lib.Model('tree',(1,),'event','classifier')

def data():
    check(digest(INSIDE)==INSIDE_HASH,'Unexpected disclosures')
    z=pd.read_parquet(INPUT)
    i=pd.read_parquet(INSIDE)
    check(z.loc[z.date>='2010-12',KEYS].reset_index(drop=True).equals(i[KEYS]),'Insider alignment')
    return z.merge(i,on=KEYS,how='left',validate='1:1')

def clean(d):
    z=d.sort_values(KEYS).reset_index(drop=True)
    # Price endpoint distorted by the separation. Quarantine outcomes only.
    for h in (1,3,6,12):
        bad=z.ticker.eq('ARNC') & (z.entry.eq('2020-03-31')|z[f'y_end{h}'].eq('2020-03-31'))
        z.loc[bad,f'y_ret{h}']=np.nan
    prior.validate(z)
    return z

def predictors(z):
    base=z[CORE+['x_ma50','x_ma200','x_pull','x_ret5','x_vol21','x_ind21',
                 'x_f_operating_margin','x_f_cashflow_assets','x_f_sales_accel','x_f_earnings_accel',
                 'x_f_filing_age','x_f_asset_growth','x_f_cash_assets','x_v_book_float']].copy()
    base['trend_failure']=(z.x_mom-.5)*(.5-z.x_ma50)
    base['bounce']=(z.x_ret5-.5)*(.5-z.x_pull)
    base['high_beta_stress']=(z.x_beta-.5)*(.5-z.x_breadth)
    broad=base.copy()
    news=(z.x_n_tone-.5).where(z.n_tone.notna(),0.)
    broad['tone']=news
    broad['tone_growth']=news*(z.x_f_earnings_yoy-.5)
    broad['tone_price']=news*(z.x_ret21-.5)
    for n in [30,90,180]:
        ok=z[f'i_available{n}'].eq(1)
        for key in ('net','officer','direct','cluster','dollar','buy','sell'):
            name=f'i_{key}{n}'
            x=z[name].where(ok,0.)
            broad[name]=np.log1p(x) if key in ('buy','sell') else x
    broad['disclosure_momentum']=broad.i_net90*(z.x_mom-.5)
    broad['disclosure_tone']=broad.i_net90*news
    broad['disclosure_cash']=broad.i_net180*(z.x_f_cashflow_assets-.5)
    broad['purchase_reversal']=broad.i_buy90*(.5-z.x_pull)
    arrays={k:np.ascontiguousarray(v.to_numpy(float)) for k,v in [('base',base),('broad',broad)]}
    check(all(np.isfinite(a).all() for a in arrays.values()),'Nonfinite features')
    return arrays,dict(base=list(base),broad=list(broad))

def response(i,t):
    r=lambda h:t[f'y_ret{h}']
    e=lambda h:r(h)-t[f'y_spy{h}']
    peer=lambda h:r(h)-r(h).groupby([t.date,t.sector]).transform('median')
    return [
        lambda:(e(3)>.002)&(e(6)>.002),
        lambda:(r(1)>0)&(r(3)>0)&(r(6)>0)&(e(6)>0),
        lambda:r(3).groupby(t.date).rank(pct=True)>.75,
        lambda:(peer(1)>0)&(peer(3)>0),
        lambda:(e(1)>=-.08)&(e(3)>=-.08),
        lambda:(r(1)>-.07)&(r(3)>-.12),
        lambda:(r(1)>.002)&(e(3)>0),
        lambda:(r(1)>.002)&((1+r(3))>(1+r(1))*1.01),
    ][i]().to_numpy(float)

REG=.00025

def fit_stack(x,y,w):
    """Three simplex weights, with shrinkage toward equal weights. Enumerate the seven faces."""
    check(x.shape==(len(y),3) and len(y)==len(w),'Invalid prediction history')
    w=w/w.sum()
    A=x.T@(w[:,None]*x)+REG*np.eye(3)
    b=x.T@(w*y)+REG/3.
    choices=[]
    for k in range(1,8):
        ix=[j for j in range(3) if k&(1<<j)]
        h=A[np.ix_(ix,ix)]
        u=np.linalg.solve(h,b[ix])
        v=np.linalg.solve(h,np.ones(len(ix)))
        wt=np.zeros(3)
        wt[ix]=u+v*((1-u.sum())/v.sum())
        if wt.min()>=0:choices.append((float(wt@A@wt-2*b@wt),k,wt))
    blend=min(choices)[2]
    check(np.isclose(blend.sum(),1) and blend.min()>=0,'Bad blend')
    return blend

def build(frame,verbose=False,stop=2025):
    z=clean(frame)
    x,features=predictors(z)
    z=z[KEYS+['entry','sector']+[k for k in z if k.startswith('y_')]]
    train=[]
    history=np.full((len(z),len(TASKS),3),np.nan)
    parts=[]
    with threadpool_limits(limits=1),warnings.catch_warnings():
        warnings.simplefilter('error',ConvergenceWarning)
        for year in YEARS:
            if year>stop:break
            mask=z.date.str[:7].between(f'{year-1}-12',f'{year}-11')
            test=z[mask]
            raw=test[KEYS].copy()
            cut=test.date.iloc[0]
            check(cut[:7]==f'{year-1}-12' and test.date.nunique()==12,'Unexpected forecast clock')
            cache={}
            for i,(_,_,h,_) in enumerate(TASKS):
                if h not in cache:
                    ok,n=prior.cohort(z,h,cut)
                    check(not (ok&mask).any(),'Overlap')
                    t=z[ok]
                    end=max(t[f'y_end{k}'].max() for k in h)
                    known=max(t[f'y_known{k}'].max() for k in h)
                    check(6<=n<=108 and max(t.entry.max(),t.date.max(),end,known)<cut,'Immature labels')
                    w=1/t.groupby('date').date.transform('size').to_numpy()
                    cache[h]=(t,n,end,known,w/w.mean())
                t,n,end,known,w=cache[h]
                y=response(i,t)
                check(np.ptp(y)==1 and np.isfinite(y).all(),'No event variation')
                def fit(source,tree=False):
                    X=x[source]
                    a=X[t.index]
                    b=X[test.index]
                    return lib.estimate(TREE,t,a,y,b,w) if tree else lib.linear(a,y,b,w,True)
                pred=np.column_stack([fit('base'),fit('broad'),fit('broad',True)])
                history[test.index,i]=pred
                earlier=history[t.index,i]
                use=np.isfinite(earlier).all(axis=1)
                check(np.array_equal(use,t.date.ge('2010-12').to_numpy()),'Missing prior predictions')
                blend=fit_stack(earlier[use],y[use],w[use]) if use.any() else np.ones(3)/3
                votes=np.column_stack([pred,pred.mean(axis=1),pred@blend])
                check(np.isfinite(votes).all() and votes.min()>=0 and votes.max()<=1,'Invalid probabilities')
                for j,o in enumerate(OBJECTIVES[5*i:5*i+5]):
                    raw[o.model]=votes[:,j]
                    c=np.eye(3)[j] if j<3 else np.ones(3)/3 if j==3 else blend
                    train.append(dict(model=o.model,task=i,year=year,cutoff=cut,months=n,eligible_rows=len(y),
                        earliest=t.date.min(),latest=t.date.max(),latest_end=end,available=known,observations=len(test),
                        loss='brier',baseline=float(y.mean()),status='fitted' if j<3 else 'fixed' if j==3 else
                        'stacked' if use.any() else 'cold_start',stack_rows=int(use.sum()) if j==4 else 0,
                        w_base=c[0],w_disclosure=c[1],w_tree=c[2]))
            parts.append(raw)
            if verbose:print(year,len(test),'observations',flush=True)
    raw=pd.concat(parts)
    rank=raw.groupby('date')[MODEL_NAMES].rank(pct=True)
    check(rank.groupby(raw.date).nunique().gt(1).all().all(),'Constant score')
    scores=raw[KEYS].join(rank)
    truth=z.loc[raw.index].reset_index(drop=True)
    return scores.reset_index(drop=True),raw.reset_index(drop=True),pd.DataFrame(train),features,truth

def sources():
    files=[INPUT,INSIDE,BASE/'insiders/manifest.json',BASE/'ml.py',ROOT/'phase2/ml.py',ROOT/'phase3/ml.py',ROOT/'phase4/ml.py']
    return {str(p.relative_to(ROOT)):digest(p) for p in files}

def design():
    return dict(source=sources(),models=[asdict(o) for o in OBJECTIVES],returns='2011–2025',max_months=108,
                fit='Annual December signal, strictly earlier known labels. Exclude ARNC March 31, 2020 endpoints.',
                stack_penalty=REG,score='Monthly stock percentile. All event probabilities use Brier loss.',
                environment=dict(python=platform.python_version(),numpy=np.__version__,pandas=pd.__version__,
                    sklearn=sklearn.__version__,lightgbm=lgb.__version__))

def diagnostics(raw,folds,z):
    records=[]
    bins=[]
    mstats=[]
    check(z[KEYS].equals(raw[KEYS]),'Forecast order')
    year=z.date.str[:4].astype(int)+z.date.str[5:7].eq('12').astype(int)
    for o in OBJECTIVES:
        ok=prior.eligible(z,o.horizons,'2026-01-01')
        valid=z[ok]
        y=response(o.task,valid)
        f=raw.loc[ok,o.model].to_numpy()
        bench=raw.loc[ok,MODEL_NAMES[5*o.task]].to_numpy()
        const=year[ok].map(folds[folds.model==o.model].set_index('year').baseline).to_numpy()
        frame=pd.DataFrame(dict(year=year[ok],date=valid.date,y=y,f=f,loss=(f-y)**2,
                        constant=(const-y)**2,price=(bench-y)**2))
        g=frame.groupby('date')
        m=g.agg(year=('year','first'),n=('y','size'),actual=('y','mean'),forecast=('f','mean'),
            error=('loss','mean'),baseline_error=('constant','mean'),price_error=('price','mean'))
        a,b=g.f.rank(),g.y.rank()
        a-=a.groupby(frame.date).transform('mean')
        b-=b.groupby(frame.date).transform('mean')
        dot=lambda a,b:(a*b).groupby(frame.date).sum()
        m['rank_ic']=dot(a,b)/np.sqrt(dot(a,a)*dot(b,b)).replace(0,np.nan)
        m['model']=o.model
        mstats.append(m.reset_index())
        bucket=np.minimum(9,np.floor(f*10).astype(int))
        cal=frame.groupby(bucket).agg(n=('y','size'),actual=('y','mean'),predicted=('f','mean'))
        cal['decile']=cal.index
        cal['model']=o.model
        bins.append(cal)
        info=dict(model=o.model,title=o.title,method=o.method,target=o.target,loss='brier',role=o.role,
                calibration_error=float(np.average(abs(cal.actual-cal.predicted),weights=cal.n)))
        for first,prefix in [(2011,''),(2021,'recent_')]:
            q=frame[frame.year>=first]
            count=int(year.ge(first).sum())
            err=q.loss.mean()
            stats=dict(scored=count,paired=len(q),unavailable=count-len(q),error=err,
                       baseline_error=q.constant.mean(),skill=1-err/q.constant.mean(),price_error=q.price.mean(),
                       incremental=1-err/q.price.mean(),mean_monthly_ic=m.loc[m.year>=first,'rank_ic'].mean(),
                       accuracy=((q.f>=.5)==q.y).mean(),observed=q.y.mean(),predicted=q.f.mean())
            info.update({prefix+k:v for k,v in stats.items()})
        records.append(info)
    return pd.DataFrame(records),pd.concat(bins,ignore_index=True),pd.concat(mstats,ignore_index=True)


def run():
    OUT.mkdir(parents=True,exist_ok=True)
    lock=design()
    with tempfile.TemporaryDirectory(prefix='.work-',dir=OUT) as folder:
        work=Path(folder)
        path=work/'design.json'
        path.write_text(json.dumps(lock,indent=2)+'\n')
        persist(path,OUT/'design.json')
        print('Locked',digest(path),flush=True)
        scores,raw,folds,features,z=build(data(),verbose=True)
        check(len(scores)==88090 and len(folds)==600 and len(OBJECTIVES)==40,'Incomplete model results')
        check(not scores[MODEL_NAMES].T.duplicated().any(),'Duplicate rankings')
        diag,cal,rel=diagnostics(raw,folds,z)
        for name,df in [('scores',scores),('predictions',raw)]:
            df.to_parquet(work/(name+'.parquet'),index=False,compression='zstd')
        for name,df in [('training',folds),('diagnostics',diag),('calibration',cal),('reliability',rel)]:
            df.to_csv(work/(name+'.csv'),index=False)
        check(lock==design(),'Source drift')
        meta=dict(**lock,features=features,observations=len(scores),
            artifacts={p.name:digest(p) for p in sorted(work.iterdir())})
        (work/'manifest.json').write_text(json.dumps(meta,indent=2)+'\n')
        for p in sorted(work.iterdir(),key=lambda p:p.name=='manifest.json'):persist(p,OUT/p.name)
        print('Matches',diag.paired.sum(),'Beat constant',sum(diag.skill>0),'Beat linear base',sum(diag.incremental>0))

if __name__=='__main__':run()
