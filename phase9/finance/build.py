"""Rebuild or verify the monthly SEC panel offline. See README.md."""
import argparse
from collections import Counter
from datetime import date, timedelta
import io
import lzma
import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd

if __package__:
    from . import metrics
else:
    import metrics

HERE = Path(__file__).resolve().parent
SOURCE = HERE / 'source'
K = ['date', 'ticker']
FIRST, LAST = '2009-12-30', '2024-12-30'
LAG, STALE, FLOAT_AGE = 2, 210, 610
CUTOFF = (date.fromisoformat(LAST) - timedelta(days=LAG)).isoformat()
FIELDS = ('f_sales_yoy f_sales_accel f_earnings_yoy f_earnings_accel f_roa '
          'f_operating_margin f_leverage f_cash_assets f_asset_growth f_cashflow_assets '
          'f_accruals v_book_float v_earnings_float v_sales_float v_cashflow_float '
          'f_filing_age v_float_age').split()
DATA = ['cik','filing_date','accession','form','period_end','float_date'] + FIELDS


def require(test, message):
    if not test:
        raise ValueError(message)


def dated(df):
    return df.loc[df.date.between(FIRST, LAST)].reset_index(drop=True)


def publication(identity, facts, events):
    """No retrospective sector labels. Keep FDIC mapping but omit assumed reporting times."""
    p = identity.merge(facts[K+DATA], on=K, how='left', validate='1:1')
    p = p.rename(columns={'historical_sector':'sector','historical_industry':'industry'})
    sec = p.identity_status.eq('sec')
    correct = p.issuer_id.str[4:].where(sec, '0').astype(int)
    require(((p.cik==correct) | (p.cik.eq(0) & p.ticker.isin(['ACS','JAVA']))).all(),
            'issuer conflicts with CIK')
    p['cik'] = correct
    p['sector_reliable'] = sec & p.classification_accession.notna() & p.sector.ne('Unknown')
    p.loc[~p.sector_reliable, ['sector','industry']] = 'Unknown'
    p.loc[~p.sector_reliable, ['historical_sic','classification_date',
                              'classification_source','classification_accession']] = None
    clocks = events.rename(columns={'classification_accession':'accession','form':'sec_form',
                                   'filed':'sec_filed','accepted':'sec_accepted'})
    return p.merge(clocks[['issuer_id','accession','sec_form','sec_filed','sec_accepted']],
                   how='left', on=['issuer_id','accession'], validate='m:1')


def save_panel(p):
    temp = HERE / 'panel.tmp'
    p.to_parquet(temp, index=False, compression='zstd', compression_level=7)
    temp.replace(HERE / 'panel.parquet')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def frame_digest(df):
    return hashlib.sha256(df[K+DATA].to_csv(index=False, float_format='%.8g').encode()).hexdigest()


def identity_panel(members, events):
    """Resolve as-of registrant intervals and latest visible SIC."""
    links = pd.read_csv(SOURCE/'mapping.csv', keep_default_na=False)
    for ticker, cik in [('ACS',2135),('JAVA',709519)]:
        links.loc[links.ticker==ticker,'cik'] = cik
    z = members.merge(links,on='ticker',how='left')
    z = z[(z.start<=z.date)&((z.end=='')|(z.date<z.end))].reset_index(drop=True)
    require(z[K].equals(members[K]), 'ambiguous or missing ticker interval')
    z['issuer_id'] = z.cik.map(lambda v: f'SEC:{v:010d}')
    for bank, cert in [('FRC','59017'),('SBNY','57053')]:
        z.loc[z.ticker==bank,'issuer_id'] = 'FDIC:'+cert
    require((z.security_id.str.rsplit(':',n=1).str[0]==z.issuer_id).all(),'security mapping')
    z['identity_status'] = np.where(z.cik>0, 'sec','fdic')
    z['cutoff'] = pd.to_datetime(z.date)-pd.Timedelta(days=LAG)
    t = events.assign(visible=pd.to_datetime(events.classification_date))
    x = pd.merge_asof(z.sort_values('cutoff',kind='stable'),
                      t.sort_values(['visible','classification_accession']),
                      left_on='cutoff',right_on='visible',by='issuer_id',direction='backward')
    x.loc[(x.cutoff-x.visible).dt.days+LAG>550, 'historical_sic'] = None
    ranges = pd.read_csv(SOURCE/'ranges.csv')
    groups = {f'{i:04d}':r.sector for r in ranges.itertuples() for i in range(r.low,r.high+1)}
    x['historical_sector'] = x.historical_sic.map(groups).fillna('Other').where(x.historical_sic.notna(),'Unknown')
    x['historical_industry'] = ('SIC '+x.historical_sic).fillna('Unknown')
    return x[K+['issuer_id','security_id','identity_status','historical_sector','historical_industry',
                'historical_sic','classification_date','classification_accession','classification_source','cik']]


def release(cik, rows, clock, counts):
    """Include only corroborated filings and suppress delayed records already superseded at release."""
    require([(r[0],r[1]) for r in rows]==sorted((r[0],r[1]) for r in rows),
            'accession order')
    candidates = []
    seen = set()
    for filed, acc, form, parts in rows:
        require(acc not in seen and form in metrics.ALLOW, 'duplicate or unsupported accession')
        seen.add(acc)
        require(all(end<=filed for end,*_ in parts),'future statement')
        require(all(0<=priority<len(metrics.FIELDS[key]) and
                    (1<=n<=4 if key in metrics.FLOW else n==0) and abs(value)<=1e14
                    for end,n,key,priority,value in parts), 'invalid fact')
        meta = clock.get(acc)
        if meta is None:
            counts['unconfirmed'] += 1
            continue
        if meta.issuer_id!=f'SEC:{cik:010d}':
            counts['issuer_conflict'] += 1
            continue
        require(meta.form.removesuffix('/A')==form.removesuffix('/A'),'form family conflict')
        if meta.form!=form:
            counts['amendment_suffix_differs'] += 1
        public = max(filed,meta.filed,meta.accepted)
        candidates.append((public,acc,form,parts,filed))
    result = []
    for i,(public,acc,form,parts,filed) in enumerate(candidates):
        if public>filed:
            if any(day<=public and later<public for day,_,_,_,later in candidates[i+1:]):
                counts['superseded'] += 1
                continue
            counts['delayed'] += 1
        result.append((public,acc,form,parts))
    counts['confirmed'] += len(result)
    return sorted(result)


def reconstruct(events, identity):
    clock = {r.classification_accession:r for r in events.itertuples()}
    counts = Counter()
    obs = []
    seen = set()
    with lzma.open(SOURCE/'accessions.jsonl.xz','rt') as stream:
        for line in stream:
            cik, rows = json.loads(line)
            require(cik not in seen and max(r[0] for r in rows)<=CUTOFF, 'issuer archive')
            seen.add(cik)
            counts['accessions'] += len(rows)
            records = release(cik,rows,clock,counts)
            prior = {}
            for day,acc,form,parts in records:
                if form.endswith('/A') or clock[acc].form.endswith('/A'):
                    counts['amendments_either_source'] += 1
                changed = 0
                for end,n,key,priority,value in parts:
                    k = (end,n,key)
                    if k in prior and prior[k]!=value:
                        changed += 1
                    prior[k] = value
                if changed:
                    counts['accessions_changing_old_cells'] += 1
                    counts['changed_old_cells'] += changed
            obs.extend(dict(cik=cik,**r) for r in metrics.events(records))
    table = metrics.join_panel(identity, metrics.screen(pd.DataFrame(obs)))
    # Match historical decimal precision, including the original CSV reader.
    rounded = pd.read_csv(io.StringIO(table[K+DATA].to_csv(index=False,float_format='%.8g')))
    return publication(identity.drop(columns='cik'), rounded, events), dict(counts)


def sources():
    manifest = json.loads((HERE/'sources.json').read_text())
    for name,sha in manifest['local'].items():
        require(digest(SOURCE/name)==sha, f'input changed: {name}')
    events = pd.read_parquet(SOURCE/'clock.parquet')
    require(events.classification_accession.is_unique and
            events[['accepted','filed','issuer_id','historical_sic']].notna().all().all() and
            events.classification_date.eq(events[['filed','accepted']].max(axis=1)).all(),
            'incomplete or ambiguous clock')
    members = pd.read_parquet(SOURCE/'members.parquet')
    require(len(members)==91021 and members.date.nunique()==181 and
            not members.duplicated(K).any() and not members.duplicated(['date','security_id']).any(),
            'member keys')
    return members,events,manifest


def days(later, earlier):
    return (pd.to_datetime(later)-pd.to_datetime(earlier)).dt.days


def check_panel(p, members, events, manifest):
    require(p[K+['security_id']].equals(members),'membership or order')
    require(p.issuer_id.notna().all() and not np.isinf(p[FIELDS].to_numpy()).any(),'bad data')
    filed = p.accession.notna()
    require(p.filing_date.notna().equals(filed) and p.period_end.notna().equals(filed)
            and p.loc[~filed,FIELDS].isna().all().all(),'unattributed value')
    valid = p.loc[filed]
    require(valid.f_filing_age.ge(LAG).all() and valid.f_filing_age.eq(
            days(valid.date,valid.filing_date)).all(),'filing lag')
    require(days(valid.date,valid.period_end).between(0,STALE).all() and
            (valid.period_end<=valid.filing_date).all(),'statement vintage')
    require(p.v_float_age.notna().equals(p.float_date.notna()) and
            p.loc[p.float_date.isna(),[c for c in FIELDS if c.startswith('v_')]].isna().all().all(),
            'unattributed float')
    f = p.loc[p.float_date.notna()]
    require(f.v_float_age.eq(days(f.date,f.float_date)).all() and
            f.v_float_age.between(0,FLOAT_AGE).all() and (f.float_date<=f.filing_date).all(),
            'float vintage')
    index = events.set_index('classification_accession')
    q = index.reindex(valid.accession)
    for k,v in [('issuer_id','issuer_id'),('sec_filed','filed'),('sec_accepted','accepted'),
                ('sec_form','form'),('filing_date','classification_date')]:
        require(np.array_equal(valid[k].to_numpy(),q[v].to_numpy()), f'financial metadata: {k}')
    known = p[p.sector_reliable]
    require(p.sector_reliable.equals(p.classification_accession.notna()) and
            p.sector_reliable.equals(p.sector.ne('Unknown')) and
            days(known.date,known.classification_date).between(LAG,550).all(),'sector clock')
    q = index.reindex(known.classification_accession)
    for k in ['issuer_id','classification_date','historical_sic','classification_source']:
        require(np.array_equal(known[k].to_numpy(),q[k].to_numpy()), f'classification metadata: {k}')
    require(frame_digest(p)==manifest['archive']['confirmed_panel_csv_8g'],'historical confirmation')


def compare(p, events):
    """Reconcile keyed changes with original and permissive policies. No predictors use this table."""
    patches = pd.read_parquet(SOURCE/'replacements.parquet')
    def policy(name):
        return patches.loc[patches.policy.eq(name),K+DATA].set_index(K)
    base = policy('legacy')
    out = {}
    for name in ['corrected','confirmed']:
        patch = policy(name)
        a = base.copy()
        a.loc[patch.index] = patch
        if name=='confirmed':
            pd.testing.assert_frame_equal(a, p.set_index(K).loc[a.index,DATA],check_exact=True)
        changed = ~(a.eq(base)|(a.isna()&base.isna()))
        out[name] = dict(replaced=len(patch),
                         december=int((patch.index.get_level_values('date').str[5:7]=='12').sum()),
                         changed=int(changed.any(axis=1).sum()),
                         numeric=int(changed[FIELDS].any(axis=1).sum()),
                         ratios=int(changed[FIELDS[:-2]].any(axis=1).sum()),
                         lost=int((base.filing_date.notna()&a.filing_date.isna()).sum()),
                         gained=int((base.filing_date.isna()&a.filing_date.notna()).sum()))
    old = base.reset_index().merge(events[['classification_accession','classification_date']],
                         left_on='accession',right_on='classification_accession',how='left',validate='m:1')
    early = days(old.date,old.classification_date)<LAG
    out['legacy_too_early'] = old[early].groupby('ticker').size().to_dict()
    return out


def reports(p, events, counts):
    coverage = p.groupby('date')[['filing_date']+FIELDS].count()
    coverage.insert(0,'members',p.groupby('date').size())
    coverage.insert(1,'classified',p.groupby('date').sector_reliable.sum())
    december = p[p.date.str[5:7]=='12']
    annual = dict(rows=len(december),present=december[['filing_date']+FIELDS].count().to_dict(),
                  all_ratios=int(december[FIELDS[:-2]].notna().all(axis=1).sum()))
    summary = dict(december=annual,first=p.date.min(),last=p.date.max(),months=p.date.nunique(),
        members=len(p),tickers=p.ticker.nunique(),issuers=p.issuer_id.nunique(),
        no_sector=int((~p.sector_reliable).sum()), missing= p[['filing_date']+FIELDS].isna().sum().to_dict(),
        all_ratios=int(p[FIELDS[:-2]].notna().all(axis=1).sum()),
        no_ratios=int(p[FIELDS[:-2]].isna().all(axis=1).sum()),
        clock=counts, policies=compare(p,events),
        latest_suffix_conflict=int((p.form.notna()&p.form.ne(p.sec_form)).sum()),
        age_days=pd.DataFrame(dict(filing=p.f_filing_age,statement=days(p.date,p.period_end),
            reported_after_end=days(p.filing_date,p.period_end),public_float=p.v_float_age))
            .quantile([0,.5,.9,1]).to_dict())
    return {'audit.json':json.dumps(summary,indent=2,sort_keys=True)+'\n',
            'coverage.csv':coverage.to_csv()}


def verify(replay=False, rebuild=False):
    members, events, manifest = sources()
    identity = identity_panel(members, events)
    if replay or rebuild:
        p, counts = reconstruct(events,identity)
        check_panel(p,members,events,manifest)
        if rebuild:
            save_panel(p)
        else:
            pd.testing.assert_frame_equal(p,pd.read_parquet(HERE/'panel.parquet'),check_exact=True)
    else:
        p = pd.read_parquet(HERE/'panel.parquet')
        check_panel(p,members,events,manifest)
        expected = publication(identity.drop(columns='cik'),p,events)
        pd.testing.assert_frame_equal(p,expected,check_exact=True)
        counts = json.loads((HERE/'audit.json').read_text())['clock']
    for name, content in reports(p,events,counts).items():
        if rebuild:
            (HERE/name).write_text(content)
        else:
            require((HERE/name).read_text()==content,name)
    return len(p)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--replay',action='store_true',help='reconstruct and compare every financial field')
    parser.add_argument('--rebuild',action='store_true',help='reconstruct and update panel and summaries')
    args = parser.parse_args()
    print(verify(args.replay,args.rebuild),'member rows verified')
