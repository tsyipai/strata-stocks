"""Offline range join against every timed event. Recompute the panel independently of prefix sums."""
import json
from datetime import date,datetime,timezone
from hashlib import sha256
from pathlib import Path
import duckdb
import pandas as pd

BASE=Path(__file__).resolve().parent
INPUT=BASE.parents[1]/'phase2/inputs.parquet'

def verify(base=BASE):
    info=json.loads((base/'manifest.json').read_text())
    digest=lambda p:sha256(p.read_bytes()).hexdigest()
    if digest(INPUT)!=info['input']:raise ValueError('Input changed')
    for k,v in {**info['code'],**info['files']}.items():
        if digest(base/k)!=v:raise ValueError('Changed artifact '+k)
    src=pd.read_csv(base/'sources.csv')
    if src.source.duplicated().any() or len(src)!=info['sourceFiles']:raise ValueError('Source count')
    if set(src.source[src.source.str.endswith('.zip')])!={f'{y}q{q}.zip' for y in range(2010,2026) for q in range(1,5)}:
        raise ValueError('Missing quarterly sources')
    d=pd.read_parquet(INPUT,columns=['date','ticker','cik'])
    d=d.loc[d.date>='2010-12'].reset_index(drop=True)
    h=pd.read_parquet(base/'filings.parquet')
    z=pd.read_parquet(base/'panel.parquet')
    if not d[['date','ticker']].equals(z[['date','ticker']]):raise ValueError('Panel alignment')
    if h.duplicated(['cik','filed','accession']).any():raise ValueError('Duplicate filing')
    if not h.usable.eq(h.match.eq('both') & h['items'].fillna('').ne('')).all():raise ValueError('Filing evidence mismatch')
    groups=h.source.value_counts().to_dict()
    groups.update({k+'.zip':v for k,v in h.quarter.value_counts().items()})
    if any(groups.get(r.source,0)!=r.records for r in src.itertuples()):raise ValueError('Source ledger mismatch')
    # Independent item and event clock reconstruction. Annual joins require no return columns.
    cx=duckdb.connect(config={'threads':2,'memory_limit':'1600MB'})
    cx.execute("set timezone='UTC'")
    cx.register('universe',d)
    cx.register('reports',h)
    cx.execute("""
    create temp table facts as
    select *, greatest(cast(filed as date), cast(accepted as timestamptz)::date) as dt,
        string_split(items,',') as flags from reports
    """)
    bad=cx.execute("""
    select count(*) from facts where dt+3!=cast(available as date) or
           (usable and (earnings!=list_contains(flags,'2.02') or accepted is null))
    """).fetchone()[0]
    if bad:raise ValueError('Timing or item error')
    q=cx.execute("""
    with matched as (
        select u.date as signal,u.ticker,u.cik,f.accession,f.accepted,f.dt,f.usable,
               u.date::date-f.dt as age,f.flags, list_contains(f.flags,'2.02') as result
        from universe u left join facts f on u.cik=f.cik and u.date::date-f.dt between 3 and 182
    )
    select signal as date,ticker,
        (cik>0 and count(*) filter (where not usable)=0) as e_available,
        count(*) filter(where age<=32) as e_filing30, count(*) filter(where age<=92) as e_filing90,
        count(*) filter(where result and age<=32) as e_earnings30,
        count(*) filter(where result and age<=92) as e_earnings90,
        count(*) filter(where result) as e_earnings180,
        count(*) filter(where age<=92 and list_contains(flags,'5.02')) as e_leadership90,
        count(*) filter(where age<=92 and list_contains(flags,'7.01')) as e_regfd90,
        count(*) filter(where age<=92 and list_has_any(flags,['1.01','1.02'])) as e_agreement90,
        count(*) filter(where age<=92 and list_contains(flags,'2.01')) as e_transaction90,
        count(*) filter(where age<=92 and list_contains(flags,'2.03')) as e_financing90,
        count(*) filter(where age<=92 and list_has_any(flags,['1.03','1.05','2.04','2.05','2.06','3.01','4.02'])) as e_risk90,
        min(age) filter(where result) as e_earnings_age,
        first(accession order by dt desc, accepted desc, accession desc) filter(where result) as e_earnings_accession
    from matched group by signal,ticker,cik order by signal,ticker
    """).df()
    cx.close()
    q.loc[~q.e_available,q.columns[3:]]=None
    q['e_available']=q.e_available.astype(int)
    pd.testing.assert_frame_equal(z.sort_values(['date','ticker']).reset_index(drop=True),q,check_dtype=False,check_exact=True)
    return dict(rows=len(q),signals=q.date.nunique(),fieldsCompared=len(q)*(q.shape[1]-2),
                historicalIssuers=d[d.cik.gt(0)].cik.nunique(),original8K=int(h.usable.sum()),
                earnings8K=int((h.usable&h.earnings.eq(True)).sum()),unmatched=int((~h.usable).sum()),
                minimumAge=int(q.e_earnings_age.min()),maximumAge=int(q.e_earnings_age.max()),
                available=int(q.e_available.sum()),earnings30=int(q.e_earnings30.gt(0).sum()),
                earnings90=int(q.e_earnings90.gt(0).sum()),earnings180=int(q.e_earnings180.gt(0).sum()))
if __name__=='__main__':print(json.dumps(verify(),indent=2))
