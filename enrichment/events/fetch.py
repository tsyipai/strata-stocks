"""Conservative EDGAR submissions archive acquisition with a resumable private cache."""
import csv, gzip, json, os, re, time, threading, tempfile
from datetime import datetime,timezone
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from hashlib import sha256
from urllib.request import Request,urlopen
from urllib.error import HTTPError
import pandas as pd

BASE=Path(__file__).resolve().parent
ROOT=BASE.parents[1]
CACHE=BASE/'.cache'
INPUT=ROOT/'phase2/inputs.parquet'
URL='https://data.sec.gov/submissions/'
START='2010-01-01'
END='2025-11-26'
def universe():
    d=pd.read_parquet(INPUT,columns=['date','ticker','issuer','cik'])
    d=d[d.date>='2010-12'].reset_index(drop=True)
    assert len(d)==88090 and d.date.max()==END and d.date.nunique()==180
    assert not d.duplicated(['date','ticker']).any()
    assert all(f'SEC:{cik:010}'==issuer if cik else issuer.startswith('FDIC:') for issuer,cik in zip(d.issuer,d.cik))
    return d

def stem(cik):return f'CIK{cik:010}.json'

def shards(z,cik):
    if int(z['cik'])!=cik:raise ValueError('SEC issuer mismatch')
    for f in z['filings']['files']:
        if f['filingTo']>=START and f['filingFrom']<=END:
            if not re.fullmatch(f'CIK{cik:010}-submissions-[0-9]+.json',f['name']):
                raise ValueError('Unexpected source')
            yield f

def path(name):return CACHE/(name+'.gz')
def read(name):return json.loads(gzip.decompress(path(name).read_bytes()))
def put(p,b):
    with tempfile.NamedTemporaryFile(dir=CACHE,delete=False) as h:
        h.write(b)
    os.replace(h.name,p)
gate=threading.Lock()
after=0.
def wait(delay=.29):
    global after
    with gate:
        time.sleep(max(0.,after-time.monotonic()))
        after=time.monotonic()+delay

def download(name):
    global after
    p=path(name)
    if p.exists():return read(name)
    req=Request(URL+name,headers={'User-Agent':os.environ.get('SEC_USER_AGENT','Strata investment research public archive reader'),
                                  'Accept-Encoding':'gzip'})
    for i in range(2):
        wait()
        try:
            with urlopen(req,timeout=24) as r:
                data=r.read(16000000)
                if r.headers.get('Content-Encoding')=='gzip':data=gzip.decompress(data)
                raw=json.loads(data)
                meta=dict(url=URL+name,sha256=sha256(data).hexdigest(),bytes=len(data),retrieved=datetime.now(timezone.utc).isoformat(),
                          modified=r.headers.get('Last-Modified',''),date_header=r.headers.get('Date',''))
                if not isinstance(raw,dict) or ('filings' not in raw and 'accessionNumber' not in raw):
                    raise ValueError('Invalid submissions payload')
                put(CACHE/(name+'.meta'),json.dumps(meta,sort_keys=True).encode())
                put(p,gzip.compress(data,compresslevel=2,mtime=0))
                return raw
        except HTTPError as err:
            if err.code in (403,429):
                with gate:after=max(after,time.monotonic()+10)
            if i or 400<=err.code<500:raise
            time.sleep(2.)
        except Exception:
            if i:raise
            time.sleep(2.)

def issuer(cik):
    errors={}
    try:z=download(stem(cik))
    except Exception as e:return {stem(cik):str(e)}
    for f in shards(z,cik):
        try:download(f['name'])
        except Exception as e:errors[f['name']]=str(e)
    return errors

def main():
    CACHE.mkdir(exist_ok=True)
    ciks=sorted(set(universe().cik)-{0})
    issues={}
    with ThreadPoolExecutor(6) as pool:
        jobs=[pool.submit(issuer,n) for n in ciks]
        for i,t in enumerate(as_completed(jobs),1):
            res=t.result()
            issues.update(res)
            if res:print('Failed',res,flush=True)
            if i%40==0:print(i,'of',len(jobs),len(list(CACHE.glob('*.gz'))),'files',len(issues),'issues',flush=True)
    put(CACHE/'errors.json',json.dumps(issues,indent=2).encode())
    print('Completed',len(ciks),'issuers',len(list(CACHE.glob('*.gz'))),'files',len(issues),'issues')
if __name__=='__main__':main()
