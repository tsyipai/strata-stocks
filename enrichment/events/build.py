"""Reconcile Form 8-K item histories with EDGAR filing indexes and produce dated stock features."""
from datetime import date
from hashlib import sha256
from pathlib import Path
from bisect import bisect_right
from tempfile import TemporaryDirectory
import argparse,gzip,json,time
import pandas as pd
import numpy as np
from .fetch import BASE,CACHE,START,END,INPUT,URL,stem,shards,path,universe
from .parse import CATEGORIES,parse_submissions
from .master import QUARTERS,parse as master_rows

KEY=['cik','accession','filed']
NUMERIC=['e_filing30','e_filing90','e_earnings30','e_earnings90','e_earnings180']+['e_'+k+'90' for k in CATEGORIES if k!='earnings']
def require(ok,why):
    if not ok:raise ValueError(why)
def digest(p):return sha256(p.read_bytes()).hexdigest()

def raw(name,url):
    b=gzip.decompress(path(name).read_bytes()) if name.endswith('.json') else (CACHE/name).read_bytes()
    meta=json.loads((CACHE/(name+'.meta')).read_text())
    require(meta['url']==url and len(b)==meta['bytes'] and sha256(b).hexdigest()==meta['sha256'],name+' source mismatch')
    return b,meta

def wait_for(name,deadline):
    # Optional pipelining on a fresh fetch. Fail explicitly on a missing root or shard.
    while deadline and not path(name).exists() and not (CACHE/'errors.json').exists() and time.monotonic()<deadline:
        time.sleep(.25)
    require(path(name).exists(),'Missing submissions index '+name)

def collect(ciks,deadline=None):
    audit,records,master=[],[],[]
    for q,url in QUARTERS.items():
        b,meta=raw(q+'.zip',url)
        part=list(master_rows(b,ciks))
        require(part and all(q==day[:4]+'q'+str((int(day[5:7])-1)//3+1) for _,day,_ in part),q+' dates')
        master.extend((c,a,d,q) for c,d,a in part)
        audit.append(dict(source=q+'.zip',**meta,records=len(part)))
    for cik in sorted(ciks):
        wait_for(stem(cik),deadline)
        sources=[stem(cik)]
        sources += [x['name'] for x in shards(json.loads(gzip.decompress(path(stem(cik)).read_bytes())),cik)]
        for name in sources:
            wait_for(name,deadline)
            b,meta=raw(name,URL+name)
            part=parse_submissions(cik,b,start=START,end=END)
            records.extend(dict(x,source=name) for x in part)
            audit.append(dict(source=name,**meta,records=len(part)))
    index=pd.DataFrame(master,columns=KEY+['quarter'])
    reports=pd.DataFrame(records)
    require(not index.duplicated(KEY).any(),'Duplicate master filing')
    require(not reports.duplicated(KEY).any(),'Duplicate submission')
    ledger=index.merge(reports,on=KEY,how='outer',validate='1:1',indicator='match').sort_values(KEY).reset_index(drop=True)
    ledger['match']=ledger.match.astype(str).replace({'left_only':'index_only','right_only':'submissions_only'})
    # A discrepancy makes its window unavailable rather than silently counting it as no filing.
    keep=ledger.match.eq('both')&ledger['items'].fillna('').ne('')
    ledger.loc[ledger.match.eq('both')&~keep,'match']='no_items'
    assumed=pd.to_datetime(ledger.filed)+pd.Timedelta(days=3)
    ledger['available']=ledger.available.fillna(assumed.dt.strftime('%Y-%m-%d'))
    ledger['usable']=keep
    return ledger,pd.DataFrame(audit)

def panel(d,ledger):
    # Restrict to filings available on each signal date. Do not use reportDate, later filings or returns.
    cols=['e_available']+NUMERIC+['e_earnings_age','e_earnings_accession']
    out={k:[None]*len(d) for k in cols}
    out['e_available']=[0]*len(d)
    groups={c:g for c,g in ledger.sort_values(['cik','available','accepted','accession']).groupby('cik')}
    for c,rows in d.groupby('cik'):
        if c==0:continue
        g=groups.get(c,ledger.iloc[:0])
        days=[date.fromisoformat(x).toordinal() for x in g.available]
        ids=g.accession.tolist()
        counts={'issues':(~g.usable).to_numpy(dtype=int),'filing':np.ones(len(g),dtype=int)}
        counts.update({k:g[k].eq(True).fillna(False).to_numpy(dtype=int) for k in CATEGORIES})
        events=[i for i,x in enumerate(counts['earnings']) if x]
        prefix={k:np.r_[0,v.cumsum()] for k,v in counts.items()}
        lookup={k:'e_'+k+'90' for k in counts if k!='issues'}
        for i,t in zip(rows.index,rows.date):
            today=date.fromisoformat(t).toordinal()
            stop=bisect_right(days,today)
            s180=bisect_right(days,today-180)
            if prefix['issues'][stop]!=prefix['issues'][s180]:continue
            s90=bisect_right(days,today-90)
            s30=bisect_right(days,today-30)
            out['e_available'][i]=1
            for k,key in lookup.items():
                out[key][i]=int(prefix[k][stop]-prefix[k][s90])
            for key in ['filing','earnings']:
                out['e_'+key+'30'][i]=int(prefix[key][stop]-prefix[key][s30])
            n=int(prefix['earnings'][stop]-prefix['earnings'][s180])
            out['e_earnings180'][i]=n
            if n:
                idx=events[prefix['earnings'][stop]-1]
                out['e_earnings_accession'][i]=ids[idx]
                out['e_earnings_age'][i]=today-days[idx]+3
    features=pd.DataFrame(out)
    for k in cols[:-1]:features[k]=pd.array(features[k],dtype='Int16')
    return pd.concat([d[['date','ticker']],features],axis=1)

def summarize(d,p):
    coverage=p.groupby('date').agg(eligible=('ticker','size'),available=('e_available','sum'),
        any30=('e_filing30',lambda x:x.gt(0).sum()),any90=('e_filing90',lambda x:x.gt(0).sum()),
        earnings30=('e_earnings30',lambda x:x.gt(0).sum()),earnings90=('e_earnings90',lambda x:x.gt(0).sum()),
        earnings180=('e_earnings180',lambda x:x.gt(0).sum())).reset_index()
    require((coverage.eligible>=coverage.available).all(),'Coverage')
    return coverage

def build(follow=False):
    d=universe()
    ciks=set(d.cik)-{0}
    ledger,sources=collect(ciks,time.monotonic()+900 if follow else None)
    print('Indexes compared',ledger.match.value_counts().to_dict(),flush=True)
    p=panel(d,ledger)
    counts=summarize(d,p)
    with TemporaryDirectory(dir=BASE) as temp:
        work=Path(temp)
        ledger.to_parquet(work/'filings.parquet',index=False,compression='zstd')
        sources.to_csv(work/'sources.csv',index=False)
        p.to_parquet(work/'panel.parquet',index=False,compression='zstd')
        counts.to_csv(work/'coverage.csv',index=False)
        info=dict(input=digest(INPUT),issuers=len(ciks),indexes=len(QUARTERS),sourceFiles=len(sources),missingSources=[],
            matches=ledger.match.value_counts().to_dict(),usable=int(ledger.usable.sum()),
            earnings=int((ledger.earnings.eq(True)&ledger.usable).sum()),start=START,last=END,delay=3,
            coverage=counts.drop(columns='date').sum().to_dict(),
            files={f.name:digest(f) for f in sorted(work.iterdir())},
            code={k:digest(BASE/k) for k in ['fetch.py','master.py','parse.py','build.py']})
        (work/'manifest.json').write_text(json.dumps(info,indent=2,sort_keys=True)+'\n')
        files=sorted(work.iterdir())
        for f in files:
            out=BASE/f.name
            if out.exists():require(out.read_bytes()==f.read_bytes(),'Rebuild differs '+out.name)
        for f in files:
            if not (BASE/f.name).exists():f.replace(BASE/f.name)
    print(json.dumps(info,indent=2))

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--follow',action='store_true',help='Wait up to 15 minutes for missing submissions during the initial download.')
    build(cli.parse_args().follow)
