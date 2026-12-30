"""Pin and extract the value-weighted sections of the French 12-industry returns."""
from datetime import datetime
from io import BytesIO
from pathlib import Path
from urllib.request import Request,urlopen
from zipfile import ZipFile
import argparse
import hashlib
import json
import re

HERE=Path(__file__).resolve().parent
CACHE=HERE/'.cache'
MARKET=HERE.parent/'market/daily.csv'
NAMES='NoDur,Durbl,Manuf,Enrgy,Chems,BusEq,Telcm,Utils,Shops,Hlth,Money,Other'
BASE='https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/12_Industry_Portfolios'
ARCHIVES={
    'daily':dict(url=BASE+'_daily_CSV.zip',member='12_Industry_Portfolios_Daily.csv',
                 received='2026-12-29T06:32:23Z',sha256='0c26ec29d943a559afe70205947e7053ab5d97687c808dea7da5fb0958c76d08'),
    'monthly':dict(url=BASE+'_CSV.zip',member='12_Industry_Portfolios.csv',
                   received='2026-12-29T06:32:54Z',sha256='3b8d703f4835e549c044dc94e404d1270fcfb712a6cbffef95bd5ae3ca2e2e7c')
}

def digest(data):
    return hashlib.sha256(data).hexdigest()

def require(ok,msg):
    if not ok:
        raise ValueError(msg)

def write(path,body):
    if path.exists():
        require(path.read_bytes()==body,'Archive conflict '+path.name)
        return
    path.parent.mkdir(exist_ok=True)
    with path.open('xb') as f:
        f.write(body)

def parse(text,freq):
    parts=[s.strip() for s in text.splitlines()]
    tag='Average Value Weighted Returns -- '+freq.title()
    require('202610 CRSP database' in parts[0] and parts.count(tag)==1,'Unexpected vintage or section')
    i=parts.index(tag)+1
    require(parts[i]==','+NAMES,'Bad industry names')
    dates=[]
    out=['date,'+NAMES]
    fmt='%Y%m%d' if freq=='daily' else '%Y%m'
    for line in parts[i+1:]:
        if not line:
            break
        stamp,*vals=[s.strip() for s in line.split(',')]
        dt=datetime.strptime(stamp,fmt)
        require(stamp==dt.strftime(fmt) and len(vals)==12,'Bad date or column count')
        if dt.year>2025:
            break
        if dt.year<1960:
            continue
        d=dt.date().isoformat()[:10 if freq=='daily' else 7]
        require(not dates or dates[-1]<d,'Duplicate or unordered date')
        dates.append(d)
        result=[]
        for s in vals:
            require(re.fullmatch(r'-?\d+\.\d{2}',s) and s!='-99.99','Missing or invalid industry return')
            bp=int(s.replace('.',''))
            require(-9999<bp<10000,'Out-of-range return')
            result.append(f'{bp/10000:.4f}')
        out.append(','.join([d]+result))
    return dates, ('\n'.join(out)+'\n').encode()

def fetch():
    for k,v in ARCHIVES.items():
        path=CACHE/(k+'.zip')
        if path.exists():
            raw=path.read_bytes()
        else:
            req=Request(v['url'],headers={'User-Agent':'Strata private research verifier'})
            with urlopen(req,timeout=40) as f:
                require(f.status==200 and f.url.startswith('https://'),'Bad archive response')
                raw=f.read(4_000_001)
        require(digest(raw)==v['sha256'],'Changed archive vintage. Do not replace this study.')
        write(path,raw)

def build():
    outputs={}
    for k,v in ARCHIVES.items():
        body=(CACHE/(k+'.zip')).read_bytes()
        require(digest(body)==v['sha256'],'Archive digest mismatch')
        with ZipFile(BytesIO(body)) as z:
            require(z.namelist()==[v['member']] and z.getinfo(v['member']).file_size<7_000_000,'Unexpected ZIP')
            text=z.read(v['member']).decode('ascii')
        dates,csv=parse(text,k)
        if k=='daily':
            expected=[row.split(',')[0] for row in MARKET.read_text().splitlines()[1:] if '1960'<=row<'2026']
        else:
            expected=[f'{y:04d}-{m:02d}' for y in range(1960,2026) for m in range(1,13)]
        require(dates==expected,'Unexpected session calendar '+k)
        write(HERE/(k+'.csv'),csv)
        outputs[k]=dict(sha256=digest(csv),rows=len(dates),first=dates[0],last=dates[-1])
    manifest=dict(vintage='202610',source=ARCHIVES,output=outputs,
                  market=digest(MARKET.read_bytes()),parser=digest(Path(__file__).read_bytes()))
    write(HERE/'manifest.json',(json.dumps(manifest,sort_keys=True,indent=2)+'\n').encode())
    print(outputs)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['fetch','build'])
    if parser.parse_args().action=='fetch':
        fetch()
    else:
        build()
