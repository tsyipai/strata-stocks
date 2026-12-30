"""Freeze two changes on pre-2011 US results, then run paired comparisons."""
from hashlib import sha256
import json
from threadpoolctl import threadpool_limits
from .common import HERE, OUT, CRISES, read, put, digest, np, pd, require
from .rules import code, registry, orders, BASE, FLOORS, FREQ
from .engine import simulate, stats, underwater
from .inference import compare
from .learn import fit


def check_inputs():
    manifest = HERE/'inputs.json'
    require(digest(manifest)=='53db532271ba73ad47e8a4d47bc8901378fbcbd4403914b362c138e451113dcb','Inputs manifest changed')
    for f, expected in json.loads(manifest.read_bytes()).items():
        require(digest(HERE/f)==expected,'Changed '+f)
    return {p.name:digest(p) for p in sorted(HERE.glob('*.py')) if not p.name.startswith(('test','report','pipeline'))}


def select(tab, ids):
    group = tab[tab.id.isin(ids)]
    pool = group[group.goals]
    if pool.empty:
        pool = group
    best = pool.sort_values(['sharpe','cagr','id'],ascending=[False,False,True]).iloc[0]
    return dict(id=best.id, eligible=int(group.goals.sum()), n=len(group))


def lock(tape, o, reg):
    dev = stats(simulate(tape.loc['1980':'1999'],o))
    put(OUT/'development.csv',dev)
    proposals = {}
    for p in FLOORS:
        for f in FREQ:
            group = reg[(reg.parent==p)&(reg.frequency==f)&~reg.original&(reg.recovery!='model')]
            proposals[f'{p}-{f}'] = select(dev,group.id)
    put(OUT/'proposals.json',proposals)
    val = stats(simulate(tape.loc['2000':'2010'],o))
    put(OUT/'validation.csv',val)
    picks = {str(p):select(val,[proposals[f'{p}-{f}']['id'] for f in FREQ]) for p in FLOORS}
    hashes = {f:digest(OUT/f) for f in ['registry.json','development.csv','proposals.json','validation.csv']}
    put(OUT/'selection.json',dict(picks=picks,sha256=hashes))
    print('Locked before comparison',picks,flush=True)
    return {p:v['id'] for p,v in picks.items()}


def reference_check(name,b):
    ref = pd.read_csv(HERE/f'data/{name}-control.csv')
    require(ref.month.tolist()==b.index[b.starts].strftime('%Y-%m').tolist(),'Control dates')
    cols = [BASE,code(139),code(140)]
    err = np.max(np.abs(b.monthly[:,b.columns.get_indexer(cols)]-ref[['0','139','140']].values))
    require(err<1.e-11,'Phase 6 mismatch '+name)
    return dict(months=len(ref),maxAbsError=float(err))


def score(tape, o, finalists):
    b = simulate(tape,o)
    tab = stats(b)
    tab['selected'] = tab.id.isin(finalists.values())
    for label, kwargs in [('cost',dict(rate=.005)),('delay',dict(delay=1)),('change',dict(changes_only=True))]:
        s = stats(simulate(tape,o,**kwargs))
        for col in ['cagr','drawdown','tradedPerYear']:
            tab[label+'_'+col] = s[col]
    parents = tab.id.map(lambda i:code(int(i[:3])) if i!=BASE else BASE)
    prev = tab.set_index('id').loc[parents].reset_index()
    tab['vsParent'] = tab.cagr-prev.cagr
    tab['ddSaved'] = prev.drawdown-tab.drawdown
    tab['improved'] = tab.goals & (tab.vsParent>0)&(tab.ddSaved>=0)
    return b,tab


def effects(tab):
    # Vary one setting at a time while holding the two other settings and parent fixed.
    fields = ['frequency','sale','recovery']
    cols = ['cagr','drawdown','sharpe','tradedPerYear','missed','rallyGap']
    factors = registry(False).merge(tab[['id',*cols]],on='id',validate='one_to_one')
    rows = []
    for p in FLOORS:
        sub = factors[factors.parent==p]
        for field in fields:
            match = [f for f in fields if f!=field]
            groups = [(k,t.set_index(match)[cols]) for k,t in sub.groupby(field,sort=False)]
            baseline, control = groups[0]
            for name, x in groups[1:]:
                diff = x-control
                rows.append(dict(parent=p,factor=field,setting=name,control=baseline,n=len(diff),
                    fasterGrowth=int((diff.cagr>0).sum()),lowerLoss=int((diff.drawdown<0).sum()),
                    **diff.mean().to_dict()))
    return pd.DataFrame(rows)

def events(b):
    rows = []
    for label,(first,last) in CRISES.items():
        ix = np.flatnonzero((b.index.year>=first)&(b.index.year<=last))
        v = 10000*np.cumprod(1+b.returns[ix],axis=0)
        draw = underwater(v)
        trough = ix[draw[:,0].argmax()]
        rebound = slice(trough+1,trough+22)
        # Days underweight from the next session until first full target. Zero if already full.
        waits = [np.flatnonzero(t==1) for t in b.target[trough+1:].T]
        rows.append(pd.DataFrame(dict(period=label,id=b.columns,net=v[-1]/10000-1,
            drawdown=draw.max(axis=0),trough=b.index[trough].date().isoformat(),
            rebound=np.prod(1+b.returns[rebound],axis=0)-1,
            exposure=b.exposure[rebound].mean(axis=0),
            daysToFull=[w[0] if len(w) else np.nan for w in waits])))
    return pd.concat(rows,ignore_index=True)


def study():
    source = check_inputs()
    tape = read('data/daily.csv')
    pred, folds, metrics = fit(tape.market)
    reg = registry()
    o = orders(tape.market.loc['1960':],1980,pred)
    saved = pd.read_csv(HERE/'data/targets.csv')
    for p in FLOORS:
        x = o[code(p)].dropna()
        require(x.index.strftime('%Y-%m').tolist()==saved.month.tolist() and
                np.array_equal(x.values, saved[str(p)].values), 'Original weights')
    hashes = {i:sha256(o[i].fillna(-1.).values.astype('<f8').tobytes()).hexdigest() for i in o}
    put(OUT/'registry.json',dict(source=source,inputs=digest(HERE/'inputs.json'),
        rules=reg.to_dict('records'),scheduledTargets=hashes))
    put(OUT/'folds.csv',folds)
    put(OUT/'forecasts.csv',pred.rename_axis('date').reset_index())
    finalists = lock(tape,o,reg)
    put(OUT/'forecast-scores.csv',metrics)
    ref = read('data/reference.csv')
    t = tape.loc['2011':]
    require(ref.index.equals(t.index),'US secondary dates')
    require(np.allclose(read('data/spy.csv').SPY.pct_change().loc['2011':],ref.spy,
                        atol=1.e-12,rtol=0),'SPY cross-check')
    etfs = read('international/prices.csv').pct_change(fill_method=None).iloc[1:]
    require(etfs.loc['2011':].index.equals(t.index),'ETF dates')
    books = dict(us=(t,o),J=(t.assign(market=ref.J),o),spy=(t.assign(market=ref.spy),o))
    for name, r in etfs.items():
        books[name] = (t.assign(market=r),orders(r,2010))
    books['history'] = (tape.loc['1980':],o)
    tables, paired, tests, recent = [],[],[],[]
    search, checks = {},{}
    for name,(prices,targets) in books.items():
        b,tab = score(prices,targets,finalists)
        if name in ('us','spy','J','history'):
            checks[name] = reference_check(name,b)
        tables.append(tab.assign(book=name))
        paired.append(effects(tab).assign(book=name))
        if name=='history':
            put(OUT/'crises.csv',events(b))
        else:
            late = stats(simulate(prices.loc['2021':],targets))
            recent.append(late.assign(book=name))
            ci, search[name] = compare(b,finalists)
            tests.extend([dict(book=name,**row) for row in ci])
        # Retain daily returns for independent compounding, plus month-end balances.
        daily = pd.DataFrame(b.returns,index=b.index,columns=b.columns)
        put(OUT/f'{name}-daily.parquet',daily.rename_axis('date').reset_index().to_parquet(
            index=False,compression='zstd'))
        months = pd.DataFrame(b.monthly,index=b.index[b.starts].strftime('%Y-%m'),columns=b.columns)
        put(OUT/f'{name}-monthly.csv',months.rename_axis('month').reset_index())
        if name in ('history','EFA','EEM'):
            put(OUT/f'{name}-orders.csv',targets.rename_axis('firstReturn').reset_index())
        print(name,'point goals',int(tab.goals.sum()),'including parent conditions',int(tab.improved.sum()),flush=True)
    report = pd.concat(tables,ignore_index=True)
    put(HERE/'Trials.csv',report)
    put(OUT/'last-five.csv',pd.concat(recent,ignore_index=True))
    put(OUT/'effects.csv',pd.concat(paired,ignore_index=True))
    put(OUT/'intervals.csv',pd.DataFrame(tests))
    put(OUT/'search.json',search)
    put(OUT/'replay.json',checks)
    require(source==check_inputs(),'Sources changed during study')


if __name__=='__main__':
    with threadpool_limits(limits=1):
        study()
