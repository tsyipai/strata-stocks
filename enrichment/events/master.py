"""Download quarterly SEC filing indexes separately from issuer submissions."""
from .fetch import CACHE, START, END, put, wait
from io import BytesIO
from datetime import datetime, timezone
from hashlib import sha256
from zipfile import ZipFile
from urllib.request import Request, urlopen
from urllib.error import HTTPError
import json, os, time

QUARTERS={f'{y}q{q}':f'https://www.sec.gov/Archives/edgar/full-index/{y}/QTR{q}/master.zip'
          for y in range(2010,2026) for q in range(1,5)}

def parse(raw, ciks):
    with ZipFile(BytesIO(raw)) as z:
        idx=z.read('master.idx')
    if b'CIK|Company Name|Form Type|Date Filed|Filename' not in idx[:1024]:raise ValueError('Master index header')
    for line in idx.splitlines():
        if b'|8-K|' not in line:continue
        cik,name,form,day,path=line.decode('latin1').rsplit('|',4)
        if form!='8-K' or int(cik) not in ciks or not START<=day<=END:continue
        yield (int(cik),day,path.split('/')[-1].removesuffix('.txt'))

def load(q):
    p=CACHE/(q+'.zip')
    if p.exists():return
    req=Request(QUARTERS[q],headers={'User-Agent':os.environ.get('SEC_USER_AGENT','Strata investment research public archive reader')})
    for attempt in range(2):
        wait(1.5)
        try:
            with urlopen(req,timeout=40) as r:
                raw=r.read(32000000)
                if 'master.idx' not in ZipFile(BytesIO(raw)).namelist():raise ValueError('No index')
                meta=dict(url=QUARTERS[q],sha256=sha256(raw).hexdigest(),bytes=len(raw),retrieved=datetime.now(timezone.utc).isoformat(),
                          modified=r.headers.get('Last-Modified',''),date_header=r.headers.get('Date',''))
                put(CACHE/(q+'.zip.meta'),json.dumps(meta,sort_keys=True).encode())
                put(p,raw)
                return
        except HTTPError as e:
            if 400<=e.code<500 or attempt:raise
            time.sleep(3)
        except Exception:
            if attempt:raise
            time.sleep(3)
if __name__=='__main__':
    CACHE.mkdir(exist_ok=True)
    for q in QUARTERS:
        try:load(q)
        except Exception as e:print(q,'failed',e,flush=True)
        else:print(q,'ok',flush=True)
