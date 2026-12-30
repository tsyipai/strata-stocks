"""Optional one-off export in the original research tree. Replay uses only packaged files."""
from pathlib import Path
import hashlib
import json
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(test, msg):
    if not test:
        raise ValueError(msg)


def export():
    from phase4.engine import market
    item = ROOT/'phase4/runs/trial-076.json'
    sources = json.loads((ROOT/'phase7/data/reference.json').read_bytes())['source']
    sources.update({'phase7/data/reference.csv':digest(ROOT/'phase7/data/reference.csv'),
                    'phase7/data/daily.csv':digest(ROOT/'phase7/data/daily.csv')})
    for name, value in sources.items():
        require(digest(ROOT/name)==value, name)
    for name in ('reference.csv','daily.csv'):
        require(digest(HERE.parent/'data'/name)==sources['phase7/data/'+name], name)
    manifest = json.loads((ROOT/'phase4/runs/manifest.json').read_bytes())
    require(digest(item)==manifest['files'][item.name], 'Changed J')
    plan = json.loads((ROOT/'phase4/plan.json').read_bytes())
    for name in ('quality/daily.csv','quality/overlay.py','../lab/data/price_edits.parquet',
                 '../phase2/quality/daily.csv','../lab/data/exit_terms.csv','../lab/price_review.py',
                 '../phase2/quality/overlay.py','../lab/data/identity_ranges.csv'):
        path = (ROOT/'phase4'/name).resolve()
        require(digest(path)==plan['sources'][name], name)
        sources[str(path.relative_to(ROOT))] = digest(path)
    rec = json.loads(item.read_bytes())['output']
    tape = market()
    roster = rec['reviews']
    names = sorted({p['ticker'] for row in roster for p in row['picks']})
    dates = tape.calendar[tape.calendar.get_loc(roster[0]['entry'])-127:]
    before = pd.read_parquet(ROOT/'lab/data/quotes.parquet', columns=names).loc[dates]
    signal = pd.DataFrame(np.nan, index=dates, columns=names)
    prices = signal.copy()
    rows = []
    for row in roster:
        a,b = row['entry'], row['end']
        start = dates[dates.get_loc(a)-127]
        names_here = [p['ticker'] for p in row['picks']]
        signal.loc[start:b,names_here] = tape.px.loc[start:b,names_here]
        prices.loc[a:b,names_here] = tape.marks.loc[a:b,names_here]
        picks = []
        for p in row['picks']:
            t = p['ticker']
            require(p['weight']==p['target']==1/12 and not p['unresolved'] and not p['missing'], t)
            require(abs(prices.at[b,t]/prices.at[a,t]-1-p['gross'])<1e-11, t)
            picks.append({k:p[k] for k in ('ticker','security','issuer','successor','gross')})
        rows.append(dict(signal=row['signal'],entry=a,end=b,picks=picks))
    # A valid supplemental traded close for SWN is available from the archived bridge.
    signal.loc['2017-04-26':'2017-04-28','SWN'] = prices.loc['2017-04-26':'2017-04-28','SWN']
    missed = prices.notna() & before.isna()
    repaired = {t:int(missed[t].sum()) for t in names if missed[t].any()}
    np.savez_compressed(HERE/'prices.npz', dates=dates.to_numpy(dtype='U10'),
                        tickers=np.array(names), quote=signal.to_numpy(), mark=prices.to_numpy(),
                        spy=tape.px.loc[dates,'SPY'].to_numpy())
    info = dict(reviews=rows, annualStress=[r['stress'] for r in rec['annual']],
                fees=rec['summary']['fees'], turnover=rec['summary']['turnover'])
    (HERE/'roster.json').write_text(json.dumps(info, separators=(',',':'))+'\n')
    data = dict(sources=sources, missingRawReconciled=repaired,
                package={p:digest(HERE/p) for p in ('prices.npz','roster.json','DESIGN.md')})
    (HERE/'provenance.json').write_text(json.dumps(data,indent=2)+'\n')
    print(data)


if __name__=='__main__':
    export()
