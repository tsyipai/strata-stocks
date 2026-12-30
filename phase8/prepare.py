"""Freeze registry, audit source files, reproduce controls and fit the rolling models."""
from .common import HERE, OUT, read, put, digest, np, pd, require
from .rules import CONTROLS, COUNTRIES, registry, features, orders
from .quality import audit, check
from .engine import simulate
from .ml.models import fit
from .stocks import study


def compare_controls(tape,ref,o):
    errors = {}
    recent = tape.loc['2011':]
    for name,t in [('history',tape.loc['1980':]),('us',recent),
                   ('spy',recent.assign(market=ref.spy)),('J',recent.assign(market=ref.J))]:
        previous = read(f'data/{name}-controls.csv')
        require(previous.index.equals(t.index) and list(previous)==CONTROLS, 'Control axes')
        book = simulate(t,o[CONTROLS])
        error = np.abs(book.returns-previous.to_numpy()).max()
        require(error<1e-11,'Prior return mismatch '+name)
        errors[name] = dict(maxError=float(error),days=len(t))
    return errors


def registration():
    cases = registry()
    for n,(trigger,frequency,size,reset) in enumerate(study.GRID,1):
        title = f'{study.TRIGGERS[trigger]} · {frequency} · sell {size:.0%} · {reset}'
        cases.append(dict(id=f'S{n:03}',family='S',title=title))
    for n,(slot,country) in enumerate(((s,c) for s in ['R1','R2','G1','G2','M1','M2'] for c in COUNTRIES),1):
        cases.append(dict(id=f'V{n:03}',family='V',title=f'{slot} on {country}',slot=slot,country=country))
    require(len(set(r['id'] for r in cases))==len(cases)==200,'Design count')
    return cases


def prepare():
    tape,ind,ref = audit()
    put(OUT/'stock-reconciliation.json',study.verify())
    sources = ['inputs.json','research.py','inference.py','prepare.py','quality.py','rules.py','engine.py','stocks/study.py',
               'stocks/provenance.json','ml/models.py','external/manifest.json']
    put(OUT/'registry.json',dict(experiments=registration(),sources={f:digest(HERE/f) for f in sources}))
    print('Source and roster checks passed. Registered 200 experiments.',flush=True)
    pred,folds,metrics = fit(tape.market,ind)
    f = features(tape.market.loc['1960':],ind,pred)
    o = orders(f)
    put(OUT/'controls.json',compare_controls(tape,ref,o))
    put(OUT/'orders.csv',o.rename_axis('firstReturn').reset_index())
    put(OUT/'forecasts.csv',pred.reset_index())
    put(OUT/'folds.csv',folds)
    put(OUT/'probability.csv',metrics)
    put(OUT/'signals.csv',f.loc['1979':].rename_axis('date').reset_index())
    check()


if __name__=='__main__':
    prepare()
