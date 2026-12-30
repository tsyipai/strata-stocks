"""Offline source, input-clock, selection separation and valuation checks. Never simulates a portfolio."""
import gzip, json, re, html, hashlib
from datetime import datetime,timezone
from pathlib import Path
import numpy as np
import pandas as pd
from .overlay import apply,HERE,require
from phase3.engine import Tape
ROOT=HERE.parents[1]

def evidence():
    manifest=json.loads((HERE/'sources.json').read_text())
    compressed={k:gzip.decompress((HERE/(k+'.gz')).read_bytes()) for k in manifest if not k.endswith('zip')}
    for k,v in compressed.items():
        require(hashlib.sha256(v).hexdigest()==manifest[k]['sha256'],'Source mismatch '+k)
    for key,terms in {'efrx':['$26.04','0.3306','no election was made'],'eact797':['0.3306','$26.04'],
          'elo':['0.2909','$50.50','$72.15'],'echt174':['0.48908178','$100.00'],
          'ebkr942':['1:1 basis','$17.50'],'erai':['0.5260','$29.44','$69.25'],
          'ar8k':['one share of Arconic Corporation common stock for every four shares']}.items():
        plain=' '.join(html.unescape(re.sub('<[^<>]+>',' ',compressed[key].decode(errors='replace'))).split())
        for token in terms:require(token in plain,'Missing filing term '+key+': '+token)
    records=json.loads(re.search(r'data = (\[.*?\])',compressed['arncchi'].decode()).group(1))
    q=pd.read_csv(HERE/'daily.csv')
    child=q[q.symbol=='ARNC'].set_index('date')
    checks=0
    for rec in records:
        d=str(datetime.fromtimestamp(rec['d'],timezone.utc).date())
        if d>'2020-12-31':continue
        require(abs(child.at[d,'close']-float(rec['v']))<.0001,'Disputed spin child price')
        require(f'new Date("{d[:7]}-01"), y: {float(rec["v"]):.2f}'.encode() in compressed['arncstock'],'ARNC cross-check')
        checks+=1
    require(checks==9,'ARNC endpoint count')
    return q

def panel(m):
    x=pd.read_parquet(ROOT/'phase2/inputs.parquet')
    x=x[x.date>='2010-12'].copy()
    require(len(x)==88090 and x.date.nunique()==180,'Study panel dimensions')
    keys=['date','ticker']
    require(not x.duplicated(keys).any(),'Duplicate signal')
    a=pd.read_csv(ROOT/'lab/data/members.csv')
    a=a[a.date.isin(x.date)]
    i=pd.read_csv(ROOT/'lab/data/intervals.csv',keep_default_na=False)
    a=a.merge(i[['ticker','start_date','end_date']],on=['ticker','start_date'],how='left',validate='m:1')
    require(((a.start_date<=a.date)&(a.end_date.eq('')|(a.end_date>a.date))).all(),'Membership outside interval')
    a=a.merge(x[keys+['security','entry','start_date','n_tone','f_sales_yoy','f_roa','y_end12','y_known12']],
              on=keys+['entry','start_date'],how='left',validate='1:1')
    require(a.security.count()==len(x),'Orphan candidates')
    a['removedBy2025']=a.end_date.ne('')&(a.end_date<='2025-12-31')
    coverage=a.assign(rows=1).groupby('removedBy2025')[['rows','security','n_tone','f_sales_yoy','f_roa','y_end12','y_known12']].count()
    require(x.security.notna().all() and not x.issuer.str.startswith('UNKNOWN:').any(),'Incomplete identifier')
    for col in ('classification_date','filing_date','news_date','float_date'):
        lag=pd.to_datetime(x.date)-pd.to_datetime(x[col])
        require(lag.dropna().dt.days.ge(2).all(),'Information lag '+col)
    require((x.n_tone.isna()|(x.news_date>=x.start_date)).all(),'Pre-membership news')
    for k in ('cpi','unemployment','payroll','production'):
        require(x[k+'_screen'].le(x.date).all(),'Late macro observation')
    for n in ('1','3','6','12'):
        k=x['y_known'+n]
        valid=k.notna()
        require(valid.equals(x['y_ret'+n].notna()),'Outcome missing clock')
        require((k[valid]>=x.loc[valid,'y_end'+n]).all() and (k[valid]<='2025-12-31').all(),'Outcome timestamp')
        require(((x['y_end'+n]=='2020-03-31') & x.ticker.eq('ARNC') & valid).sum()==1,'Legacy anchor label count')
    for day,rows in x.groupby('date'):
        j=m.calendar.get_loc(day)
        require(rows.entry.eq(m.calendar[j+1]).all() and m.calendar[j+2][:7]!=day[:7],'Trading lag')
        p=m.px.loc[:,rows.ticker].iloc[j-252:j+1]
        require(len(p)==253 and np.isfinite(p).all().all() and p.gt(0).all().all(),'Incomplete quote history')
        require(np.allclose(p.iloc[-22]/p.iloc[0]-1,rows.mom),'Momentum uses incorrect window')
    return coverage

def audit():
    quotes=evidence()
    m=Tape()
    x=m.px.copy()
    raw=m.marks.copy()
    z=pd.read_csv(ROOT/'phase3/flags.csv')
    def value(r):return m.value(r.ticker,r.security,r.entry,r.end)
    before=[value(r) for r in z.itertuples()]
    require(all(v.unresolved for v in before) and np.allclose([v.curve[-1]-1 for v in before],z.gross),'Original flags')
    apply(m)
    entries=m.valuation_entries
    def changes(old,new):
        return {(str(old.index[i]),str(old.columns[j])) for i,j in np.argwhere((old.notna() & old.ne(new)).values)}
    allowed={(d,'ARNC') for d in ['2020-03-27','2020-03-30','2020-03-31']}
    require(changes(x,entries)==allowed and entries.isna().equals(x.isna()),'Unexpected changes to entry anchors')
    require(changes(raw,m.marks)==allowed|{('2020-04-01','ARNC')},'Unexpected overwrites')
    extra=int((m.marks.notna()&raw.isna()).sum().sum())
    after=[value(r) for r in z.itertuples()]
    z['revised']=[v.curve[-1]-1 for v in after]
    z['resolved']=[not v.unresolved for v in after]
    require(z.resolved.equals(~z.ticker.isin(['BRCM','TEG'])),'Unexpected flag resolution')
    require(all(v.missing==0 or v.unresolved for v in after),'Incomplete valuations')
    require(np.allclose(z.loc[~z.resolved,'gross'],z.loc[~z.resolved,'revised']),'Changed unresolved paths')
    # Independent nominal-close reconstruction of both ARNC legs and share equivalents.
    wide=quotes.pivot(index='date',columns='symbol',values='close')
    actual=m.marks.loc['2020-04-01':'2020-12-31','ARNC']
    np.testing.assert_allclose(actual,wide.loc[actual.index,'HWM']+.25*wide.loc[actual.index,'ARNC'],atol=.00003)
    # WIKI AGN history carries two small, potentially misattributed dividends.
    # Quantify the gap against nominal prices separately from the vendor path.
    gap=m.marks.loc['2014-07-01':'2014-12-31','FRX']-(26.04+.3306*wide['ACT'].dropna())
    changes=gap.index[(gap.diff()>.01)].tolist()
    require(changes==['2014-08-13','2014-11-18'] and gap.abs().max() < .039,'Actavis dividend uncertainty')
    print('Maximum FRX gap to raw close',gap.abs().max())
    for name,start,anchor in [('LEG','2020-04-01',24.42),('TIF','2020-04-01',129.34)]:
        shares=1.
        for row in quotes[quotes.symbol.eq(name)].itertuples():
            shares+=row.distribution*shares/row.close
            require(np.isclose(m.marks.at[row.date,name],row.close*shares),'Dividend method '+name)
        require(m.value(name,'dummy','2020-04-30','2020-05-29').curve is None,'New entry from valuation price')
    corrected=m.marks.copy()
    apply(m)
    require(x.equals(m.px) and corrected.equals(m.marks),'Mutation or non-idempotent overlay')
    coverage=panel(m)
    grouped=z.groupby(['ticker','entry','end','gross','revised','resolved']).size().rename('exposures').reset_index()
    m.marks.at['2020-05-04','ARNC']=10000
    try:apply(m)
    except ValueError as e:require('Conflicting marks' in str(e),'Incorrect failure')
    else:raise AssertionError('Conflicting mark accepted')
    print('Added closes',extra,'repaired',int(z.resolved.sum()),'of',len(z),'prior flags')
    return {'audit_impact.csv':grouped,'audit_coverage.csv':coverage.reset_index()}

if __name__=='__main__':
    for name,rows in audit().items():
        print(rows.to_string(index=False))
        data=rows.to_csv(index=False,float_format='%.10g').encode()
        path=HERE/name
        if path.exists():require(data==path.read_bytes(),'Audit changed '+name)
        else:path.write_bytes(data)
