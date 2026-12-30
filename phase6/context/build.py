"""Daily FRED observations and Cboe VIX close. Preserve observation dates and gaps."""
import argparse
import csv
import hashlib
import io
import json
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
CACHE = HERE / '.cache'
SOURCES = HERE / 'sources.json'
OUTPUT = HERE / 'observations.csv'
END = '2025-12-31'
FIRST = dict(DGS10='1962-01-02', DTB3='1954-01-04', DGS3MO='1981-09-01',
             DBAA='1986-01-02', DAAA='1983-01-03', VIX='1990-01-02')
COLUMNS = ['date', *FIRST]


def url(key):
    if key == 'VIX':
        return 'https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv'
    return 'https://fred.stlouisfed.org/graph/fredgraph.csv?id=' + key


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(obj):
    return (json.dumps(obj, indent=2, allow_nan=False) + '\n').encode()


def put(path, body):
    if path.exists():
        require(path.read_bytes() == body, f'Conflicting evidence {path.name}')
        return
    with path.open('xb') as f:
        f.write(body)


def canonical(key, text):
    if text in ('', '.'):
        return ''
    num = Decimal(text)
    require(num.is_finite(), f'Nonfinite {key}')
    good = 0 < num < 200 if key == 'VIX' else -10 < num < 100
    require(good, f'Out of bounds {key}')
    return format(num.normalize(), 'f')


def decode(raw, key):
    rows = csv.reader(io.StringIO(raw.decode('utf-8-sig')), strict=True)
    vix = key == 'VIX'
    header = ['DATE','OPEN','HIGH','LOW','CLOSE'] if vix else ['observation_date',key]
    require(next(rows) == header, f'Unexpected {key} header')
    result = {}
    last = ''
    for row in rows:
        require(len(row) == len(header), f'Wrong row width {key}')
        d = datetime.strptime(row[0], '%m/%d/%Y').date() if vix else date.fromisoformat(row[0])
        stamp = d.isoformat()
        require(d.weekday() < 5 and stamp > last, f'Duplicate, non-trading or unordered {key} date')
        last = stamp
        if stamp <= END:
            result[stamp] = canonical(key, row[-1])
    return result


def assemble(files):
    data = {key:decode(files[key], key) for key in FIRST}
    stamps = sorted(set().union(*(series.keys() for series in data.values())))
    out = io.StringIO()
    writer = csv.writer(out, lineterminator='\n')
    writer.writerow(COLUMNS)
    for stamp in stamps:
        writer.writerow([stamp, *(data[k].get(stamp, '') for k in FIRST)])
    return out.getvalue().encode()


def audit(body):
    reader = csv.DictReader(io.StringIO(body.decode('utf-8')))
    require(reader.fieldnames == COLUMNS, 'Column drift')
    d = list(reader)
    stamps = [row['date'] for row in d]
    require(stamps == sorted(set(stamps)), 'Unordered panel')
    dates = list(map(date.fromisoformat, stamps))
    require(stamps[0] == min(FIRST.values()) and stamps[-1] == END, 'Wrong window')
    require(all(x.weekday()<5 for x in dates), 'Unexpected weekend')
    require(sum((dates[i]-dates[i-1]).days == (3 if dates[i].weekday()==0 else 1)
                for i in range(1,len(dates))) == len(dates)-1, 'Expected complete weekday calendar')
    summary = {}
    for key in FIRST:
        v = [(x, Decimal(row[key])) for x,row in zip(dates,d,strict=True) if row[key]]
        require(all(canonical(key, row[key]) == row[key] for row in d), 'Unnormalized '+key)
        require(v[0][0].isoformat() == FIRST[key] and v[-1][0].isoformat() == END, 'Series span '+key)
        gap = max((b[0]-a[0]).days for a,b in zip(v,v[1:]))
        require(gap<=7, f'Unexpected gap {key}')
        summary[key] = dict(first=FIRST[key], last=END, valid=len(v), maxGapDays=gap,
                            minimum=float(min(x[1] for x in v)), maximum=float(max(x[1] for x in v)))
    pairs = {}
    for hi, lo in [('DGS10','DTB3'),('DGS10','DGS3MO'),('DBAA','DAAA')]:
        valid = [r['date'] for r in d if r[hi] and r[lo]]
        pairs[hi+'-'+lo] = dict(first=valid[0], last=valid[-1], valid=len(valid))
    return dict(sha256=digest(body), rows=len(d), series=summary, pairs=pairs)


def capture(key):
    req = Request(url(key), headers={'User-Agent':'Strata historical research/1.0'})
    with urlopen(req, timeout=35) as r:
        require(r.status==200 and r.geturl().startswith('https://'), 'Invalid response '+key)
        data = r.read(2_000_001)
        require(0 < len(data) <= 2_000_000, 'Invalid size '+key)
        return data, dict(url=url(key), effectiveUrl=r.geturl(),
                          received=datetime.now(timezone.utc).isoformat(),
                          modified=r.headers.get('Last-Modified'),
                          bytes=len(data), sha256=digest(data))


def verify():
    manifest = json.loads((HERE/'manifest.json').read_text())
    sources = json.loads(SOURCES.read_bytes())
    require(list(sources)==list(FIRST), 'Unexpected source inventory')
    for key, meta in sources.items():
        require(meta['url']==url(key) and len(meta['sha256'])==64 and meta['bytes']>0,
                'Invalid source '+key)
        require(datetime.fromisoformat(meta['received']).tzinfo is not None, 'Missing source clock')
    body = OUTPUT.read_bytes()
    require(manifest == info(body), 'Hash or coverage mismatch')
    return manifest['panel']


def info(body):
    return dict(panel=audit(body), sources=digest(SOURCES.read_bytes()),
                builder=digest((HERE/'build.py').read_bytes()))


def replay():
    sources = json.loads(SOURCES.read_bytes())
    raw = {k:(CACHE/(k+'.csv')).read_bytes() for k in FIRST}
    for k,content in raw.items():
        require(digest(content)==sources[k]['sha256'] and len(content)==sources[k]['bytes'],
                'Raw archive changed '+k)
    body = assemble(raw)
    manifest = info(body)
    put(OUTPUT, body)
    put(HERE/'manifest.json', encode(manifest))
    return verify()


def fetch():
    CACHE.mkdir(exist_ok=True)
    sources = json.loads(SOURCES.read_bytes()) if SOURCES.exists() else {}
    for k in FIRST:
        path = CACHE/(k+'.csv')
        if path.exists() and k in sources:
            require(digest(path.read_bytes())==sources[k]['sha256'], 'Unexpected cache '+k)
            continue
        data, meta = capture(k)
        decode(data,k)
        if k in sources:
            require(sources[k]['sha256']==meta['sha256'],
                    f'{k} was updated. Use packaged observations and check, or refresh in a clean copy.')
        put(path,data)
        sources[k]=sources.get(k,meta)
    put(SOURCES,encode(sources))
    return replay()


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['check','replay','fetch'], default='check', nargs='?')
    print(json.dumps({'check':verify, 'replay':replay, 'fetch':fetch}[parser.parse_args().action](),
                     indent=2))

