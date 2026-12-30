"""Phase 4 annual forecasters. Run python -B -m phase4.ml, no account data needed."""
from dataclasses import asdict, dataclass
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
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from phase2 import ml as prior
from phase3 import ml as lib
from phase3.ml import Model, check, digest, CORE, MARKET, INPUT, YEARS, KEYS

BASE = Path(__file__).resolve().parent
ROOT = BASE.parent
OUT = BASE/'models'
GATES = ('trend','stress','inflation','industrial','rebound','breadth')


@dataclass(frozen=True)
class Policy(Model):
    gate: str = ''


OBJECTIVES = (
    *(Policy(f'm{i:02}', (3,), f'Quarterly excess with a {gate} gate', 'experts', 'stocks', gate=gate)
      for i,gate in enumerate(GATES,1)),
    Policy('m07',(3,6),'Durable sector leadership','classifier','peer'),
    Policy('m08',(6,),'Six-month beta-neutral strength','ridge','peer'),
    Policy('m09',(1,3,6),'Resilient compounding','boost','stocks'),
    Policy('m10',(1,3,6),'Steady relative acceleration','logistic','turn'),
    Policy('m11',(6,),'Cash-flow-backed winners','logistic','balance',weight='covered'),
    Policy('m12',(3,6),'Conservative upside','quantile','stocks',.35),
    Policy('m13',(1,3),'Near-term tail loss','quantile','turn',.05),
    Policy('m14',(1,),'Avoid a peer collapse','classifier','peer'),
    Policy('m15',(1,3),'Avoid repeated relative weakness','logistic','turn'),
    Policy('m16',(1,3,6),'Limit drawdowns after a gain','ridge','turn'),
    Policy('m17',(1,3),'Avoid adverse reversals','classifier','turn',weight='leaders'),
    Policy('m18',(1,),'Regret from holding rather than selling','boost','stocks'),
    Policy('m19',(1,),'Fast recovery from a pullback','logistic','turn',weight='pullback'),
    Policy('m20',(1,3),'Durable rebound versus SPY','classifier','turn',weight='pullback'),
    Policy('m21',(1,3),'Catch-up versus industry peers','ridge','peer',weight='lagging'),
    Policy('m22',(1,3),'Positive second leg','boost','turn',weight='pullback'),
    Policy('m23',(1,3),'Profit above round-trip friction','logistic','balance',weight='pullback'),
    Policy('m24',(1,3,6),'Recovery without relapse','classifier','stocks',weight='pullback'),
    Policy('m25',(1,3,6),'Downside budget','boost','stocks'),
    Policy('m26',(1,3,6),'Return rank floor','ridge','peer'),
    Policy('m27',(3,6),'Conditional industry tail','quantile','peer',.15),
    Policy('m28',(1,3),'Volatility-scaled alpha','ridge','turn'),
    Policy('m29',(1,3,6),'Persistence versus peers','logistic','peer'),
    Policy('m30',(1,3,6),'Asymmetric return utility','boost','balance'),
)
MODEL_NAMES = [o.model for o in OBJECTIVES]


def predictors(z):
    """All matrices use only same-day features, with no future labels or global scaling."""
    fundamentals = ['x_f_asset_growth','x_f_cashflow_assets','x_f_earnings_accel',
        'x_f_sales_accel','x_f_cash_assets','x_f_operating_margin','x_f_filing_age',
        'x_missing_f_roa','x_v_book_float','x_missing_v_book_float']
    price = ['x_ma50','x_ma200','x_pull','x_ret5','x_vol21','x_ind21','x_cross']
    stock = z[CORE+price+fundamentals]
    peer = stock-stock.groupby([z.date,z.sector],sort=False).transform('mean')
    turn = z[CORE+price].copy()
    turn['velocity'] = z.x_ret5-z.x_ret21
    turn['recovery'] = (z.x_ret5-.5)*(.5-z.x_pull)
    turn['vol_jump'] = (z.x_vol21-.5)*(.5-z.x_ret21)
    turn['inflection'] = (z.x_ind21-.5)*(.5-z.x_indmom)
    turn['panic'] = (z.x_beta-.5)*(.5-z.x_breadth)
    turn['momentum_failure'] = (z.x_mom-.5)*(.5-z.x_ma50)
    tables = dict(stocks=stock,turn=turn,balance=z[CORE+fundamentals],
                  peer=peer.add_prefix('peer_'),market=z[MARKET])
    arrays={k:np.ascontiguousarray(a.to_numpy(float)) for k,a in tables.items()}
    check(all(np.isfinite(a).all() for a in arrays.values()),'Feature array not finite')
    return arrays,{k:list(a) for k,a in tables.items()}


def response(o,t):
    """Every response is high = desirable. All operands must have matured before fit."""
    r=lambda h:t[f'y_ret{h}']
    s=lambda h:t[f'y_spy{h}']
    e=lambda h:r(h)-s(h)
    peer=lambda h:r(h)-r(h).groupby([t.date,t.sector]).transform('median')
    band=lambda h:r(h).groupby([t.date,t.sector]).rank(pct=True)
    beta=lambda h:r(h)-t.beta.clip(-1,3)*s(h)
    def leg(h,g):
        return (np.log1p(r(h).clip(lower=-.999))-np.log1p(r(g).clip(lower=-.999))).clip(-1,1)
    def pack(fn):
        return pd.concat([fn(h) for h in o.horizons],axis=1)
    def acceleration():
        excess=lambda h:np.log1p(r(h).clip(lower=-.999))-np.log1p(s(h))
        a,b,c=excess(1),excess(3),excess(6)
        return (a<(b-a)/2)&((b-a)/2<(c-b)/3)
    def protect():
        # Only penalize losses after a prior positive checkpoint.
        a=leg(3,1).where(r(1)>0,0)
        b=leg(6,1).where(r(1)>0,0)
        c=leg(6,3).where(r(3)>0,0)
        return np.minimum(np.minimum(a,b),c).clip(upper=0)
    def budget(h):
        return (r(h)/(t.downvol.clip(lower=.07)*np.sqrt(h/12))).clip(-4,0)
    if o.gate:return e(3).clip(-.5,.5).to_numpy()
    y={
        'm07':lambda:(band(3)>.7)&(band(6)>.7),
        'm08':lambda:beta(6).clip(-.5,.5),
        'm09':lambda:(np.log1p(r(6).clip(lower=-.999)).clip(-1,1)
                     +pack(r).min(axis=1).clip(-.5,0)),
        'm10':acceleration,
        'm11':lambda:(r(6)>.002)&(peer(6)>.05),
        'm12':lambda:np.minimum(e(3),e(6)).clip(upper=.3),
        'm13':lambda:np.minimum(r(1),r(3)),
        'm14':lambda:peer(1)>-.08,
        'm15':lambda:(e(1)>=0)|(leg(3,1)>=np.log1p(s(3))-np.log1p(s(1))),
        'm16':protect,
        'm17':lambda:~((e(1)>.02)&(leg(3,1)<-.05)),
        'm18':lambda:((r(1)+.002).clip(-.5,0))**3,
        'm19':lambda:r(1)>.02,
        'm20':lambda:(e(1)>0)&(e(3)>.02),
        'm21':lambda:((peer(1)+peer(3))/2).clip(-.5,.5),
        'm22':lambda:leg(3,1).clip(0,.5),
        'm23':lambda:np.minimum(r(1),r(3))>.002,
        'm24':lambda:(r(1)>.002)&(leg(3,1)>0)&(leg(6,3)>0),
        'm25':lambda:pack(budget).mean(axis=1),
        'm26':lambda:pack(lambda h:r(h).groupby(t.date).rank(pct=True)).min(axis=1),
        'm27':lambda:np.minimum(peer(3),peer(6)),
        'm28':lambda:((beta(1)+beta(3))/(t.vol126.clip(lower=.1)*.8)).clip(-3,3),
        'm29':lambda:pack(peer).min(axis=1)>.002,
        'm30':lambda:pack(lambda h:r(h).clip(0,.3)+2*r(h).clip(-.5,0)).mean(axis=1),
    }[o.model]().to_numpy(float)
    check(np.isfinite(y).all(),'Bad response '+o.model)
    return y


def weights(o,t):
    w=lib.weights(o,t)
    if o.weight=='lagging':w*=np.where(t.x_ind21<.25,4.,1.)
    if o.weight=='pullback':w*=np.where(t.pull<-.05,4.,1.)
    if o.weight=='covered':w*=np.where((t.x_f_cashflow_assets>.5)&(t.x_v_cashflow_float>.5),4.,1.)
    return w/w.mean()


def conditions(z):
    """One row per month. Gate labels use observations at the next three signals."""
    frame=z.groupby('date',sort=True)[MARKET]
    check(frame.nunique().eq(1).all().all(),'Inconsistent monthly state')
    x=frame.first()
    # Smooth rather than discrete states, with a bounded training weight even in the first year.
    clip=lambda a:a.clip(0,1)
    state=pd.DataFrame(dict(
        trend=clip(.5+x.x_market/.2),
        stress=clip((x.x_vix-.12)/.25),
        inflation=clip(x.x_cpi/.05),
        industrial=clip(.5-x.x_production/.10),
        rebound=clip(x.x_spy63/.15)*clip(-x.x_spydd/.05),
        breadth=1-x.x_breadth))
    future=(state.shift(-1)+state.shift(-2)+state.shift(-3))/3
    known=x.index.to_series().shift(-3)
    return x,future,known


def experts(o,t,X,y,w,test,cut,states):
    """Annual market-gated model. Market training has only one sample per month."""
    x,future,known=states
    d=t.date.drop_duplicates()
    query=test.date.drop_duplicates()
    check(known.loc[d].lt(cut).all() and
          (t.date.map(known)<t.y_end3).all(),'Unpurged market regime')
    y_gate=future.loc[d,o.gate].to_numpy()
    check(np.isfinite(y_gate).all() and np.ptp(y_gate)>0,'Insufficient gate responses')
    scale=StandardScaler().fit(x.loc[d])
    gate=Ridge(alpha=len(d)*.5,solver='cholesky').fit(scale.transform(x.loc[d]),y_gate)
    q=pd.Series(gate.predict(scale.transform(x.loc[query])).clip(0,1),index=query)
    mass=test.date.map(q).to_numpy()
    load=t.date.map(future[o.gate]).to_numpy()
    def expert(tilt):
        a=w*tilt
        return lib.linear(X[t.index],y,X[test.index],a/a.mean())
    pred=mass*expert(.1+load)+(1-mass)*expert(1.1-load)
    pooled=expert(1.)
    meta=pd.DataFrame(dict(model=o.model,gate=o.gate,cutoff=cut,
        latest_gate_label=known.loc[d].max(),training_months=len(d),
        baseline=y_gate.mean(),predicted=q)).reset_index()
    return pred,pooled,meta


def build(frame,years=YEARS,objectives=OBJECTIVES,verbose=False):
    z=frame.sort_values(KEYS).reset_index(drop=True)
    prior.validate(z)
    X,features=predictors(z)
    states=conditions(z)
    cols=KEYS+['entry','sector','x_mom','x_ind21','x_f_cashflow_assets','x_v_cashflow_float',
               'pull','beta','vol126','downvol']+[k for k in z if k.startswith('y_')]
    z=z[cols]
    folds=[]
    gates=[]
    predictions=[]
    pooled=[]
    with threadpool_limits(limits=1),warnings.catch_warnings():
        warnings.simplefilter('error',ConvergenceWarning)
        for year in years:
            mask=z.date.str[:7].between(f'{year-1}-12',f'{year}-11')
            test=z.loc[mask]
            cut=test.date.iloc[0]
            check(cut[:7]==f'{year-1}-12' and test.date.nunique()==12,'Bad test calendar')
            raw=test[KEYS].copy()
            baseline=test[KEYS].copy()
            ready={}
            for o in objectives:
                if o.horizons not in ready:
                    ok,n=prior.cohort(z,o.horizons,cut)
                    check(not (ok&mask).any(),'Overlapping fit and forecast')
                    ready[o.horizons]=z[ok],n
                t,n=ready[o.horizons]
                y=response(o,t)
                w=weights(o,t)
                x=X[o.features]
                end=max(t[f'y_end{h}'].max() for h in o.horizons)
                available=max(t[f'y_known{h}'].max() for h in o.horizons)
                check(6<=n<=108 and len(np.unique(y))>1 and
                      max(available,end,t.entry.max(),t.date.max())<cut,'Insufficient mature targets')
                if o.gate:
                    pred,common,gate=experts(o,t,x,y,w,test,cut,states)
                    if 'pooled' not in baseline:baseline['pooled']=common
                    else:check(np.array_equal(baseline.pooled,common),'Inconsistent pooled fit')
                    gates.append(gate)
                else:
                    pred=lib.estimate(o,t,x[t.index],y,x[test.index],w)
                check(pred.shape==(len(test),) and np.isfinite(pred).all(),'Invalid forecast')
                raw[o.model]=pred
                folds.append(dict(model=o.model,year=year,cutoff=cut,months=n,eligible_rows=len(y),
                    earliest=t.date.min(),latest=t.date.max(),latest_end=end,available=available,
                    observations=len(test),loss=o.loss,baseline=float(np.quantile(y,o.quantile)
                    if o.quantile else y.mean()),status='fitted',trained_rows=len(y)))
            predictions.append(raw)
            pooled.append(baseline)
            if verbose:print(year,len(test),'stocks across 12 signals',len(objectives),'policies',flush=True)
    raw=pd.concat(predictions)
    models=[o.model for o in objectives]
    scores=raw[KEYS].join(raw.groupby('date')[models].rank(pct=True))
    check(scores[models].gt(0).all().all() and scores[models].le(1).all().all(),'Invalid score')
    check(all(scores.groupby('date')[models].nunique().min()>1),'No differentiation')
    truth=z.loc[raw.index].reset_index(drop=True)
    return (scores.reset_index(drop=True),raw.reset_index(drop=True),pd.DataFrame(folds),features,
            truth,pd.concat(gates,ignore_index=True) if gates else pd.DataFrame(),
            pd.concat(pooled,ignore_index=True),states)


def diagnostics(raw,folds,z,gates,pooled,states,objectives=OBJECTIVES):
    """Only after emitting every prediction, score observed outcomes through 2025."""
    check(z[KEYS].equals(raw[KEYS]) and z[KEYS].equals(pooled[KEYS]),'Prediction order')
    _,future,known=states
    gates=gates.copy()
    gates['known']=gates.date.map(known)
    gates['observed']=np.nan
    rows=[]
    monthly=[]
    year=z.date.str[:4].astype(int)+z.date.str[5:7].eq('12').astype(int)
    for o in objectives:
        ok=prior.eligible(z,o.horizons,'2026-01-01')
        valid=z.loc[ok]
        y=response(o,valid)
        forecast=raw.loc[ok,o.model].to_numpy()
        base=year[ok].map(folds[folds.model==o.model].set_index('year').baseline).to_numpy()
        check(np.isfinite(base).all(),'Missing training-only baseline')
        block=pd.DataFrame(dict(date=valid.date,year=year[ok],actual=y,forecast=forecast,
             error=prior.loss(o,forecast,y),baseline_error=prior.loss(o,base,y)))
        agg=block.groupby('date')
        a,b=agg.forecast.rank(),agg.actual.rank()
        a-=a.groupby(block.date).transform('mean')
        b-=b.groupby(block.date).transform('mean')
        denom=np.sqrt((a*a).groupby(block.date).sum()*(b*b).groupby(block.date).sum())
        mc=agg.agg(year=('year','first'),n=('year','size'),actual=('actual','mean'),
                forecast=('forecast','mean'),error=('error','mean'),baseline_error=('baseline_error','mean'))
        mc['rank_ic']=(a*b).groupby(block.date).sum()/denom.replace(0,np.nan)
        mc['model']=o.model
        monthly.append(mc.reset_index())
        record=dict(model=o.model,target=o.target,method=o.method,features=o.features,loss=o.loss)
        for first,prefix in ((2011,''),(2021,'recent_')):
            section=block[block.year>=first]
            count=int(year.ge(first).sum())
            perf=mc[mc.year>=first]
            err=section.error.mean()
            ref=section.baseline_error.mean()
            record.update({prefix+k:v for k,v in dict(scored=count,paired=len(section),
                unavailable=count-len(section),error=err,baseline_error=ref,skill=1-err/ref,
                months=len(perf),mean_monthly_ic=perf.rank_ic.mean(),ic_months=perf.rank_ic.count()).items()})
        if o.gate:
            select=gates.model==o.model
            gates.loc[select,'observed']=gates.loc[select,'date'].map(future[o.gate])
            g=gates.loc[select].dropna(subset=['observed'])
            held=prior.loss(o,pooled.loc[ok,'pooled'].to_numpy(),y)
            record.update(pooled_error=held.mean(),skill_vs_pooled=1-record['error']/held.mean(),
                gate_pairs=len(g),gate_error=((g.observed-g.predicted)**2).mean(),
                gate_baseline_error=((g.observed-g.baseline)**2).mean())
        rows.append(record)
    return pd.DataFrame(rows),pd.concat(monthly,ignore_index=True),gates


def sources():
    files=(INPUT,BASE/'ml.py',ROOT/'phase2/ml.py',ROOT/'phase3/ml.py',ROOT/'phase2/inputs.py')
    return {str(p.relative_to(ROOT)):digest(p) for p in files}


def design():
    return dict(source=sources(),models=[asdict(o) for o in OBJECTIVES],min_months=6,max_months=108,
        period=[2011,2025],annual_fit='December signal, strict outcome availability before signal',
        scoring='Mean observable row loss through 2025 against a constant from the same purged training cohort. '
                'For gate models additionally compare to a single shared ridge. Rank IC by signal month.',
        environment=dict(python=platform.python_version(),numpy=np.__version__,pandas=pd.__version__,
                         sklearn=sklearn.__version__,lightgbm=lgb.__version__))


def persist(temp,destination):
    try:os.link(temp,destination)
    except FileExistsError:
        check(temp.read_bytes()==destination.read_bytes(),f'Divergence in {destination}. Keep the original.')


def run():
    OUT.mkdir(parents=True,exist_ok=True)
    locked=design()
    with tempfile.TemporaryDirectory(dir=OUT) as temp:
        work=Path(temp)
        who=work/'design.json'
        who.write_text(json.dumps(locked,indent=2)+'\n')
        persist(who,OUT/'design.json')
        print('Locked ML design',digest(who),flush=True)
        scores,raw,folds,features,truth,gates,pooled,states=build(pd.read_parquet(INPUT),verbose=True)
        summary,monthly,gates=diagnostics(raw,folds,truth,gates,pooled,states)
        check(locked==design(),'Training source changed')
        check(len(scores)==88090 and len(folds)==450 and len(gates)==1080,'Incomplete study')
        check(not scores[MODEL_NAMES].T.duplicated().any(),'Duplicate model ranks')
        for name,table in [('scores',scores),('predictions',raw),('pooled',pooled)]:
            table.to_parquet(work/(name+'.parquet'),index=False,compression='zstd')
        for name,table in [('training',folds),('diagnostics',summary),('reliability',monthly),('gates',gates)]:
            table.to_csv(work/(name+'.csv'),index=False)
        manifest=dict(**locked,features=features,observations=len(scores),
            artifacts={p.name:digest(p) for p in sorted(work.iterdir())})
        (work/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
        for p in sorted(work.iterdir(),key=lambda p:p.name=='manifest.json'):
            persist(p,OUT/p.name)
    print('Forecast rows',len(scores),'annual fits',len(folds),'matched outcomes',summary.paired.sum())


if __name__=='__main__':run()
