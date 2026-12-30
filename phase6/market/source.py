"""Verified Fama–French US market and Treasury bill return history."""
from datetime import datetime
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from urllib.request import Request, urlopen
from zipfile import ZipFile
import argparse
import re
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CACHE = HERE / '.cache'
SPY = ROOT / 'lab/data/quotes.parquet'
FTP = 'https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/'
SOURCES = {
    'daily': dict(file='F-F_Research_Data_Factors_daily', received='2026-12-29T06:31:09Z',
                  sha256='22ddbe90cb8a14084074524f6c5c2b7d64f79ae31c7575143cefc0e68e0199fa'),
    'monthly': dict(file='F-F_Research_Data_Factors', received='2026-12-29T06:31:10Z',
                    sha256='f1a8f8fbe751f733e5d4382744cbf0732160a288f10af8aba400867d8fa029ba')
}
VINTAGE = '202610'
LIMITS = dict(daily='2025-12-31', monthly='2025-12')


def require(ok, why):
    if not ok:
        raise ValueError(why)


def digest(data):
    return sha256(data).hexdigest()


def save(path, data):
    if path.exists():
        require(data == path.read_bytes(), f'Refusing conflicting output {path.name}')
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as f:
            f.write(data)


def url(period):
    return FTP + SOURCES[period]['file'] + '_CSV.zip'


def fetch():
    """A changing upstream vintage cannot replace an earlier observation."""
    for k,v in SOURCES.items():
        target = CACHE/(k+'.zip')
        if not target.exists():
            req = Request(url(k),headers={'User-Agent':'Strata research archive verifier'})
            with urlopen(req,timeout=30) as r:
                require(r.status == 200 and r.url.startswith('https://'), 'Unexpected refresh')
                raw = r.read(2_000_001)
            require(digest(raw)==v['sha256'], 'New vintage. Preserve this study and use a separate version.')
            save(target,raw)
        require(digest(target.read_bytes())==v['sha256'], 'Cache digest mismatch')


def bps(s):
    v = s.strip()
    require(re.fullmatch(r'-?\d+\.\d{2}', v), 'Invalid precision or missing field')
    n = int(v.replace('.', ''))
    require(-5000<n<5000, 'Sentinel or invalid return')
    return n


def parse(text, period):
    require(VINTAGE+' CRSP database' in text.splitlines()[0], 'Unexpected CRSP vintage')
    header = ',Mkt-RF,SMB,HML,RF'
    lines = text.splitlines()
    require(lines.count(header)==(1 if period=='daily' else 2), 'Missing or ambiguous schema')
    fmt = '%Y%m%d' if period=='daily' else '%Y%m'
    rows = []
    for line in lines[lines.index(header)+1:]:
        if not line.strip():
            break
        fields = line.split(',')
        require(len(fields)==5, 'Unexpected column count')
        stamp = datetime.strptime(fields[0],fmt)
        require(fields[0]==stamp.strftime(fmt), 'Noncanonical date')
        date = stamp.date().isoformat()[:len(LIMITS[period])]
        require(not rows or date>rows[-1][0], 'Duplicate or unsorted date')
        if date>LIMITS[period]:
            break
        excess,rf = bps(fields[1]),bps(fields[4])
        rows.append((date,(excess+rf)/10000,rf/10000))
    return pd.DataFrame(rows,columns=['date','market','rf'])


def build():
    for k,v in SOURCES.items():
        raw = (CACHE/(k+'.zip')).read_bytes()
        require(digest(raw)==v['sha256'], 'Unpinned archive')
        member = v['file']+'.csv'
        with ZipFile(BytesIO(raw)) as z:
            require(z.namelist()==[member] and z.getinfo(member).file_size<2_000_000,'Unexpected ZIP layout')
            text = z.read(member).decode('ascii')
        x = parse(text,k)
        require(x.date.iloc[-1]==LIMITS[k], 'Incomplete archive')
        save(HERE/(k+'.csv'),x.to_csv(index=False,float_format='%.4f').encode())
        print(k,len(x),x.date.iloc[0],x.date.iloc[-1])


if __name__ == '__main__':
    arg = argparse.ArgumentParser()
    arg.add_argument('action',choices=['fetch','build'])
    if arg.parse_args().action=='fetch':
        fetch()
    else:
        build()
