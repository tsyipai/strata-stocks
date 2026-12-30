"""Append a dated public snapshot or audit the archive. No simulated order interface."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timedelta,timezone

from hashlib import sha256
from pathlib import Path
from urllib import request,error
from threading import Lock
import argparse,fcntl,gzip,json,os,tempfile,time
import xml.etree.ElementTree as ET

from forward27.prices import last_session, NY
from .parse import parse,valid,instant,MACRO,xml
BASE=Path(__file__).resolve().parent
ROOT=BASE/'archive'
OBJECTS=ROOT/'objects'
SNAPS=ROOT/'snapshots'
PUBLISHED=BASE/'latest.json'
WATCH=json.loads((BASE/'watchlist.json').read_text())
ETF='SPY QQQ DIA IWM VTI GLD BIL SHY IEF TLT XLK XLY XLP XLI XLE XLF XLC XLU XLV XLRE XLB'.split()
NAMES=['quotes','macro','news','filings','transactions','social']
FEEDS={'MarketWatch':'https://feeds.content.dowjones.io/public/rss/mw_topstories',
       'WSJ Markets':'https://feeds.content.dowjones.io/public/rss/RSSMarketsMain',
       'Federal Reserve':'https://www.federalreserve.gov/feeds/press_all.xml'}
LIMIT=4_000_000
SEC_LOCK=Lock()
LAST_SEC=0.
def now():return datetime.now(timezone.utc)
def digest(b):return sha256(b).hexdigest()
def encode(obj):return (json.dumps(obj,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n').encode()

def jobs():
    for symbol in ETF+['^VIX','^TNX','^IRX']+list(WATCH):
        path=symbol.replace('^','%5E')
        yield dict(name='quotes',key=symbol,url=f'https://query1.finance.yahoo.com/v8/finance/chart/{path}?range=1mo&interval=1d')
    for series in MACRO:
        yield dict(name='macro',key=series,url='https://fred.stlouisfed.org/graph/fredgraph.csv?id='+series)
    for name,url in FEEDS.items():yield dict(name='news',key=name,url=url)
    yield dict(name='social',key='Stocktwits',url='https://api.stocktwits.com/api/2/trending/symbols.json')
    for ticker,cik in WATCH.items():
        yield dict(name='filings',key=ticker,cik=cik,url=f'https://data.sec.gov/submissions/CIK{cik:010}.json')

def form_jobs(records,start):
    # Prefer most recent reports. Never infer buying/selling from a Form 4 count.
    f=sorted((r for rec in records if rec['task']['name']=='filings' for r in rec['rows']
              if 'xml' in r and instant(r['accepted'])>=start-timedelta(days=10)),key=lambda x:x['accepted'],reverse=True)
    return [dict(name='transactions',key=r['ticker'],url=r['xml'],cik=WATCH[r['ticker']],accession=r['accession']) for r in f]

def put(path,body,replace=False):
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        f.write(body); f.flush(); os.fsync(f.fileno())
    try:
        if replace:os.replace(f.name,path)
        else:
            try:os.link(f.name,path)
            except FileExistsError:valid(path.read_bytes()==body,'Archive conflict')
    finally:Path(f.name).unlink(missing_ok=True)

def scrub(task,raw):
    if task['name']=='transactions':
        root=xml(raw)
        for child in list(root):
            if child.tag not in ('documentType','issuer','periodOfReport','nonDerivativeTable'):root.remove(child)
        return ET.tostring(root,encoding='utf-8')
    if task['name']=='filings':
        o=json.loads(raw)
        return encode(dict(cik=o['cik'],filings=dict(recent={k:o['filings']['recent'][k] for k in
                  ['form','filingDate','acceptanceDateTime','accessionNumber','items','primaryDocument']})))
    return raw

def fetch(task,session):
    global LAST_SEC
    attempts=[]
    sec=task['name'] in ('filings','transactions')
    ua=os.environ.get('SEC_USER_AGENT','Strata private research reader 1.0') if sec else 'Strata private research reader 1.0'
    for i in range(3):
        try:
            if sec:
                with SEC_LOCK:
                    time.sleep(max(0,.33-time.monotonic()+LAST_SEC))
                    LAST_SEC=time.monotonic()
            start=now()
            req=request.Request(task['url'],headers={'User-Agent':ua})
            with request.urlopen(req,timeout=10) as r:
                valid(r.status==200 and r.geturl().startswith('https://'),'Expected secure response')
                limit=8_000_000 if task['name']=='filings' else LIMIT
                raw=r.read(limit+1)
                receipt=now()
                valid(len(raw)<=limit and raw,'Missing or oversized response')
                headers={k:r.headers.get(k) for k in ['Date','Last-Modified','ETag']}
            body=scrub(task,raw)
            rows=parse(task,body,receipt,session)
            valid(encode(rows)==encode(parse(task,raw,receipt,session)),'Lossy extraction')
            h=digest(body)
            path=OBJECTS/(h+'.gz')
            if not path.exists():put(path,gzip.compress(body,compresslevel=5,mtime=0))
            else:valid(digest(gzip.decompress(path.read_bytes()))==h,'Corrupt prior object')
            return dict(task=task,attempts=attempts,started=start.isoformat(),received=receipt.isoformat(),
                        headers=headers,sha256=digest(raw),object=h,rows=rows)
        except Exception as e:
            attempts.append(dict(at=now().isoformat(),error=type(e).__name__+' '+str(e)[:140]))
            if isinstance(e,error.HTTPError) and e.code in (400,401,403,404,410,429):break
            if i<2:time.sleep(2**i)
    return dict(task=task,attempts=attempts,received=now().isoformat(),object=None,rows=[])

def aggregate(snapshot):
    out={k:[] for k in NAMES}
    out.update(asOf=snapshot['asOf'],session=snapshot['session'],sources=[],warnings=[])
    records=snapshot['records']
    for rec in records:
        key=rec['task']['name']
        for data in rec['rows']:
            out[key].append(dict(**data,received=rec['received']))
    out['news']=list({r['url']:r for r in sorted(out['news'],key=lambda r:r['published'],reverse=True)}.values())
    out['filings'].sort(key=lambda r:r['accepted'],reverse=True)
    out['transactions'].sort(key=lambda r:r['date'],reverse=True)
    for key in NAMES:
        reqs=[r for r in records if r['task']['name']==key]
        failures=[r['task']['key'] for r in reqs if not r['object']]
        rows=out[key]
        field={'news':'published','social':'received'}.get(key,'date')
        status='ok' if not failures else 'failed' if len(failures)==len(reqs) else 'partial'
        if key=='transactions' and out['sources'][-1]['status']!='ok':status='partial' if rows else 'failed'
        if key=='transactions' and snapshot['omitted']:
            out['warnings'].append(f"Skipped {snapshot['omitted']} older insider reports at request cap.")
            if status=='ok':status='partial'
        if failures:
            out['warnings'].append(f"{key.title()} missing {len(failures)}/{len(reqs)} sources ("+', '.join(failures[:6])+('…' if len(failures)>6 else '')+').')
        out['sources'].append(dict(name=key,status=status,count=len(rows),latest=max((r[field] for r in rows),default=None),
                                   requested=len(reqs),failed=len(failures)))
    cutoff=instant(snapshot['asOf'])
    for row in out['macro']:
        delay=(cutoff.date()-datetime.fromisoformat(row['date']).date()).days
        if delay>(12 if row['series'] in ('DFF','DGS10','DGS2') else 80):
            out['warnings'].append(f"{row['series']} observation is {delay} days old.")
    if out['news'] and cutoff-instant(out['news'][0]['published'])>timedelta(days=3):
        out['warnings'].append('Latest headline is more than three days old.')
    return out

def month_add(index,snapshot):
    month=instant(snapshot['asOf']).astimezone(NY).date().isoformat()[:7]
    bucket=index.setdefault(month,{k:set() for k in ['sessions','stories','filings','insiders','earnings','transactions']})
    for rec in snapshot['records']:
        kind=rec['task']['name']
        for x in rec['rows']:
            if kind=='quotes' and x['ticker']=='SPY' and x['date'].startswith(month):
                bucket['sessions'].add(x['date'])
            elif kind=='news' and instant(x['published']).astimezone(NY).date().isoformat().startswith(month):
                bucket['stories'].add(x['url'])
            elif kind=='filings' and x['date'].startswith(month):
                bucket['filings'].add(x['accession'])
                if x['kind']!='filing':bucket[{'earnings':'earnings','insider':'insiders'}[x['kind']]].add(x['accession'])
            elif kind=='transactions' and x['date'].startswith(month):
                bucket['transactions'].add((x['accession'],x['line']))

def validate_records(snap,seen,depth):
    begin=instant(snap['started'])
    end=instant(snap['asOf'])
    session=snap['session']
    valid(begin<=end and session==last_session(begin),'Invalid session cutoff')
    tasks=list(jobs())
    forms=form_jobs(snap['records'][:len(tasks)],begin)
    valid(snap['omitted']==max(0,len(forms)-100),'Form cap mismatch')
    valid([r['task'] for r in snap['records']]==tasks+forms[:100],'Unexpected request plan')
    for rec in snap['records']:
        t=instant(rec['received'])
        valid(begin<=t<=end,'Receipt outside snapshot')
        if rec['object'] is None:
            valid(not rec['rows'] and rec['attempts'],'Unsubstantiated observations')
            continue
        valid(begin<=instant(rec['started'])<=t,'Bad retrieval clock')
        h=rec['object']
        valid(len(h)==64 and not (set(h)-set('0123456789abcdef')),'Invalid object identifier')
        if depth or h not in seen:
            raw=gzip.decompress((OBJECTS/(h+'.gz')).read_bytes())
            valid(digest(raw)==h,'Changed evidence')
            if rec['task']['name'] not in ('filings','transactions'):
                valid(h==rec['sha256'],'Raw evidence mismatch')
            if depth:valid(encode(parse(rec['task'],raw,t,session))==encode(rec['rows']),'Replayed data conflict')
            seen.add(h)

def scan(full=False):
    last=None
    root=None
    months={}
    seen=set()
    files=sorted(SNAPS.glob('*.json.gz'))
    for i,f in enumerate(files):
        raw=gzip.decompress(f.read_bytes())
        s=json.loads(raw)
        valid(s['previous']==root and (not last or last['asOf']<s['started']),'Archive order or digest mismatch')
        valid(f.name==filename(s),'Snapshot renamed')
        if full or i==len(files)-1:validate_records(s,seen,True)
        month_add(months,s)
        root=digest(raw);last=s
    return last,root,months,len(files)

def filename(s):return instant(s['asOf']).strftime('%Y%m%dT%H%M%S%fZ.json.gz')

def publish(s,root,months,count):
    return dict(**aggregate(s),snapshot=root,snapshots=count,monthly=[
        dict(month=m,**{k:len(v) for k,v in bucket.items()}) for m,bucket in sorted(months.items())])

def collect():
    _,parent,index,count=scan()
    started=now()
    valid(started.astimezone(NY).year<=2027,'Update exchange calendar before 2028')
    session=last_session(started)
    def retrieve(task):return fetch(task,session)
    with ThreadPoolExecutor(max_workers=3) as workers:
        records=list(workers.map(retrieve,jobs()))
        forms=form_jobs(records,started)
        records.extend(workers.map(retrieve,forms[:100]))
    snap=dict(version=1,started=started.isoformat(),asOf=now().isoformat(),session=session,previous=parent,
              records=records,omitted=max(0,len(forms)-100))
    validate_records(snap,set(),True)
    raw=encode(snap)
    month_add(index,snap)
    data=publish(snap,digest(raw),index,count+1)
    put(SNAPS/filename(snap),gzip.compress(raw,mtime=0))
    put(PUBLISHED,encode(data),True)
    return data

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['collect','check','publish','audit'])
    a=p.parse_args()
    ROOT.mkdir(parents=True,exist_ok=True)
    with (ROOT/'.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        if a.action=='collect':data=collect()
        else:
            last,root,months,count=scan(a.action=='audit')
            valid(last,'No snapshot yet')
            data=publish(last,root,months,count)
            if a.action=='publish':put(PUBLISHED,encode(data),True)
            valid(PUBLISHED.read_bytes()==encode(data),'Published snapshot differs from archive')
    print(json.dumps({k:data[k] for k in ['asOf','session','snapshot','snapshots','sources','warnings','monthly']},indent=2))

if __name__=='__main__':main()
