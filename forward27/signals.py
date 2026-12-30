"""Pure B–E decision rules. Only the runner is allowed to record a decision.

python -B -m forward27.signals prepares the fixed regression coefficients.
This command has no live data access and never ranks future candidates.
"""
from collections import Counter
from pathlib import Path
import hashlib
import json
import os
import tempfile

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from lab.identity import identity
from phase2.inputs import features

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
FIXED=ROOT/'lab/paper/inputs'
MODEL=HERE/'fit/ml14.json'
DATA=ROOT/'phase2/inputs.parquet'
SNAPSHOT='2026-12-27'
OPEN='2026-12-30'
CUTOFF='2026-01-01'
MARKET=['SPY','^VIX','^TNX','^IRX']
ROSTER_SIZE=503


def require(value,message):
    if not value:
        raise ValueError(message)


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def fit():
    """Fit Phase 2's ridge objective on 108 prior, fully observed monthly cohorts."""
    from phase2 import ml
    z=pd.read_parquet(DATA).sort_values(['date','ticker']).reset_index(drop=True)
    columns=ml.validate(z)
    objective=next(x for x in ml.OBJECTIVES if x.model=='ml14')
    valid,months=ml.cohort(z,objective.horizons,CUTOFF)
    t=z.loc[valid]
    require(months==108 and len(columns)==54 and objective.horizons==(6,), 'Unexpected design')
    require(all(t[c].lt(CUTOFF).all() for c in ['date','entry','y_known6','y_end6']),
            'Late outcome')
    X=np.ascontiguousarray(t[columns].to_numpy(float))
    y=ml.response(objective,t)
    with threadpool_limits(limits=1):
        pipe=ml.estimator(objective).fit(X,y)
        scale,ridge=pipe.steps[0][1],pipe.steps[1][1]
        model=dict(model='ml14',target=objective.target,cutoffExclusive=CUTOFF,
            months=months,rows=len(t),earliest=t.date.min(),latest=t.date.max(),
            lastEnd=t.y_end6.max(),lastKnown=t.y_known6.max(),
            data=digest(DATA),trainingSource=digest(ROOT/'phase2/ml.py'),
            columns=columns,mean=scale.mean_.tolist(),scale=scale.scale_.tolist(),
            coef=ridge.coef_.tolist(),intercept=float(ridge.intercept_),alpha=float(ridge.alpha))
        np.testing.assert_allclose(predict(t,model),pipe.predict(X),atol=1e-12,rtol=1e-12)
    return model


def prepare():
    """An identical rebuild is a no-op. Never replace a fitted model."""
    model=fit()
    data=(json.dumps(model,allow_nan=False,indent=2,sort_keys=True)+'\n').encode()
    MODEL.parent.mkdir(exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=MODEL.parent,delete=False) as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    try:
        try:
            os.link(f.name,MODEL)
        except FileExistsError:
            require(data==MODEL.read_bytes(),'Refusing to replace a different model.')
    finally:
        os.unlink(f.name)
    print({k:model[k] for k in ['model','months','rows','earliest','latest','lastEnd','lastKnown']})
    print('Stored model',digest(MODEL))


def predict(rows,model):
    """Linear predictor in standardized feature units, stored as plain data."""
    columns=model['columns']
    require(len(columns)==54 and len(set(columns))==54 and
            all(c.startswith('x_') for c in columns), 'Unexpected model inputs')
    X=rows[columns].to_numpy(float)
    scale=np.asarray(model['scale'])
    require((scale>0).all() and np.isfinite(scale).all(),'Invalid scale')
    with threadpool_limits(limits=1):
        predicted=((X-model['mean'])/scale)@model['coef']+model['intercept']
    require(np.isfinite(predicted).all(),'Non-finite prediction')
    return predicted


MODEL_HASH='3139bf6a1bcc8ecd571a2c0dd47e640929d19c3de7ad9b0ed300b5bebe954955'


def snapshot(name):
    frame=pd.read_csv(FIXED/(name+'.csv'))
    require(set(frame.date)=={SNAPSHOT}, 'Wrong observation date')
    return frame


def universe():
    stocks=snapshot('roster')
    require(len(stocks)==ROSTER_SIZE and stocks.ticker.is_unique and
            stocks.ticker.notna().all() and stocks.start_date.le(SNAPSHOT).all(),
            'Invalid stock roster')
    return stocks.ticker.tolist()


def context(signal):
    """Resolve identifiers at the snapshot, not at a later analysis date."""
    stocks=identity(snapshot('roster').drop(columns=['sector','entry'])).rename(
        columns={'issuer_id':'issuer','security_id':'security','historical_sector':'sector'})
    require(stocks.security.is_unique and stocks.identity_status.eq('sec').all(),
            'Missing or duplicate security mapping')
    rows=stocks.merge(snapshot('financials'),on=['date','ticker'],validate='1:1')
    rows=rows.merge(snapshot('news'),on=['date','ticker'],validate='1:1')
    rows=rows.merge(snapshot('macro'),on='date',validate='m:1')
    require(len(rows)==ROSTER_SIZE and set(rows.ticker)==set(universe()), 'Incomplete stock panel')
    for c in ['filing_date','classification_date','news_date']:
        lag=(pd.Timestamp(SNAPSHOT)-pd.to_datetime(rows[c])).dt.days
        require(lag.dropna().ge(2).all(), 'Unlagged '+c)
    for c in ['production','payroll','cpi','unemployment']:
        require(rows[c+'_screen'].le(SNAPSHOT).all(), 'Unlagged macro series')
    rows.loc[rows.news_date.isna()|(rows.news_date<rows.start_date),'n_tone']=np.nan
    rows['date']=signal
    return rows


def ranking(px,signal):
    """Only labeled trailing observations available by the signal close may enter."""
    require(px.index.is_unique and px.index.is_monotonic_increasing and
            len(px)>=253 and px.index[-1]==signal and px.columns.is_unique,
            'Expected trailing quotes ending exactly on the signal')
    rows=context(signal)
    required=list(rows.ticker)+MARKET
    require(set(required)<=set(px.columns),'Incomplete quote response set')
    past=px.loc[:,required].tail(253).astype(float)
    require(np.isfinite(past.SPY).all() and (past.SPY>0).all() and
            np.isfinite(past.loc[signal,MARKET]).all() and not np.isinf(past.to_numpy()).any(),
            'Missing benchmark, macro or invalid price')
    good=past[rows.ticker].gt(0).all()
    require(good.sum()>=450,'Insufficient full-history coverage')
    q=features(rows,past).sort_values('ticker').reset_index(drop=True)
    require(len(q)==good.sum(),'Mismatched eligibility')
    require(digest(MODEL)==MODEL_HASH,'Changed frozen downside model')
    model=json.loads(MODEL.read_text())
    q['ml14']=pd.Series(predict(q,model)).rank(pct=True)
    q['momentum']=q.x_mom
    q['growth']=q.x_f_sales_yoy
    q['cashflow']=(q.x_v_cashflow_float+1-q.x_f_accruals)/2
    return q


def choose(q,book,budget,seen,allow=None):
    criterion={'B':'momentum','C':'momentum','D':'cashflow','E':'growth'}[book]
    size=8 if book=='C' else 12
    ranked=q.sort_values([criterion,'ticker'],ascending=[False,True])
    rows=[]
    sectors=Counter()
    issuers=set()
    ids=set()
    for r in ranked.itertuples(index=False):
        if allow is not None and r.ticker not in allow:continue
        if r.ticker not in seen and len(seen)>=budget:continue
        if r.issuer in issuers or r.security in ids or sectors[r.sector]>=2:continue
        seen.add(r.ticker)
        issuers.add(r.issuer)
        ids.add(r.security)
        sectors[r.sector]+=1
        rank=len(rows)+1
        rows.append(dict(ticker=r.ticker,name=r.name,sector=r.sector,issuer=r.issuer,
            security=r.security,rank=rank,score=float(getattr(r,criterion)),
            weight=(13-rank)/78 if book=='B' else 1/size,
            ml14=float(r.ml14) if book=='E' else None))
        if rank==size:break
    require(len(seen)<=budget<=20 and sum(p['weight'] for p in rows)<=1+1e-12,
            'Portfolio budget exceeded')
    return rows


def valid_state(state,month,symbols):
    require(isinstance(state,dict) and type(state.get('month')) is int and
            0<=state['month']<month, 'Unknown or repeated review')
    sets={}
    for name in ('reserved','initial','banned','D','E'):
        names=state.get(name)
        require(isinstance(names,list) and len(names)==len(set(names)) and
                set(names)<=symbols,'Invalid prior stock IDs')
        sets[name]=set(names)
    require(len(sets['D'])<=12 and sets['D']<=sets['reserved'] and
            12<=len(sets['reserved'])<=12+8*(state['month']//3)//3,
            'Invalid quarterly budget')
    require(len(sets['initial'])==12 and sets['banned']<=sets['initial'] and
            sets['E']<=sets['initial']-sets['banned'], 'Invalid original growth basket')
    return sets


def decide(px,signal,month,state=None):
    """Return only accounts due this month. Month 0 is the December 2026 decision.

    Pass the previous returned state at future reviews. Missed reviews do not
    gain fabricated fills. The runner checks signal windows and next-close timing.
    """
    require(type(month) is int and 0<=month<=11 and
            (signal==OPEN if not month else signal[:7]==f'2027-{month:02}'),
            'Wrong signal month')
    require(bool(month)==(state is not None),'Prior decision required only after the opening')
    q=ranking(px,signal)
    eligible=set(q.ticker)
    forecasts=q.set_index('ticker').ml14.to_dict()
    targets={}
    exits={}
    if not month:
        for book in ('B','C'):
            targets[book]=choose(q,book,8 if book=='C' else 12,set())
        prior={'D':[],'E':[]}
        reserved,banned=set(),set()
        initial=None
    else:
        sets=valid_state(state,month,set(universe()))
        prior=state
        reserved,banned,initial=sets['reserved'],sets['banned'],sets['initial']
        for ticker in prior['E']:
            if ticker in forecasts and forecasts[ticker]<.30:
                banned.add(ticker)

    if month%3==0:
        targets['D']=choose(q,'D',12+8*(month//3)//3,reserved)
    targets['E']=choose(q,'E',12,set(),initial-banned if month else None)
    if not month:
        require(all(len(picks)==(8 if k=='C' else 12) for k,picks in targets.items()),
                'Incomplete opening portfolios')
        initial={p['ticker'] for p in targets['E']}
    current={}
    for book in ('D','E'):
        if book not in targets:
            current[book]=list(prior[book])
            continue
        current[book]=[p['ticker'] for p in targets[book]]
        exits[book]=[]
        for ticker in prior[book]:
            if ticker in current[book]:continue
            if ticker not in eligible:reason='Insufficient eligible quote history'
            elif book=='E' and ticker in banned:reason='Downside model rank below 30%'
            else:reason='Quarterly rank or portfolio limit'
            exits[book].append(dict(ticker=ticker,reason=reason))
    updated=dict(month=month,reserved=sorted(reserved),initial=sorted(initial),
                 banned=sorted(banned),**current)
    return dict(targets=targets,exits=exits,state=updated,eligible=len(eligible))


if __name__=='__main__':
    prepare()

