"""Measure coverage uncertainty and changes in cross-sectional accounting ranks."""
from evidence.repairs import D, R, K, require, save, apply_fundamentals
import numpy as np
import pandas as pd


def ranks(z,financials):
    source=z[K].merge(financials,on=K,validate='1:1')
    cols=list(source.filter(regex=r'^(f_|v_)').columns)
    original=source.groupby('date')[cols].rank(pct=True)
    results=[]
    for version in ['corrected','confirmed']:
        amended=apply_fundamentals(source,version)
        raw=source[cols]
        def differences(before,after):
            return (before.ne(after)&~(before.isna()&after.isna())).any(axis=1)
        new=amended.groupby('date')[cols].rank(pct=True)
        impactful=differences(original,new)
        observed_move=(original-new).abs().max(axis=1)
        substantive=[x for x in cols if x!='f_filing_age']
        deltas=pd.DataFrame(dict(date=source.date,
            raw_change=differences(raw,amended[cols]),
            raw_ex_age=differences(raw[substantive],amended[substantive]),
            rank_change=impactful,
            rank_move_5pp=observed_move.ge(.05),
            missingness_change=original.isna().ne(new.isna()).any(axis=1),
            rank_ex_age=differences(original[substantive],new[substantive]),
            missing_after=amended.filing_date.isna()))
        grouped=deltas.groupby('date').sum().reset_index()
        results.append(grouped.assign(policy=version))
    save(pd.concat(results,ignore_index=True),'feature_effects.csv')


def annual(z,candidates):
    panel=pd.read_csv(R/'forecasts.csv')
    rows=panel[panel.year.between(2021,2025)][K+['year','total','loss','beat','selected_rank']]
    rows=rows.merge(z[K+['total','loss','beat']],on=K,validate='1:1',suffixes=('','_fit'))
    rows=rows.merge(candidates[K+['total','beat','quality']],on=K,how='left',
                    validate='1:1',suffixes=('','_extra'))
    extra=rows.quality.notna()
    require(rows.loc[extra,'total_fit'].isna().all(),'Unexpected overlay on known outcome')
    require(np.allclose(rows['total'],rows.total_fit.fillna(rows.total_extra),equal_nan=True),
            'Annual scoring mismatch')
    confirmed=rows.beat_fit.fillna(rows.beat_extra.where(rows.quality.eq('candidate')))
    rows['confirmed']=confirmed
    results=[]
    for year,g in [*rows.groupby('year'),('all',rows)]:
        for name,key in [('training_archive','beat_fit'),('published_evaluation','beat'),
                         ('research_without_DRE','confirmed')]:
            n=g[key].count()
            hits=g[key].sum()
            known=len(g)
            results.append(dict(year=year,source=name,eligible=known,observed=n,
                 missing=known-n,selected_missing=int((g.selected_rank.notna()&g[key].isna()).sum()),
                 observed_hit_rate=hits/n,minimum_rate=hits/known,maximum_rate=(hits+known-n)/known))
    save(pd.DataFrame(results),'outcome_bounds.csv')
