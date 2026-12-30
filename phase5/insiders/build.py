"""SEC Form 4 direct evidence. Train and score only on dated submissions."""
import csv
import hashlib
import json
from zipfile import ZipFile

import numpy as np
import pandas as pd

from .fetch import HERE, QUARTERS, file_for, links, INDEX
ROOT=HERE.parents[1]
INPUT=ROOT/'phase2/inputs.parquet'
KEY=['date','ticker']
WINDOWS=(30,90,180)
LAG=3
IDENT='ACCESSION_NUMBER'

def require(predicate,msg):
    if not predicate:raise ValueError(msg)

def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def save(p,b):
    if p.exists():
        require(p.read_bytes()==b,'Unexpected changed output '+p.name)
    else:
        with p.open('xb') as f:f.write(b)

def universe():
    a=pd.read_parquet(INPUT,columns=KEY+['issuer'])
    a=a[a.date>='2010-12'].reset_index(drop=True)
    require(len(a)==88090 and not a.duplicated(KEY).any(),'Unexpected panel')
    return a

def table(z,stem,columns):
    with z.open(stem+'.tsv') as f:
        return pd.read_csv(f,sep='\t',encoding='latin1',quoting=csv.QUOTE_NONE,
                           usecols=[IDENT]+columns.split(),keep_default_na=False,dtype=str)

def dates(s):
    return pd.to_datetime(s,format='%d-%b-%Y',errors='coerce')

def extract(q,issuers):
    raw=file_for(q)
    with ZipFile(raw) as z:
        sub=table(z,'SUBMISSION','FILING_DATE DOCUMENT_TYPE ISSUERCIK')
        owner=table(z,'REPORTINGOWNER','RPTOWNERCIK RPTOWNER_RELATIONSHIP')
        t=table(z,'NONDERIV_TRANS','NONDERIV_TRANS_SK SECURITY_TITLE TRANS_DATE TRANS_FORM_TYPE TRANS_CODE EQUITY_SWAP_INVOLVED TRANS_SHARES TRANS_PRICEPERSHARE TRANS_ACQUIRED_DISP_CD DIRECT_INDIRECT_OWNERSHIP')
    require(not sub[IDENT].duplicated().any(),'Duplicate filing in '+q)
    sub['issuer']='SEC:'+sub.ISSUERCIK.str.zfill(10)
    sub['filed']=dates(sub.FILING_DATE)
    quarter=pd.Period(q,freq='Q')
    require(sub.filed.notna().all() and sub.filed.between(quarter.start_time,quarter.end_time).all(),'Outside '+q)
    count=dict(quarter=q,sha256=digest(raw),bytes=raw.stat().st_size,filings=len(sub),
               form4=int(sub.DOCUMENT_TYPE.eq('4').sum()),nonDerivativeTransactions=len(t))
    sub=sub[(sub.DOCUMENT_TYPE=='4') & sub.issuer.isin(issuers)].copy()
    # Do not multiply reported share counts by the number of listed parties.
    single=owner[~owner[IDENT].duplicated(keep=False)].copy()
    single=single[single.RPTOWNERCIK.str.fullmatch('[0-9]{1,10}') & single.RPTOWNERCIK.str.contains('[1-9]')].copy()
    single['owner']=single.RPTOWNERCIK.str.zfill(10)
    single['officer']=single.RPTOWNER_RELATIONSHIP.str.contains('Officer',case=False)
    single['director']=single.RPTOWNER_RELATIONSHIP.str.contains('Director',case=False)
    t=t[(t.TRANS_FORM_TYPE=='4') & t.TRANS_CODE.isin(['P','S'])]
    t=t.merge(sub[[IDENT,'issuer','filed']],on=IDENT,validate='m:1')
    count['issuerPS']=len(t)
    t=t.merge(single[[IDENT,'owner','officer','director']],on=IDENT,validate='m:1')
    count['singlePS']=len(t)
    t['traded']=dates(t.TRANS_DATE)
    t['shares']=pd.to_numeric(t.TRANS_SHARES,errors='coerce')
    t['price']=pd.to_numeric(t.TRANS_PRICEPERSHARE,errors='coerce')
    t['direct']=t.DIRECT_INDIRECT_OWNERSHIP=='D'
    t['purchase']=t.TRANS_CODE=='P'
    t['amount']=t.shares*t.price
    titles=t.SECURITY_TITLE.str.lower()
    ok=(titles.str.contains(r'\b(?:common|ordinary|capital stock)\b') &
        ~titles.str.contains(r'preferred|option|warrant|restricted|unit|derivative|phantom|convertible|debenture|right|depositary|note') &
        t.EQUITY_SWAP_INVOLVED.isin(['false','0']) & t.DIRECT_INDIRECT_OWNERSHIP.isin(['D','I']) &
        t.TRANS_ACQUIRED_DISP_CD.eq(t.TRANS_CODE.map({'P':'A','S':'D'})) &
        t.price.gt(0) & t.shares.gt(0) & np.isfinite(t.amount) & t.traded.le(t.filed))
    t=t.loc[ok].copy()
    count['retained']=len(t)
    count['purchaseRows']=int(t.purchase.sum())
    count['saleRows']=int((~t.purchase).sum())
    count['distinctFilings']=int(t[IDENT].nunique())
    require(len(t)>0 and count['purchaseRows'] and count['saleRows'],'No valid observations for '+q)
    t=t.rename(columns={IDENT:'accession','NONDERIV_TRANS_SK':'source_id'})
    t['source_id']=pd.to_numeric(t.source_id,errors='raise').astype('int64')
    t['quarter']=q
    cols='quarter accession source_id issuer filed traded owner officer director direct purchase shares price amount'.split()
    return t[cols],count


def events():
    records=[]
    reports=[]
    urls=links()
    issuers=set(universe().issuer)
    for q in QUARTERS:
        rows,count=extract(q,issuers)
        records.append(rows)
        reports.append(dict(**count,url=urls[q]))
        print(q,len(rows),flush=True)
    full=pd.concat(records,ignore_index=True).sort_values(['issuer','filed','accession','source_id']).reset_index(drop=True)
    require(not full.duplicated(['quarter','accession','source_id']).any(),'Duplicate transactions')
    require(full.groupby('accession').quarter.nunique().max()==1,'Filing in two quarters')
    save(HERE/'transactions.parquet',full.to_parquet(index=False,compression='zstd'))
    save(HERE/'quarters.csv',pd.DataFrame(reports).to_csv(index=False).encode())
    print('Retained transactions',len(full),'from',full.accession.nunique(),'filings')
    return full


def signed_count(b,s):
    return (b-s)/(b+s+1.)

def observe(g):
    b=g.purchase
    o=g.owner.where(g.officer)
    d=g.owner.where(g.direct)
    # Nominal-price plausibility filter affects the dollar metric only.
    usd=g.amount.where(g.price.between(.01,10_000) & g.amount.le(10_000_000_000),0.)
    temp=g.assign(buyer=g.owner.where(b),seller=g.owner.where(~b),
                  officerBuy=o.where(b),officerSell=o.where(~b),
                  directBuy=d.where(b),directSell=d.where(~b),
                  signed=usd.where(b,-usd),gross=usd)
    counts=temp.groupby('issuer')[['buyer','seller','officerBuy','officerSell','directBuy','directSell']].nunique()
    money=temp.groupby('issuer')[['signed','gross']].sum()
    require(np.isfinite(money.to_numpy()).all(),'Invalid transaction totals')
    return pd.DataFrame(dict(buy=counts.buyer,sell=counts.seller,
        cluster=(counts.buyer>=2).astype(int),net=signed_count(counts.buyer,counts.seller),
        officer=signed_count(counts.officerBuy,counts.officerSell),
        direct=signed_count(counts.directBuy,counts.directSell),
        dollar=(money.signed/money.gross).fillna(0)))

def panel(a,t):
    parts=[]
    reports=[]
    t=t.sort_values(['filed','issuer','accession','source_id']).reset_index(drop=True)
    for now,q in a.groupby('date',sort=True):
        right=pd.Timestamp(now)-pd.Timedelta(days=LAG)
        end=t.filed.searchsorted(right,side='right')
        window=q[KEY].copy()
        for n in WINDOWS:
            left=right-pd.Timedelta(days=n)
            start=t.filed.searchsorted(left,side='right')
            stories=t.iloc[start:end]
            g=stories.loc[stories.issuer.isin(q.issuer)]
            valid=q.issuer.str.startswith('SEC:')
            require(g.filed.max()<=right and g.filed.min()>left,'Unexpected filing window')
            values=observe(g)
            for k in values:
                field=q.issuer.map(values[k]).fillna(0)
                window[f'i_{k}{n}']=field.astype('int16' if k in ('buy','sell','cluster') else 'float64')
            window[f'i_available{n}']=valid.astype('int8')
            reports.append(dict(date=now,days=n,eligible=len(q),edgar=int(valid.sum()),filings=g.accession.nunique(),
                firstFiling=g.filed.min().date(),lastFiling=g.filed.max().date(),
                active=int(q.issuer.isin(values.index).sum()),rows=len(g),
                buyers=int((window[f'i_buy{n}']>0).sum()),sellers=int((window[f'i_sell{n}']>0).sum()),
                cluster=int((window[f'i_cluster{n}']==1).sum())))
        parts.append(window)
    final=pd.concat(parts).sort_index().reset_index(drop=True)
    require(final[KEY].equals(a[KEY]),'Mismatched eligible names')
    return final,pd.DataFrame(reports)

def finish(t):
    a,reports=panel(universe(),t)
    save(HERE/'panel.parquet',a.to_parquet(index=False,compression='zstd'))
    save(HERE/'coverage.csv',reports.to_csv(index=False).encode())
    files=['transactions.parquet','quarters.csv','coverage.csv','panel.parquet','build.py','fetch.py']
    record=dict(source=INDEX,signals=len(a),windows=list(WINDOWS),filingLag=LAG,
                transactions=len(t),filings=t.accession.nunique(),input=digest(INPUT),
                files={f:digest(HERE/f) for f in files})
    save(HERE/'manifest.json',(json.dumps(record,sort_keys=True,indent=2)+'\n').encode())
    print(reports.groupby('days').sum(numeric_only=True).to_string())

if __name__=='__main__':finish(events())

