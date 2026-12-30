"""Data sensitivity outside the registered search. Changes in memory only."""
from .common import pd, np, put, OUT, HERE, read, json, require, digest
from .research import rank, summary
from .stocks import study
from .rules import CONTROLS


def check_prices():
    bundle = study.inputs()
    x, dates, symbols = bundle[:3]
    old = x['quote']
    new = old.copy()
    loc = dates.get_indexer(pd.to_datetime(['2020-03-27','2020-03-30','2020-03-31']))
    j = symbols.get_loc('ARNC')
    require((loc>=0).all() and (old[loc,j]!=x['mark'][loc,j]).all(),'Correction not located')
    new[loc,j] = x['mark'][loc,j]
    # Do not modify historical selections, marks or original inputs. Correct the exit signal only.
    patched = ({**x,'quote':new},*bundle[1:])
    changed, _ = study._simulate(patched,.001)
    high, _ = study._simulate(patched,.005)
    raw = pd.read_parquet(OUT/'J.parquet').set_index('date')
    original = raw[[*changed.columns[:-1],'Full']].rename(columns={'Full':'Aligned'})
    require(original.index.equals(changed.index),'Signal correction dates')
    different = (original-changed).abs()
    rf = read('data/daily.csv').rf
    table = summary(changed.loc['2016':'2020'],high.loc['2016':'2020'],rf)
    shortlist = json.loads((OUT/'development.json').read_text())['S']
    prior = json.loads((OUT/'validation.json').read_text())['S']
    out = dict(daysAffected=int((different.max(axis=1)>1e-12).sum()),
               strategiesAffected=int((different.max()>1e-12).sum()),
               maxAbsReturnDelta=float(different.max().max()),
               lastFiveMaxDelta=float(different.loc['2021':].max().max()),
               correctedChoices=rank(table,shortlist,2),originalChoices=prior)
    put(OUT/'price-sensitivity.json',out)
    print('ARNC signal audit',out,flush=True)


def cases():
    rows = []
    for name in ['history','us','J','spy']:
        returns = pd.read_parquet(OUT/(name+'.parquet')).set_index('date')
        for start in ([1980] if name=='history' else [2011,2021]):
            x = returns.loc[str(start):]
            unique = {}
            for col in x:
                signature = np.round(x[col].values,12)+0.
                key = signature.tobytes()
                first = unique.setdefault(key,col)
                rows.append(dict(book=name, start=start,id=col,firstMatch=first,
                                 duplicatesControl=bool(first!=col and first in CONTROLS)))
    put(OUT/'equivalences.csv',pd.DataFrame(rows))


def freeze():
    # A research receipt only, with no live data or scheduler access.
    hashes = {str(p.relative_to(HERE)):digest(p) for p in [
        HERE/'DESIGN.md',HERE/'stocks/DESIGN.md',OUT/'registry.json',OUT/'locked.json',
        OUT/'assessment.csv',HERE/'Trials.csv']}
    put(OUT/'future.json',dict(study='Strata Phase 8',through='2025-12-31',sha256=hashes,
        status='Awaiting future evidence',locked=json.loads((OUT/'locked.json').read_bytes())['slots'],
        eligibleFrom='2027-01-01',observations=0,performance=None,
        scope='Research only. No portfolio, calendar or automation changes.'))


if __name__=='__main__':
    check_prices()
    cases()
    freeze()
