"""Offline counterfactuals. Only this directory receives output."""
from pathlib import Path
import gzip
import json
import os
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0,str(ROOT))
for key in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key]='1'

import numpy as np
import pandas as pd
import pyarrow as pa
pa.set_cpu_count(1)
pa.set_io_thread_count(1)
from lab import fundamentals as sec
from lab.valuation import audited
from lab.target_data import series, realized
from lab.walk import digest

D = ROOT/'lab'/'data'
R = ROOT/'lab'/'results'/'targets'
K = ['date','ticker']
# A conservative floor on reuse of the four valuation-only histories. They
# were assembled after the annual fits. Never revise a historical fold.
RESEARCH_SNAPSHOT = '2026-12-27'


def require(ok,reason):
    if not ok:
        raise ValueError(reason)


def save(df,name):
    args = {'compression':{'method':'gzip','mtime':0,'compresslevel':5}} if name.endswith('.gz') else {}
    df.to_csv(HERE/name,index=False,**args)


def replacement_rows(old,new):
    """Flag any changed column, including missing-to-populated and the reverse."""
    require(old[K].equals(new[K]),'Unaligned accounting rows')
    flags={}
    for c in old:
        if c.startswith(('f_','v_')):
            # The bundled fundamental table rounds fields to eight significant digits.
            flags[c]=~np.isclose(old[c],new[c],rtol=5.1e-8,atol=0,equal_nan=True)
        elif c not in K:
            flags[c]=~(old[c].eq(new[c])|(old[c].isna()&new[c].isna()))
    changed=pd.DataFrame(flags)
    return changed.any(axis=1)


def release(rows,issuer,clock):
    """Filter inconsistent registrants and apply the later public clock per accession.

    A delayed release superseded before it was available cannot overwrite a
    newer account. Conservatively omit it from every reconstructed state.
    """
    candidates=[]
    for filed,accn,form,parts in rows:
        source=clock.get(accn)
        report=dict(issuer_id=issuer,accession=accn,companyfacts=filed,
                    sub_filed=None,accepted=None,form=form,rule='unchanged')
        if source:
            report.update(sub_filed=source.filed,accepted=source.accepted)
            if source.issuer_id!=issuer:
                report['rule']='review_primary_cik'
            elif max(source.filed,source.accepted)>filed:
                report['rule']='delay'
        elif 2000+int(accn.split('-')[1])>int(filed[:4]):
            report['rule']='accession_year_conflict'
        else:
            report['rule']='no_acceptance_record'
        public=max([v for v in (filed,report['sub_filed'],report['accepted']) if v])
        candidates.append((report,[public,accn,form,parts]))
    for i,(report,row) in enumerate(candidates):
        if report['rule']=='delay' and i+1<len(candidates):
            if candidates[i+1][0]['companyfacts']<row[0]:
                # Do not "fix" a backdated filing by applying it over more recent facts.
                report['rule']='superseded'
    return candidates


def sec_repairs(original):
    """Replay all affected issuers from original facts, including prior-period operands."""
    sub=pd.read_csv(D/'identity_events.csv.gz')
    require(sub.classification_accession.is_unique,'Ambiguous SEC accession')
    clock={r.classification_accession:r for r in sub.itertuples()}
    decisions=[]
    changes={'corrected':[],'confirmed':[]}
    touched={key:set() for key in changes}
    with gzip.open(D/'fund_accessions.jsonl.gz','rt') as f:
        for line in f:
            cik,_,rows=json.loads(line)
            candidates=release(rows,f'SEC:{cik:010d}',clock)
            decisions.extend(rep for rep,_ in candidates)
            for version in changes:
                if all(rep['rule'] in (['unchanged','no_acceptance_record'] if version=='corrected'
                                        else ['unchanged']) for rep,_ in candidates):
                    continue
                allow={'unchanged','delay'}
                if version=='corrected':
                    allow.add('no_acceptance_record')
                events=sorted([row for rep,row in candidates if rep['rule'] in allow])
                changes[version].extend(dict(cik=cik,**event) for event in sec.events(events))
                touched[version].add(cik)
    audit=pd.DataFrame(decisions)
    require(not audit.duplicated(['accession','issuer_id']).any(),'Duplicate raw accession')
    save(audit[audit.rule.ne('unchanged')],'accession_review.csv')
    cols=['companyfacts','sub_filed','accepted']
    audit['clock']=audit[cols].max(axis=1)
    log=original[K+['cik','filing_date','accession']].copy()
    log['issuer_id']='SEC:'+log.cik.astype(str).str.zfill(10)
    log=log.merge(audit[['issuer_id','accession','rule','clock']],on=['issuer_id','accession'],
                  how='left',validate='m:1')
    require(log.rule.notna().equals(log.filing_date.notna()),'Untraceable financials')
    log['early']=(pd.to_datetime(log.date)-pd.to_datetime(log.clock)).dt.days.lt(sec.LAG)
    crosswalk=pd.read_csv(D/'fund_ids.csv',keep_default_na=False)
    base=original.sort_values(K).reset_index(drop=True)
    for version,records in changes.items():
        obs=sec.screen(pd.DataFrame(records))
        group=base[base.cik.isin(touched[version])].reset_index(drop=True)
        fixed=sec.join_panel(group[K],crosswalk,obs)[base.columns].reset_index(drop=True)
        different=replacement_rows(group,fixed)
        patch=fixed.loc[different]
        # Preserve precision of the baseline so unchanged ratios cannot break existing ties.
        patch.to_csv(HERE/f'fundamentals_{version}.csv.gz',index=False,float_format='%.8g',
                     compression={'method':'gzip','mtime':0})
        repaired=apply_fundamentals(base,version)
        check=repaired.loc[repaired.filing_date.notna(),K+['accession','cik']].copy()
        check['issuer_id']='SEC:'+check.cik.astype(str).str.zfill(10)
        check=check.merge(audit,on=['issuer_id','accession'],validate='m:1',how='left')
        require(len(check)>0 and check.rule.isin({'unchanged','delay'}|
                    ({'no_acceptance_record'} if version=='corrected' else set())).all(),
                'Unreviewed release in repaired dataset')
        require((pd.to_datetime(check.date)-pd.to_datetime(check.clock)).dt.days.ge(sec.LAG).all(),
                'Repaired SEC features predate availability')
        log=log.merge(patch[K+['accession','filing_date']].rename(
            columns={c:f'{version}_{c}' for c in ('accession','filing_date')}).assign(**{version:True}),
            on=K,how='left',validate='1:1')
        log[version]=log[version].eq(True)
        print(version, len(patch),'rows recomputed differently.',len(check),'rows with a dated report.',flush=True)
    save(log.loc[log.early|log.corrected|log.confirmed],'financial_review.csv')
    return log,audit


def apply_fundamentals(panel,version='corrected'):
    """Replace dated fields only. Call before any imputation, ranking or fitting."""
    require(version in {'corrected','confirmed'},'Unknown release policy')
    changes=pd.read_csv(HERE/f'fundamentals_{version}.csv.gz')
    require(not panel.duplicated(K).any() and not changes.duplicated(K).any(),'Duplicate decision')
    src=changes.set_index(K)
    require(set(src.columns).issubset(panel.columns),'Pass raw SEC fields before ranking')
    result=panel.copy()
    keys=pd.MultiIndex.from_frame(result[K])
    mask=keys.isin(src.index)
    values=src.reindex(keys[mask])
    require(np.array_equal(pd.to_numeric(result.loc[mask,'cik']).to_numpy(),values.cik.to_numpy()),
            'Issuer changed since SEC corrections were reviewed')
    # A missing replacement is intentionally retained, never coalesced to old facts.
    for c in src.columns.drop('cik'):
        result.loc[mask,c]=values[c].to_numpy()
    return result


def valuation_repairs(z):
    """Measure candidate labels using existing verified supplements, without changing eligibility."""
    market,marks,events,_=series()
    original=realized(z[K+['entry']],market,marks,events)
    pd.testing.assert_frame_equal(z,original,check_exact=True)
    block=z[z.ticker.isin({'DISH','DRE','PARA','WBD'})].reset_index(drop=True)
    (new_market,new_marks,new_events),updated,hashes=audited(block)
    require(hashes==json.loads((R/'valuation_sources.json').read_text()),'Valuation source changed')
    pd.testing.assert_frame_equal(new_market,market,check_exact=True)
    require(block[K+['entry']].equals(updated[K+['entry']]),'Eligibility changed')
    for field in ('total','loss','beat'):
        have=block[field].notna()
        require(np.allclose(block.loc[have,field],updated.loc[have,field]),'Prior outcome changed')
        require((have|updated[field].isna()|block.end.notna()).all(),'Immature label')
    candidates=updated.loc[block.total.isna()&updated.total.notna()].copy()
    candidates['original_status']=block.loc[candidates.index,'status']
    candidates['original_missing']=block.loc[candidates.index,'missing_sessions']
    candidates['snapshot']=RESEARCH_SNAPSHOT
    candidates['use_after']=candidates[['end','available','snapshot']].max(axis=1)
    candidates['quality']=np.where(candidates.ticker=='DRE','hold_missing_dividends','candidate')
    require((candidates.missing_sessions==0).all(),'Incomplete drawdown path')
    require(all(pd.notna(market.at[r.entry,r.ticker]) for r in candidates.itertuples()),
            'No real entry for label recovery')
    save(candidates,'valuation_candidates.csv')
    return candidates,market,new_marks,new_events


def research_outcomes(z,cutoff):
    """Separate research labels. Never retrofit estimates into existing historical fits."""
    extra=pd.read_csv(HERE/'valuation_candidates.csv')
    require(extra.use_after.ge(RESEARCH_SNAPSHOT).all() and extra.use_after.ge(extra.end).all()
            and extra.use_after.ge(extra.available).all(),'Invalid research publication cutoff')
    rows=extra[(extra.quality=='candidate')&(extra.use_after<cutoff)].set_index(K)
    require(not z.duplicated(K).any() and rows.index.is_unique,'Duplicate research return')
    result=z.copy()
    keys=pd.MultiIndex.from_frame(z[K])
    which=keys.isin(rows.index)
    matches=rows.reindex(keys[which])
    require(result.loc[which,'status'].eq('unresolved').all(),'Cannot revise existing training label')
    require((matches.entry.to_numpy()==result.loc[which,'entry'].to_numpy()).all(),'Entry changed')
    require((matches.end.to_numpy()==result.loc[which,'end'].to_numpy()).all(),'Outcome date changed')
    for col in ('beat','total','loss','missing_sessions'):
        result.loc[which,col]=matches[col].to_numpy()
    result.loc[which,'available']=matches.use_after.to_numpy()
    result.loc[which,'status']='research_supplement'
    return result
