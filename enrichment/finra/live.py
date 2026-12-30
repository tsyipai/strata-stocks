"""Collect or verify a prospective CNMS archive independently of earlier research."""
import argparse,csv,fcntl,gzip,json
from datetime import datetime,timedelta
from forward27.prices import NY,last_session
from .fetch import HERE,ROOT,read,write,digest,require,encode,clock
from .parse import extract,metadata

ROSTER=ROOT/'lab/paper/inputs/roster.csv'
ARCHIVE=HERE/'archive'
LATEST=HERE/'latest.json'

def session(when):
    # FINRA posts by 18:00 ET. Keep a 15-minute grace period.
    require(when.utcoffset() is not None,'A timezone is required')
    local=when.astimezone(NY)
    require(2025<=local.year<=2027,'Update calendar')
    return last_session(when-timedelta(hours=2))

def summary(meta,raw):
    metadata(meta,raw)
    day=meta['tradeDate']
    require(meta['file']=='CNMS' and day==session(datetime.fromisoformat(meta['started'])),'Unexpected date')
    with ROSTER.open() as fp:symbols=sorted(r['ticker'] for r in csv.DictReader(fp))
    require(len(symbols)==len(set(symbols))==503,'Mismatched roster')
    rows=extract(raw,'CNMS',day,symbols)
    matched=sum(r['ratio'] is not None for r in rows)
    require(matched>0,'No observations')
    warnings=[] if matched==len(rows) else [f'FINRA daily volume missing for {len(rows)-matched} names.']
    return dict(date=day,received=meta['received'],url=meta['url'],sha256=meta['sha256'],
                matched=matched,rows=rows,warnings=warnings)

def replay(full=False):
    events=sorted((ARCHIVE/'events').glob('*.json'))
    previous=last=None
    out=None
    for i,path in enumerate(events):
        body=path.read_bytes()
        obj=json.loads(body)
        meta=obj['source']
        require(previous==obj['previous'] and (last is None or last<meta['started']),'FINRA chain mismatch')
        require(obj['roster']==digest(ROSTER.read_bytes()),'Roster changed')
        require(path.name==name(meta),'Snapshot date mismatch')
        if full or i==len(events)-1:
            raw=gzip.decompress((ARCHIVE/'objects'/(meta['sha256']+'.gz')).read_bytes())
            out=summary(meta,raw)
        previous=digest(body)
        last=meta['received']
    return previous,last,out

def name(meta):
    return datetime.fromisoformat(meta['received']).strftime('%Y%m%dT%H%M%S%fZ.json')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['collect','check','audit','publish'])
    action=p.parse_args().action
    ARCHIVE.mkdir(exist_ok=True)
    with (ARCHIVE/'.lock').open('a') as f:
        fcntl.flock(f,fcntl.LOCK_EX)
        prev,last,out=replay(action=='audit')
        if action=='collect':
            raw,meta=read('CNMS',session(datetime.fromisoformat(clock())))
            require(last is None or last<meta['started'],'Clock drift')
            out=summary(meta,raw)
            rec=dict(source=meta,roster=digest(ROSTER.read_bytes()),previous=prev)
            write(ARCHIVE/'objects'/(meta['sha256']+'.gz'),gzip.compress(raw,mtime=0))
            write(ARCHIVE/'events'/name(meta),encode(rec))
        require(out is not None,'No archived data')
        if action in ('collect','publish'):write(LATEST,encode(out),replace=True)
        require(LATEST.read_bytes()==encode(out),'Latest FINRA summary differs from the archive')
    print(json.dumps({k:v for k,v in out.items() if k!='rows'}))

if __name__=='__main__':main()
