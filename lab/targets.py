"""Three distinct, pre-specified one-year targets, with time-separated calibration."""
from collections import Counter
import json
from lab.learn import inputs,START
from lab.walk import D,R,digest
from lab.target_data import OUT,KEYS,data
from lab.features import guard
import joblib
import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier,LGBMRegressor
from sklearn.linear_model import LogisticRegression
from threadpoolctl import threadpool_limits

PROTOCOL=D.parent/'target_protocol.json'
P=json.loads(PROTOCOL.read_text())
HEADS=['beat_prob','upside','downside']
FEATURES=json.loads((D.parent/'walk_protocol.json').read_text())['features']

def matrix(panel):
    guard(panel)
    # Explicit whitelist excludes classification dates, subsequent exits and labels.
    x=inputs(panel)[FEATURES]
    if not np.isfinite(x.to_numpy()).all():raise ValueError('Incomplete features')
    return x

def fit_mask(z,cut):
    """Take the latest 108 fully matured monthly cohorts, purging the horizon."""
    if z.duplicated(KEYS).any():raise ValueError('Duplicate labels')
    eligible=(z.date>=START)&z.end.notna()&(z.end<cut)&(z.date<cut)
    days=sorted(z.loc[eligible,'date'].unique())[-P['training_months']:]
    if len(days)<P['min_training_months']:raise ValueError('Not enough training history')
    mask=eligible&z.date.isin(days)&(z.available<cut)
    if (z.loc[mask,'entry']>=z.loc[mask,'end']).any():raise ValueError('Invalid target horizon')
    return mask

def logit(values):
    v=np.clip(np.asarray(values,dtype=float),1e-5,1-1e-5)
    return (np.log(v)-np.log1p(-v)).reshape(-1,1)

def calibrate(prior,cut):
    """Calibrate on genuinely earlier annual predictions and their known outcomes."""
    if prior.empty:return None,[]
    valid=prior[(prior.end<cut)&(prior.available<cut)&prior.beat.notna()]
    years=sorted(valid.year.unique())[-P['calibration_folds']:]
    if len(years)<P['calibration_folds']:return None,[]
    pool=valid[valid.year.isin(years)]
    if pool.date.max()>=cut or pool.end.max()>=cut:raise ValueError('Calibration leakage')
    # Platt scaling. Penalization prevents very steep slopes.
    reg=LogisticRegression(C=.25,max_iter=500).fit(logit(pool.raw_prob),pool.beat)
    return reg,[int(y) for y in years]

def fit(x,z,cut,prior):
    mask=fit_mask(z,cut)
    valid=mask&z.total.notna()&z.beat.notna()
    risk=mask&z.loss.notna()
    if not x.index.equals(z.index):raise ValueError('Sample mismatch')
    if not valid.any() or not risk.any():raise ValueError('Empty training window')
    pars=P['lightgbm']
    q=P['thresholds']['upside_quantile']
    beat=LGBMClassifier(objective='binary',**pars).fit(x.loc[valid],z.loc[valid,'beat'])
    high=LGBMRegressor(objective='quantile',alpha=q,**pars).fit(x.loc[valid],z.loc[valid,'total'])
    draw=LGBMRegressor(objective='regression',**pars).fit(x.loc[risk],z.loc[risk,'loss'])
    cal,years=calibrate(prior,cut)
    summary=dict(cutoff=cut,first=z.loc[mask,'date'].min(),last=z.loc[mask,'date'].max(),
        months=int(z.loc[mask,'date'].nunique()),through=z.loc[mask,'end'].max(),
        available=z.loc[mask,'available'].max(),terminal_rows=int(valid.sum()),risk_rows=int(risk.sum()),
        terminal_missing=int((mask&~valid).sum()),risk_missing=int((mask&~risk).sum()),
        calibration_years=years,beat_base=float(z.loc[valid,'beat'].mean()),
        upside_base=float(z.loc[valid,'total'].quantile(q)),downside_base=float(z.loc[risk,'loss'].mean()))
    if max(summary['through'],summary['available'])>=cut:raise ValueError('Noncausal fit')
    return dict(beat=beat,high=high,draw=draw,calibrator=cal,summary=summary,
                protocol=P,features=list(x))

def select(g,score='score'):
    if g.ticker.duplicated().any() or g.date.nunique()!=1:raise ValueError('Need a single unique decision')
    if not np.isfinite(g[score]).all():raise ValueError('Missing score')
    chosen=pd.Series(np.nan,index=g.index)
    groups,issuers=Counter(),set()
    for idx,row in g.sort_values([score,'ticker'],ascending=[False,True]).iterrows():
        if pd.isna(row.issuer_id) or pd.isna(row.security_id) or not row.issuer_id or not row.security_id:continue
        if str(row.issuer_id).startswith('UNKNOWN:') or str(row.security_id).startswith('UNKNOWN:'):continue
        if row.issuer_id in issuers or groups[row.sector]>=P['max_per_industry']:continue
        issuers.add(row.issuer_id)
        groups[row.sector]+=1
        chosen[idx]=len(issuers)
        if len(issuers)==P['size']:break
    if chosen.count()!=P['size'] or chosen.count()>20:raise ValueError('Portfolio size violation')
    return chosen

def predict(group,x,bundle):
    if not group.index.equals(x.index) or list(x)!=bundle['features'] or bundle['protocol']!=P:
        raise ValueError('Forecast schema or rules changed')
    if group.date.min()<bundle['summary']['cutoff']:raise ValueError('Scoring before fit')
    keep=['date','entry','ticker','name','issuer_id','security_id','historical_sector','classification_date',
          'filing_date','news_date','accession']
    frame=group[keep].copy().rename(columns={'historical_sector':'sector'})
    frame.sector=frame.sector.fillna('Unknown')
    classified=frame.classification_date.notna()
    if (frame.loc[classified,'classification_date']>frame.loc[classified,'date']).any():
        raise ValueError('Forward classification')
    frame['raw_prob']=bundle['beat'].predict_proba(x)[:,1]
    cal=bundle['calibrator']
    frame['beat_prob']=frame.raw_prob if cal is None else cal.predict_proba(logit(frame.raw_prob))[:,1]
    frame['upside']=np.maximum(-1.,bundle['high'].predict(x))
    frame['downside']=np.clip(bundle['draw'].predict(x),0.,1.)
    if not np.isfinite(frame[HEADS].to_numpy()).all():raise ValueError('Nonfinite prediction')
    weighted=P['score_weights']
    frame['score']=100*sum(weighted[k]*frame[k].rank(pct=True,ascending=(k!='downside')) for k in HEADS)
    frame['selected_rank']=select(frame)
    return frame

def paper_predictions(panel):
    """Use only the frozen artifact, dated roster, and the live decision's information."""
    from lab.identity import identity
    from lab.prepare_paper import SIGNAL,ENTRY
    if set(panel.date)!={SIGNAL} or set(panel.entry)!={ENTRY}:raise ValueError('Invalid paper signal')
    if len(panel)<450:raise ValueError('Too few live candidates')
    live=identity(panel)
    bundle=joblib.load(OUT/'model-2027.joblib')
    return predict(live,matrix(live),bundle)

def sources():
    from lab.walk import SOURCES
    names=[D/f for f in SOURCES]+list(D.glob('identity*'))+list(D.glob('exit_*'))
    return {f.name:digest(f) for f in names if f.is_file()}

def train():
    from lab.prepare_paper import SIGNAL,OBSERVED
    if (OUT/'paper/manifest.json').exists():
        raise FileExistsError('Sealed paper experiment. Reproduce in an independent clean directory.')
    hashes=sources()
    p,z,roster,links=data()
    x=matrix(p)
    if not p[KEYS].equals(z[KEYS]):raise ValueError('Targets and features differ')
    links.to_csv(OUT/'continuity.csv',index=False)
    z.to_parquet(OUT/'outcomes.parquet',index=False,compression='zstd')
    reports,predictions,fixed,prior=[],[],[],pd.DataFrame()
    for year in range(P['first_fold'],P['paper_year']+1):
        future=year==P['paper_year']
        date=SIGNAL if future else p.loc[p.date.str.startswith(f'{year-1}-12'),'date'].unique().item()
        # Freeze the prospective model before the December signal. Never require a future row.
        cut=OBSERVED if future else date
        fitted=fit(x,z,cut,prior)
        path=OUT/f'model-{year}.joblib'
        joblib.dump(fitted,path,compress=3)
        row=dict(year=year,signal=date,model_sha256=digest(path),**fitted['summary'])
        print(year,row['through'],row['terminal_rows'],row['risk_rows'],row['calibration_years'],flush=True)
        reports.append(row)
        if future:continue
        test=p.date==date
        xt=x.loc[test]
        subset=p.loc[test]
        frame=predict(subset,xt,fitted).assign(year=year)
        # Predictions precede the join to outcomes. Nothing below alters orders.
        predictions.append(frame)
        truths=z.loc[test,['end','available','beat']]
        historical=frame[['date','year','raw_prob']].join(truths)
        prior=pd.concat([prior,historical],ignore_index=True)
        if year==P['first_test']:frozen=fitted
        if year>=P['first_test']:fixed.append(predict(subset,xt,frozen).assign(year=year))
        row.update(members=int((roster.date==date).sum()),eligible=len(frame),
            classified=int((frame.sector!='Unknown').sum()),
            identifiers=int(frame.security_id.nunique()))
    if hashes!=sources():raise ValueError('An input changed during training')
    pd.concat(predictions).to_parquet(OUT/'rolling.parquet',index=False)
    pd.concat(fixed).to_parquet(OUT/'fixed.parquet',index=False)
    pd.DataFrame(reports).to_csv(OUT/'fits.csv',index=False)
    artifacts={name:digest(OUT/name) for name in ['outcomes.parquet','rolling.parquet','fixed.parquet','fits.csv','continuity.csv']}
    (OUT/'manifest.json').write_text(json.dumps(dict(sources=hashes,artifacts=artifacts,protocol_sha256=digest(PROTOCOL),
                fits=reports),indent=2,allow_nan=False))
if __name__=='__main__':
    with threadpool_limits(limits=1,user_api='blas'):train()
