"""Fetch public file pinned to its original release. Keep raw estimates private."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
from urllib.request import Request,urlopen
from hashlib import sha256
import json,os,time
BASE=Path(__file__).resolve().parent
SOURCE='https://huggingface.co/datasets/siddharthmb/stocks-earnings-eps_estimate/resolve/ca2ee315ce1cf7f9743cb36b7e849e031a084b0a/eps_estimate.csv'
EXPECTED='95f3f496be079f750de6a03c7b6bf68646f8a40e053cd9564f3883f681016ed5'
SIZE=438704858
CACHE=BASE/'.cache'
DATA=CACHE/'eps_estimate.csv'
def now():return datetime.now(timezone.utc).isoformat()
def digest(p):
    with p.open('rb') as f:
        return __import__('hashlib').file_digest(f,'sha256').hexdigest()
def part(start):
    end=min(start+8_000_000,SIZE)-1
    path=CACHE/str(start)
    if path.exists() and path.stat().st_size==end-start+1:return path
    req=Request(SOURCE,headers={'Range':f'bytes={start}-{end}'})
    for attempt in range(3):
        try:
            with urlopen(req,timeout=45) as r:
                if r.status!=206 or r.headers.get('content-range')!=f'bytes {start}-{end}/{SIZE}':raise ValueError('Unexpected byte range')
                raw=r.read()
                if len(raw)!=end-start+1:raise ValueError('Truncated response')
                path.write_bytes(raw)
                return path
        except OSError:
            if attempt==2:raise
            time.sleep(2**attempt)

def fetch():
    CACHE.mkdir(exist_ok=True)
    if not DATA.exists():
        start=now()
        with ThreadPoolExecutor(max_workers=4) as pool:
            files=list(pool.map(part,range(0,SIZE,8_000_000)))
        tmp=CACHE/'build.tmp'
        with tmp.open('wb') as out:
            for p in files:out.write(p.read_bytes())
        if digest(tmp)!=EXPECTED:raise ValueError('Unexpected file hash')
        os.replace(tmp,DATA)
        (CACHE/'receipt.json').write_text(json.dumps(dict(url=SOURCE,start=start,received=now(),sha256=EXPECTED,size=SIZE)))
    if digest(DATA)!=EXPECTED:raise ValueError('Corrupt estimate archive')
    print(DATA.stat().st_size,EXPECTED)
if __name__=='__main__':fetch()
