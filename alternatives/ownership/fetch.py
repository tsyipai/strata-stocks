"""Download original manager holdings via SEC submissions and EDGAR filing directories."""
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from hashlib import sha256
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor, as_completed
from threading import Lock
import json, os, time, gzip, re
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CACHE = HERE / '.cache'
START = '2013-08-01'
END = '2025-11-26'
MANAGERS = {'Vanguard': 102909, 'FMR': 315066, 'Dodge': 200217, 'Primecap': 763212}
URL = 'https://data.sec.gov/submissions/'

def digest(b):
    return sha256(b).hexdigest()

def require(q, message):
    if not q:
        raise ValueError(str(message))
guard = Lock()
after = 0.0

def wait():
    global after
    with guard:
        time.sleep(max(0, after - time.monotonic()))
        after = time.monotonic() + 0.34

def get(name, url, replay=False):
    f = CACHE / (name + '.gz')
    m = CACHE / (name + '.meta')
    if f.exists() and m.exists():
        b = gzip.decompress(f.read_bytes())
        a = json.loads(m.read_bytes())
        require(a['url'] == url and a['sha256'] == digest(b), name)
        return (b, a)
    require(not replay, name + ' missing')
    for i in range(2):
        wait()
        req = Request(url, headers={'User-Agent': os.environ['SEC_USER_AGENT'], 'Accept-Encoding': 'gzip'})
        try:
            with urlopen(req, timeout=45) as response:
                b = response.read(36000000)
                if response.headers.get('Content-Encoding') == 'gzip':
                    b = gzip.decompress(b)
                require(len(b) < 36000000 and b, 'oversize')
                a = dict(url=url, sha256=digest(b), retrieved=datetime.now(timezone.utc).isoformat(), bytes=len(b), source=name)
            m.write_text(json.dumps(a))
            f.write_bytes(gzip.compress(b, compresslevel=2, mtime=0))
            return (b, a)
        except Exception as e:
            if i or (isinstance(e, HTTPError) and e.code in (404, 403, 429)):
                raise
            time.sleep(2)

def filings(name, inventory, replay=False):
    cik = MANAGERS[name]
    stem = f'CIK{cik:010}'

    def read(file):
        b, a = get(file, URL + file, replay)
        inventory.append(a)
        return json.loads(b)
    r = read(stem + '.json')
    require(int(r['cik']) == cik, 'CIK mismatch')
    print(name, r['name'], flush=True)
    shards = [r['filings']['recent']]
    for x in r['filings']['files']:
        if x['filingTo'] < START or x['filingFrom'] > END:
            continue
        require(re.fullmatch(stem + '-submissions-[0-9]+.json', x['name']), x['name'])
        shards.append(read(x['name']))
    out = []
    for t in shards:
        for i, k in enumerate(t['form']):
            if k != '13F-HR' or not START <= t['filingDate'][i] <= END:
                continue
            acc = t['accessionNumber'][i]
            require(re.fullmatch('[0-9]{10}-[0-9]{2}-[0-9]{6}', acc), acc)
            out.append(dict(manager=name, cik=cik, accession=acc, report=t['reportDate'][i], filed=t['filingDate'][i], accepted=t['acceptanceDateTime'][i]))
    print(name, len(out), 'original 13F filings', flush=True)
    return out

def holding(row, inventory, replay=False):
    cik = row['cik']
    acc = row['accession']
    base = f'https://www.sec.gov/Archives/edgar/data/{cik}/' + acc.replace('-', '') + '/'
    raw, meta = get(acc + '.json', base + 'index.json', replay)
    inventory.append(meta)
    names = [r['name'] for r in json.loads(raw)['directory']['item'] if r['name'].lower().endswith('.xml') and r['name'].lower() != 'primary_doc.xml']
    require(len(names) == 1 and re.fullmatch('[a-zA-Z0-9_ .-]+', names[0]), names)
    url = base + names[0].replace(' ', '%20')
    body, meta = get(acc + '.xml', url, replay)
    inventory.append(meta)
    require(b'<!DOCTYPE' not in body and b'<!ENTITY' not in body and (b'infoTable' in body), 'bad body')
    return body

def main():
    CACHE.mkdir(exist_ok=True)
    inventory = []
    with ThreadPoolExecutor(max_workers=5) as pool:
        rows = []
        for f in as_completed([pool.submit(filings, key, inventory) for key in MANAGERS]):
            rows.extend(f.result())
        require(len(rows) == 200, 'Expected 200 filings')
        fs = {pool.submit(holding, r, inventory): r for r in sorted(rows, key=lambda r: (r['filed'], r['manager']), reverse=True)}
        for i, f in enumerate(as_completed(fs), 1):
            f.result()
            if i % 20 == 0:
                print('finished', i, flush=True)
if __name__ == '__main__':
    main()
