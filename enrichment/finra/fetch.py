"""Free public FINRA daily NMS reports. No account or trading interfaces."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, date
import gzip, hashlib, json, os
from pathlib import Path
import tempfile
from threading import Lock
import time
from urllib import request,error

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
CACHE=HERE/'.cache'
HOST='https://cdn.finra.org/equity/regsho/daily/'
PAN=ROOT/'phase2/inputs.parquet'
PX=ROOT/'lab/data/quotes.parquet'
FIRST_CNMS='2018-08-01'
KEYS=['date','ticker']
BOARD={'FNSQ':'Q','FNYX':'N','CNMS':'B,N,Q,D'}

def require(valid,reason):
    if not valid:raise ValueError(reason)

def digest(data):return hashlib.sha256(data).hexdigest()
def encode(d):return (json.dumps(d,sort_keys=True,allow_nan=False,indent=2)+'\n').encode()

def write(path,data,*,replace=False):
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        f.write(data);f.flush();os.fsync(f.fileno())
    try:
        if replace:os.replace(f.name,path)
        else:
            try:os.link(f.name,path)
            except FileExistsError:require(data==path.read_bytes(),'Conflict: '+path.name)
    finally:Path(f.name).unlink(missing_ok=True)

def url(kind,day):
    require(date.fromisoformat(day).isoformat()==day and kind in BOARD,'Invalid FINRA identifier')
    require(kind!='CNMS' or day>=FIRST_CNMS,'Pre-consolidation date')
    return HOST+kind+'shvol'+day.replace('-','')+'.txt'

def clock():return datetime.now(timezone.utc).isoformat()
_lock=Lock()
_latest=0.
def read(kind,day):
    global _latest
    endpoint=url(kind,day)
    for i in range(3):
        try:
            with _lock:
                time.sleep(max(0,_latest+.22-time.monotonic()))
                _latest=time.monotonic()
            begin=clock()
            req=request.Request(endpoint,headers={'User-Agent':'Strata private research reader 1.0'})
            with request.urlopen(req,timeout=15) as response:
                require(response.status==200 and response.geturl()==endpoint,'Unexpected response')
                raw=response.read(2_000_001)
                require(40<len(raw)<=2_000_000 and raw.startswith(b'Date|Symbol|'),'Wrong body')
                fields=dict(http_date=response.headers.get('Date'),modified=response.headers.get('Last-Modified'))
            return raw,dict(file=kind,tradeDate=day,started=begin,received=clock(),url=endpoint,
                sha256=digest(raw),bytes=len(raw),**fields)
        except error.HTTPError as exc:
            if exc.code in (400,401,403,404,410,429) or i==2:raise
        except (error.URLError,OSError,ValueError):
            if i==2:raise
        time.sleep(2**i)

def dates():
    import pandas as pd
    inputs=pd.read_parquet(PAN,columns=KEYS)
    snapshots=inputs[inputs.date>='2010-12'].date.unique()
    market=pd.read_parquet(PX,columns=['SPY']).dropna().index
    require(len(snapshots)==180 and market.is_monotonic_increasing and market.is_unique,'Session index')
    return {d:market[market.get_loc(d)-1] for d in snapshots}

def names(day):return ('FNSQ','FNYX')+(('CNMS',) if day>=FIRST_CNMS else ())

def files(kind,day):
    stem=CACHE/f'{day}_{kind}'
    return stem.with_suffix('.txt.gz'),stem.with_suffix('.json')

def get(pair):
    day,kind=pair
    rawpath,metapath=files(kind,day)
    if metapath.exists():
        require(digest(gzip.decompress(rawpath.read_bytes()))==json.loads(metapath.read_text())['sha256'],'Cache mismatch')
        return 'cached'
    try:
        raw,meta=read(kind,day)
        write(rawpath,gzip.compress(raw,compresslevel=5,mtime=0))
        write(metapath,encode(meta))
        return 'ok'
    except (error.URLError,OSError,ValueError) as exc:
        print(day,kind,str(exc),flush=True)
        return 'error'

if __name__=='__main__':
    from collections import Counter
    jobs=[(d,k) for d in dates().values() for k in names(d)]
    print('Requested files',len(jobs),flush=True)
    report=Counter()
    with ThreadPoolExecutor(max_workers=4) as ex:
        for i,v in enumerate(ex.map(get,jobs),1):
            report[v]+=1
            if i%40==0:print(i,report,flush=True)
    print(report)
    if report['error']:raise SystemExit(1)
