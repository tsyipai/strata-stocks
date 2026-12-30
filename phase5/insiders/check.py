"""Independent, read-only Form 4 panel reconstruction from the bundled disclosure ledger."""
from bisect import bisect_left, bisect_right
from collections import Counter,defaultdict
from datetime import date
from hashlib import sha256
import argparse
import csv
import json
import math
from pathlib import Path
from zipfile import ZipFile
from io import TextIOWrapper

import numpy as np
import pandas as pd

BASE=Path(__file__).resolve().parent
IN=BASE.parents[1]/'phase2/inputs.parquet'
KEY=['date','ticker']

def require(condition,why):
    if not condition:raise ValueError(why)

def digest(path):
    return sha256(path.read_bytes()).hexdigest()

def tally(rows):
    purchases,sales,officers,officer_sales,direct,direct_sales=(set() for _ in range(6))
    buys=[]
    sells=[]
    for r in rows:
        (purchases if r.purchase else sales).add(r.owner)
        if r.direct:(direct if r.purchase else direct_sales).add(r.owner)
        if r.officer:(officers if r.purchase else officer_sales).add(r.owner)
        if .01<=r.price<=10_000 and r.amount<=1e10:(buys if r.purchase else sells).append(r.amount)
    def balance(a,b):return (len(a)-len(b))/(1+len(a)+len(b))
    b,s=math.fsum(buys),math.fsum(sells)
    return (len(purchases),len(sales),int(len(purchases)>=2),balance(purchases,sales),
            balance(direct,direct_sales),balance(officers,officer_sales),(b-s)/(b+s) if b+s else 0.)

def check_raw(q,leg):
    """Check ZIP digest and retained transaction IDs against SEC rows, without the production parser."""
    path=BASE/'.cache'/(q.quarter+'.zip')
    require(path.stat().st_size==q.bytes and digest(path)==q.sha256,'SEC archive changed')
    seen=0
    with ZipFile(path) as z:
        with z.open('NONDERIV_TRANS.tsv') as f:
            keys={(r.accession,r.source_id):r for r in leg.itertuples(index=False)}
            for r in csv.DictReader(TextIOWrapper(f,encoding='latin1'),delimiter='\t',quoting=csv.QUOTE_NONE):
                pair=(r['ACCESSION_NUMBER'],int(r['NONDERIV_TRANS_SK']))
                if pair not in keys:continue
                x=keys[pair]
                require(r['TRANS_FORM_TYPE']=='4' and r['TRANS_CODE']==('P' if x.purchase else 'S'),'SEC event type')
                require(math.isclose(float(r['TRANS_SHARES']),x.shares,rel_tol=1e-13),'Share count')
                require(math.isclose(float(r['TRANS_PRICEPERSHARE']),x.price,rel_tol=1e-13),'Unit price')
                seen+=1
        require(seen==len(keys),'Source reconciliation')
        with z.open('SUBMISSION.tsv') as f:
            filing={r['ACCESSION_NUMBER']:(r['ISSUERCIK'].zfill(10),r['FILING_DATE'].upper(),r['DOCUMENT_TYPE'])
                    for r in csv.DictReader(TextIOWrapper(f,encoding='latin1'),delimiter='\t',quoting=csv.QUOTE_NONE)}
        for r in leg.itertuples(index=False):
            require(filing[r.accession]==(r.issuer[4:],r.filed.strftime('%d-%b-%Y').upper(),'4'),'Filing clock')
    return seen

def verify(raw=False):
    manifest=json.loads((BASE/'manifest.json').read_text())
    for path,stamp in manifest['files'].items():
        require(digest(BASE/path)==stamp,path+' changed')
    require(digest(IN)==manifest['input'],'Historical inputs changed')
    m=pd.read_parquet(IN,columns=['date','ticker','issuer'])
    m=m[m.date>='2010-12'].reset_index(drop=True)
    p=pd.read_parquet(BASE/'panel.parquet')
    require(m[KEY].equals(p[KEY]) and not m.duplicated(KEY).any() and len(m)==88090,'Panel identity')
    t=pd.read_parquet(BASE/'transactions.parquet')
    q=pd.read_csv(BASE/'quarters.csv')
    require(list(q.quarter)==[f'{y}q{n}' for y in range(2010,2026) for n in range(1,5)],'Quarter gaps')
    require(len(t)==q.retained.sum()==manifest['transactions'],'Ledger size')
    require(t.accession.nunique()==q.distinctFilings.sum()==manifest['filings'],'Filing count')
    require(t.groupby('accession').owner.nunique().max()==1,'Joint reporting')
    require(t.accession.str.fullmatch(r'\d{10}-\d{2}-\d{6}').all(),'Accession numbers')
    require((t.filed>=t.traded).all() and t.amount.gt(0).all() and np.isfinite(t.amount).all(),'Bad observations')
    require((t.filed.dt.year.astype(str)+'q'+t.filed.dt.quarter.astype(str)).eq(t.quarter).all(),'Quarter alignment')
    require(np.allclose(t.amount,t.shares*t.price,atol=0,rtol=1e-13),'Transaction value')
    checked=0
    for x in q.itertuples():
        g=t[t.quarter==x.quarter]
        require(len(g)==x.retained and g.purchase.sum()==x.purchaseRows,'Quarter consistency')
        if raw:checked+=check_raw(x,g)
    by=defaultdict(list)
    for r in t.itertuples(index=False):by[r.issuer].append(r)
    times={i:[z.filed.toordinal() for z in g] for i,g in by.items()}
    require(all(days==sorted(days) for days in times.values()),'Event sorting')
    active=set()
    latest=10000
    errors=[]
    for width in (30,90,180):
        sig=['i_'+key+str(width) for key in ('buy','sell','cluster','net','direct','officer','dollar','available')]
        expected=[]
        for a in m.itertuples(index=False):
            day=date.fromisoformat(a.date).toordinal()
            ids=times.get(a.issuer,())
            # Example: a 30-day lookback accepts lags of 3 through 32, inclusive.
            begin=bisect_left(ids,day-width-2)
            end=bisect_right(ids,day-3)
            items=by[a.issuer][begin:end]
            if items:
                require(day-items[0].filed.toordinal()<=width+2,'Old event')
                latest=min(latest,day-items[-1].filed.toordinal())
                if width==180:active.update(z.accession for z in items)
            expected.append((*tally(items),int(a.issuer.startswith('SEC:'))))
        diff=np.abs(np.array(expected)-p[sig].to_numpy())
        errors.append(float(diff.max()))
        require(np.isfinite(diff).all() and diff.max()<1e-12,'Panel mismatch')
    require(latest>=3,'Lag violation')
    abnormal=~(t.price.between(.01,10_000) & t.amount.le(1e10))
    return dict(rows=len(m),distinctIssuers=t.issuer.nunique(),matchedFilings180=len(active),reportedOwners=t.owner.nunique(),
                signals=len(m)*24,maxError=max(errors),minimumFilingLag=latest,sourceChecks=checked,
                priorTo2011=int((t.filed<'2011-01-01').sum()),dollarFilter=int(abnormal.sum()),
                latestRawFiling=str(t.filed.max().date()),maxSignal=m.date.max())

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--archives',action='store_true',help='Additionally verify the optional original SEC ZIPs')
    print(json.dumps(verify(cli.parse_args().archives),indent=2))

