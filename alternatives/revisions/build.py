"""Same-quarter revisions for unchanged symbols. No imputation or return data here."""
import argparse
import json
import duckdb
import numpy as np
import pandas as pd
from observatory.run import put, encode
from .fetch import BASE, DATA, EXPECTED, SOURCE, digest

INPUT = BASE.parents[1]/'phase2/inputs.parquet'
KEYS = ['date', 'ticker']
FIELDS = ['rev_direction','rev_shift']
HISTORY = ['rev_previous','rev_asof','rev_period_end']
OUTPUT = BASE/'panel.parquet'

def require(ok,why):
    if not ok:
        raise ValueError(why)

def universe():
    d = pd.read_parquet(INPUT,columns=KEYS+['security','start_date']).sort_values(KEYS)
    return d[d.date >= '2010-12'].reset_index(drop=True)

def stable(d):
    # Require uninterrupted membership through both earlier monthly decisions.
    month = pd.to_datetime(d.date).dt.to_period('M').astype(int)
    g = d.groupby('ticker').security
    return ((month-month.groupby(d.ticker).shift(2) == 2) &
            g.shift(1).eq(d.security) & g.shift(2).eq(d.security))

def pairs(d,path):
    eligible = d.loc[stable(d),KEYS+['start_date']]
    with duckdb.connect(config={'threads':3}) as con:
        con.register('eligible',eligible)
        con.execute("""
            CREATE TEMP TABLE f AS
            SELECT date::date obs, act_symbol ticker, period_end_date::date fiscal,
                   try_cast(consensus as double) eps, try_cast("count" as integer) n
            FROM read_csv_auto(?,all_varchar=true)
            WHERE period IN ('Current Quarter','Next Quarter')
                AND act_symbol IN (SELECT ticker FROM eligible)
            """,[str(path)])
        dup = con.sql('select 1 from f group by ticker,obs,fiscal having count(*)>1 limit 1').fetchall()
        require(not dup,'Ambiguous forecast')
        # Select by dates before filtering on completeness. Missing or sparse snapshots
        # do not cause a search for an older, more favorable consensus.
        x = con.sql("""
            WITH latest AS (
                SELECT e.date, e.ticker, e.start_date, f.obs, f.fiscal, f.n, f.eps
                FROM eligible e JOIN f USING(ticker)
                WHERE e.date::date - obs BETWEEN 3 AND 17
                  AND fiscal - e.date::date BETWEEN 1 AND 120
                QUALIFY row_number() OVER (PARTITION BY e.date,e.ticker
                                            ORDER BY obs DESC,fiscal ASC)=1
            ), paired AS (
                SELECT a.date,a.ticker,p.obs rev_previous,a.obs rev_asof,
                       a.fiscal rev_period_end,a.n rev_count,p.n rev_old_count,
                       a.eps current_eps,p.eps old_eps
                FROM latest a JOIN f p USING(ticker,fiscal)
                WHERE a.obs-p.obs BETWEEN 28 AND 42 AND p.obs>=a.start_date::date
                QUALIFY row_number() OVER (PARTITION BY a.date,a.ticker ORDER BY p.obs DESC)=1
            )
            SELECT * FROM paired
            WHERE least(rev_count,rev_old_count)>=2 AND rev_count IS NOT NULL
              AND rev_old_count IS NOT NULL AND isfinite(current_eps) AND isfinite(old_eps)
            ORDER BY date,ticker
        """).df()
    a,b = x.pop('current_eps'),x.pop('old_eps')
    x['rev_direction'] = np.sign(a-b)
    x['rev_shift'] = ((a-b)/(a.abs()+b.abs())).fillna(0).clip(-.25,.25)
    for col in HISTORY:
        x[col]=x[col].dt.strftime('%Y-%m-%d')
    return d[KEYS].merge(x,on=KEYS,how='left',validate='1:1')

def validate(x,d):
    require(x[KEYS].equals(d[KEYS]),'Revision cohort mismatch')
    observed=x.rev_asof.notna()
    require(x.drop(columns=KEYS).notna().eq(observed,axis=0).all().all(),'Partial record')
    require(stable(d)[observed].all(),'Changed issuer')
    p=x[observed]
    require((p.rev_previous>=d.start_date[observed]).all(),'Pre-membership forecast')
    def days(a,b):
        return (pd.to_datetime(p[a])-pd.to_datetime(p[b])).dt.days
    require(days('date','rev_asof').between(3,17).all(),'Stale or premature forecast')
    require(days('rev_asof','rev_previous').between(28,42).all(),'Revision window')
    require(days('rev_period_end','date').between(1,120).all(),'Quarter rollover')
    require((p[['rev_count','rev_old_count']]>=2).all().all(),'Too few estimates')
    require(np.array_equal(np.sign(p.rev_shift),p.rev_direction) and
            p.rev_shift.between(-.25,.25).all(),'Invalid revision')

def metadata(x):
    return dict(url=SOURCE,raw=EXPECTED,input=digest(INPUT),panel=digest(OUTPUT),
                builder=digest(BASE/'build.py'),rows=len(x),matches=int(x.rev_asof.count()),
                tickers=int(x.loc[x.rev_asof.notna(),'ticker'].nunique()),
                earliest=x.rev_previous.min(),latest=x.rev_asof.max())

def main():
    args=argparse.ArgumentParser()
    args.add_argument('action',choices=['build','check'])
    build=args.parse_args().action=='build'
    d=universe()
    if build:
        require(digest(DATA)==EXPECTED,'Unexpected source file')
        x=pairs(d,DATA)
        validate(x,d)
        put(OUTPUT,x.to_parquet(index=False,compression='zstd'))
        put(BASE/'manifest.json',encode(metadata(x)))
    x=pd.read_parquet(OUTPUT)
    validate(x,d)
    require(json.loads((BASE/'manifest.json').read_text())==metadata(x),'Archive mismatch')
    print(metadata(x))
    print(x.groupby(x.date.str[:4]).rev_asof.count().to_string())
if __name__=='__main__':
    main()
