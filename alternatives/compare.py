"""Walk-forward test for four additional data sources on a fixed historical cohort."""
from pathlib import Path
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits
from observatory.run import digest, encode, put
from observatory.parse import valid
from phase5 import ml
from enrichment.compare import impute

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = HERE/'comparison'
DESIGN = '61097eea2572769673b1410ab271e506d7c9bc4dd945ab4adfcf7a9c91fe33b9'
KEY = ml.KEYS
FAMILIES = {
    'revisions':['rev_direction','rev_shift'],
    'surprise':['surprise_sign','surprise_scaled'],
    'ownership':['own_active','own_breadth','own_change'],
    'options':['options_log_adv','options_surge'],
}
TESTS = {**FAMILIES, 'combined':sum(FAMILIES.values(),[])}
CONTROL = 'reference'
MODES = ('primary','delay')
SEED, REPS, BLOCK = 20261228,20000,6

def hashes():
    files = ['phase2/inputs.parquet','phase2/ml.py','phase3/ml.py','phase5/ml.py',
             'phase5/insiders/panel.parquet','phase5/models/predictions.parquet',
             'enrichment/compare.py','enrichment/comparison/forecasts.parquet',
             'alternatives/DESIGN.md','alternatives/compare.py']
    files += [f'alternatives/{k}/panel.parquet' for k in FAMILIES]
    return {p:digest((ROOT/p).read_bytes()) for p in files}

def load_panel(group,path,cohort):
    p = pd.read_parquet(path)
    valid(p[KEY].equals(cohort) and not p.duplicated(KEY).any(),f'{group} cohort')
    f = p[FAMILIES[group]].astype('float64')
    valid(not np.isinf(f).any().any(),f'{group} invalid fields')
    stamp = dict(revisions='rev_asof',surprise='surprise_asof',
                 ownership='own_asof',options='options_asof')[group]
    t = p[f.notna().any(axis=1)]
    age = (pd.to_datetime(t.date)-pd.to_datetime(t[stamp])).dt.days
    valid(age.ge(20 if group=='options' else 3).all(),f'{group} premature record')
    if group=='surprise':
        valid((t.surprise_available<=t.date).all(),'Surprise release date')
    if group=='ownership':
        valid((t.own_report<t.own_asof).all(),'Ownership release date')
    if group=='revisions':
        valid(((t.rev_previous<t.rev_asof)&(t.date<t.rev_period_end)).all(),'Wrong forecast horizon')
    return f

def delayed(z,cols):
    """Do not bridge gaps, renamed symbols, issuer changes or re-admissions."""
    month = pd.to_datetime(z.date).dt.to_period('M').astype(int)
    prior = z.groupby(['ticker','security','start_date'],sort=False)
    adjacent = month-month.groupby([z.ticker,z.security,z.start_date]).shift(1)==1
    return prior[cols].shift(1).where(adjacent,axis=0)

def inputs(z,paths=None):
    cohort = z.loc[z.date>='2010-12',KEY].reset_index(drop=True)
    valid(len(cohort)==88090,'Cohort changed')
    paths = paths or {g:HERE/g/'panel.parquet' for g in FAMILIES}
    data = pd.concat([cohort]+[load_panel(g,p,cohort) for g,p in paths.items()],axis=1)
    frame = z[KEY+['security','start_date']].merge(data,on=KEY,how='left',validate='1:1')
    valid(frame[KEY].equals(z[KEY]),'Ordering')
    cols = list(data.columns.drop(KEY))
    return {'primary':frame[cols], 'delay':delayed(frame,cols)}

def fit(z,panels,tests=TESTS):
    ref = pd.read_parquet(ROOT/'phase5/models/predictions.parquet',columns=KEY+['m26'])
    base = ml.predictors(z)[0]['base']
    forecasts,folds,availability = [],[],[]
    mature = ml.prior.eligible(z,(1,3),'2026-01-01')
    for year in range(2021,2026):
        test = z.date.str[:7].between(f'{year-1}-12',f'{year}-11')
        cut = z.loc[test,'date'].iloc[0]
        train,n = ml.prior.cohort(z,(1,3),cut)
        t = z[train]
        last = t[['y_known1','y_known3','y_end1','y_end3']].max().max()
        valid(n==108 and last<cut and not (train&test).any() and t.date.min()>='2010-12','Bad training dates')
        folds.append(dict(year=year,first=t.date.min(),months=n,rows=len(t),latestOutcome=last,cutoff=cut))
        w = 1/t.groupby('date').date.transform('size').to_numpy()
        w = w/w.mean()
        y = ml.response(5,t)
        res = z.loc[test,KEY].copy()
        res['year'] = year
        a,b = base[train],base[test]
        res[CONTROL] = 1-ml.lib.linear(a,y,b,w,True)
        frozen = res.merge(ref,on=KEY,validate='1:1',how='left')
        valid(np.allclose(1-frozen.m26,res[CONTROL],atol=1e-10,rtol=0),'Baseline drift')
        for mode,extra in panels.items():
            for group,fields in tests.items():
                key = f'{mode}_{group}'
                seen = extra[fields].notna().all(axis=1)
                res[key+'_seen'] = seen[test]
                has_variation = extra.loc[train,fields].nunique().gt(1).all()
                availability.append(dict(year=year,mode=mode,group=group,train=int(train.sum()),
                    trainComplete=int(seen[train].sum()),scored=int((test&mature).sum()),
                    scoredComplete=int(seen[test&mature].sum()),available=bool(has_variation)))
                if has_variation:
                    u,v = impute(extra[fields].to_numpy(float),train,test)
                    res[key] = 1-ml.lib.linear(np.column_stack([a,u]),y,np.column_stack([b,v]),w,True)
                else:
                    res[key] = res[CONTROL]
        res = res.loc[mature[test]].copy()
        res['event'] = 1-ml.response(5,z[test&mature])
        forecasts.append(res)
        print('Scored',year,len(res),flush=True)
    out = pd.concat(forecasts,ignore_index=True)
    check = pd.read_parquet(ROOT/'enrichment/comparison/forecasts.parquet')
    valid(len(out)==28733 and out.date.nunique()==58 and out[KEY].equals(check[KEY]),'Scored cohort mismatch')
    valid(np.array_equal(out.event,check.loss_event) and np.allclose(out.reference,check.Reference,rtol=0,atol=1e-10),'Control mismatch')
    valid(out.drop(columns=KEY+['year']).apply(lambda c:c.between(0,1)).all().all(),'Invalid forecast')
    return out,pd.DataFrame(folds),pd.DataFrame(availability)

def reduction(d,key):
    return 1 - ((d[key]-d.event)**2).sum()/((d.reference-d.event)**2).sum()

def capture(d,key):
    # Rank only within a decision date. Ties are resolved by the archived ticker order.
    ranks = d.groupby('date')[key].rank(pct=True,method='first',ascending=False)
    return d.event[ranks<=.20].sum()/d.event.sum()

def metrics(a,tests=TESTS):
    rows = []
    for year,d in [('pooled',a),*a.groupby('year')]:
        for mode in MODES:
            for group in [CONTROL,*tests]:
                key = CONTROL if group==CONTROL else f'{mode}_{group}'
                mask = d[key+'_seen'] if group!=CONTROL else d.event.notna()
                common = d[f'{mode}_combined_seen'] if 'combined' in tests else mask
                rows.append(dict(period=year,mode=mode,group=group,rows=len(d),months=d.date.nunique(),
                    events=int(d.event.sum()),observed=d.event.mean(),forecast=d[key].mean(),
                    brier=((d[key]-d.event)**2).mean(),reduction=reduction(d,key),
                    capture=capture(d,key),complete=int(mask.sum()),coverage=mask.mean(),
                    completeReduction=reduction(d[mask],key),shared=int(common.sum()),
                    sharedReduction=reduction(d[common],key)))
    return pd.DataFrame(rows)

def resample(a):
    """Paired loss ratios, with entire consecutive months sampled jointly."""
    keys = [CONTROL]+['primary_'+k for k in TESTS]
    loss = a[keys].sub(a.event,axis=0).pow(2).groupby(a.date).sum().to_numpy()
    n = len(loss)
    rng = np.random.default_rng(SEED)
    start = rng.integers(n,size=(REPS,(n+BLOCK-1)//BLOCK))
    months = (start[:,:,None]+np.arange(BLOCK)).reshape(REPS,-1)[:,:n]%n
    total = loss[months].sum(axis=1)
    return np.quantile(1-total[:,1:]/total[:,0:1],[.005,.025,.975,.995],axis=0).T

def evaluate(a,s):
    pooled = s[s.period=='pooled'].set_index(['mode','group'])
    annual = s[(s.period!='pooled')&(s['mode']=='primary')]
    summary = []
    for k,(lo99,lo95,hi95,hi99) in zip(TESTS,resample(a),strict=True):
        improved = int(annual[annual.group==k].reduction.gt(0).sum())
        lag = pooled.loc[('delay',k)].reduction
        p = pooled.loc[('primary',k)]
        summary.append(dict(group=k,complete=p.complete,coverage=p.coverage,brier=p.brier,
            reduction=p.reduction,low95=lo95,high95=hi95,low99=lo99,high99=hi99,
            improvedYears=improved,delayedReduction=lag,completeReduction=p.completeReduction,
            sharedReduction=p.sharedReduction,capture=p.capture,passes=lo99>0 and lag>0 and improved>=3))
    return pd.DataFrame(summary)

def main():
    lock = hashes()
    valid(lock['alternatives/DESIGN.md']==DESIGN,'Test design changed')
    z = ml.clean(ml.data())
    data = inputs(z)
    plan = dict(hashes=lock,features=TESTS,methods=MODES,seed=SEED,repetitions=REPS,block=BLOCK)
    put(OUT/'plan.json',encode(plan))
    with threadpool_limits(limits=1):
        a,folds,coverage = fit(z,data)
    scores = metrics(a)
    results = evaluate(a,scores)
    valid(hashes()==lock,'Inputs changed')
    files = {'forecasts.parquet':a.to_parquet(index=False,compression='zstd')}
    for name,d in [('folds',folds),('coverage',coverage),('metrics',scores),('results',results)]:
        files[name+'.csv'] = d.to_csv(index=False).encode()
    for name,body in files.items():
        put(OUT/name,body)
    put(OUT/'manifest.json',encode({name:digest(body) for name,body in files.items()}))
    print(results.to_string(index=False))
if __name__=='__main__':
    main()
