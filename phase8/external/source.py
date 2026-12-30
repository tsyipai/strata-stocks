"""Phase 8 external inputs. Verify offline or replay from the original vendor files."""
import argparse
import csv
from datetime import datetime
from decimal import Decimal
from hashlib import sha256
from io import StringIO
import json
from math import isfinite
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
CACHE = HERE.parents[2] / 'scratch/phase8/external'
DATA = HERE.parent / 'data'
ETFS = ('EWJ', 'EWG', 'EWU', 'EWC', 'EWZ', 'SPY')
INDICES = ('VIX', 'VIX3M')
NY = ZoneInfo('America/New_York')
START, END = '2004-01-01', '2025-12-31'
VIX_START = '2009-09-18'
EARLY = dict(key='1073053800', date=1072881000, amount=0.014)
DAILY = 'e005fc2686d2141e4ac9d24d0c17f959f0560cbe42c2c93dae61864348f8101d'
SPY = '44412021bb1bc4468dfdee5a1cfc7b8b618fec392381e88ab2b44ecba5731c84'
CONTEXT = '641c54d1de437dad913dd0727bad1afb966be3dd30ac7ff4c33b564ac38328bc'
SOURCES = '9b15431de3f0dcba05b4db49270fa2b737d4aafc1b7100d1946c085da2079f8a'
SESSIONS = '63bed4ce5e54c34c162b042eeec2859c414b4689f816e36f2bc72108c98b08b0'
FIELDS = {
    'prices.csv': ['date', *ETFS, 'volume'],
    'checks.csv': ['date', *(s+'_'+k for s in ETFS for k in ('close','dividend','split'))],
    'vix.csv': ['date', *INDICES],
}
HASHES = {
    'prices.csv': 'e36e89c0c8e5675fb4e942a886b89927854cbe949fd1860fcfc4071df60dbe10',
    'checks.csv': 'b95a24497592ab0207273b79074e238ca077d87c3c674d0ddc73332584802e42',
    'vix.csv': '57572b1d0851030e3f7430ef8b0be2fb818d2b90ccb11760921f7d0785fca535',
}


def require(condition, msg):
    if not condition:
        raise ValueError(msg)


def digest(raw):
    return sha256(raw).hexdigest()


def checked(path, expected):
    raw = path.read_bytes()
    require(digest(raw) == expected, 'Unexpected hash for '+path.name)
    return raw


def refs(name, expected):
    return list(csv.DictReader(StringIO(checked(DATA/name, expected).decode('ascii'))))


def calendar():
    dates = [r['date'] for r in refs('daily.csv', DAILY) if START <= r['date'] <= END]
    require(digest(('\n'.join(dates)+'\n').encode()) == SESSIONS, 'Wrong daily dates')
    return dates


def receipts():
    sources = json.loads(checked(HERE/'sources.json', SOURCES))
    require(tuple(sources) == ETFS+INDICES, 'Source set changed')
    return sources


def encode(name, rows):
    stream = StringIO()
    writer = csv.writer(stream, lineterminator='\n')
    writer.writerow(FIELDS[name])
    writer.writerows(rows)
    return stream.getvalue().encode('ascii')


def day(stamp):
    return datetime.fromtimestamp(stamp, NY).date().isoformat()


def positive(x):
    return type(x) in (int, float) and isfinite(x) and x > 0


def parse_etf(s, raw, dates):
    chart = json.loads(raw)['chart']
    require(chart['error'] is None and len(chart['result']) == 1, 'Chart error')
    q = chart['result'][0]
    for key, val in dict(symbol=s, instrumentType='ETF', currency='USD',
                         fullExchangeName='NYSEArca', exchangeTimezoneName=NY.key,
                         dataGranularity='1d').items():
        require(q['meta'][key] == val, 'Metadata mismatch '+s+' '+key)
    require([day(t) for t in q['timestamp']] == dates, 'Dates differ '+s)
    adj = q['indicators']['adjclose'][0]['adjclose']
    quote = q['indicators']['quote'][0]
    close = quote['close']
    require(len(close) == len(adj) == len(dates) and all(map(positive, close+adj)),
            'Invalid prices '+s)
    dividends, splits = {}, {}
    require(set(q['events']) <= {'dividends','splits'}, 'Unexpected events')
    for key, events in q['events'].items():
        is_div = key == 'dividends'
        ledger = dividends if is_div else splits
        for stamp, event in events.items():
            if s == 'EWZ' and is_div and dict(key=stamp, **event) == EARLY:
                continue
            d = day(event['date'])
            require(stamp == str(event['date']) and d in dates and d not in ledger,
                    'Unexpected event date '+s)
            value = event['amount'] if is_div else event['numerator']/event['denominator']
            require(positive(value), 'Invalid event '+s)
            ledger[d] = value
    checks = [(c, dividends.get(d, 0), splits.get(d, 1)) for d,c in zip(dates, close, strict=True)]
    return adj, checks, quote['volume'] if s == 'SPY' else None


def parse_index(raw):
    reader = csv.reader(StringIO(raw.decode('utf-8-sig')), strict=True)
    require(next(reader) == ['DATE','OPEN','HIGH','LOW','CLOSE'], 'Index header')
    result = {}
    last = ''
    for row in reader:
        d = datetime.strptime(row[0], '%m/%d/%Y').date().isoformat()
        if not START <= d <= END:
            continue
        require(d > last and len(row) == 5, 'Invalid index row '+d)
        last = d
        if row[-1] not in ('', '.'):
            value = Decimal(row[-1])
            require(value.is_finite() and 0 < value < 200, 'Invalid index '+d)
            result[d] = format(value.normalize(), 'f')
    return result


def build():
    dates = calendar()
    sources = receipts()

    def read(s):
        raw = checked(CACHE/(s+('.json' if s in ETFS else '.csv')), sources[s]['sha256'])
        require(len(raw) == sources[s]['bytes'], 'Unexpected file size '+s)
        return raw

    etf = {s: parse_etf(s, read(s), dates) for s in ETFS}
    v, m = (parse_index(read(s)) for s in INDICES)
    require(list(m) == [d for d in dates if d >= VIX_START], 'VIX3M coverage')
    require(all(d in v for d in dates), 'VIX coverage')
    return {
        'prices.csv': encode('prices.csv', zip(dates, *(etf[s][0] for s in ETFS),
                                                etf['SPY'][2], strict=True)),
        'checks.csv': encode('checks.csv', ([d, *(x for s in ETFS for x in etf[s][1][i])]
                                            for i,d in enumerate(dates))),
        'vix.csv': encode('vix.csv', ((d, v[d], m[d]) for d in m if d in v)),
    }


def records(name, raw, dates):
    require(digest(raw) == HASHES[name], 'Hash mismatch '+name)
    reader = csv.DictReader(StringIO(raw.decode('ascii')), strict=True)
    require(reader.fieldnames == FIELDS[name], 'Column mismatch '+name)
    rows = list(reader)
    require([r['date'] for r in rows] == dates, 'Calendar mismatch '+name)
    return rows


def reconcile(dates, adj, close, dividend, split):
    require(len(adj) == len(close) == len(dividend) == len(split) == len(dates), 'Unpaired prices')
    require(all(map(positive, adj+close+split)), 'Invalid price or split')
    require(dividend[0] == 0 and all(d == 0 or positive(d) for d in dividend), 'Invalid dividend')
    errors = []
    for i in range(1,len(dates)):
        require(close[i-1] > dividend[i], 'Dividend exceeds prior close')
        # The ordinary close already accounts for splits.
        err = abs(adj[i]/adj[i-1] - close[i]/(close[i-1]-dividend[i]))*10000
        require(err < .02, 'Adjustment mismatch on '+dates[i])
        errors.append(err)
    return dict(dividends=sum(x > 0 for x in dividend), pairedReturns=len(errors),
                maxErrorBp=round(max(errors), 8),
                splits={d:x for d,x in zip(dates, split) if x != 1})


def spy_comparison(prices):
    previous = refs('spy.csv', SPY)
    current = [r for r in prices if r['date'] >= '2008-01-02']
    dates = [r['date'] for r in previous]
    require(dates == [r['date'] for r in current], 'Archived SPY sessions mismatch')
    a, b = ([float(r['SPY']) for r in rows] for rows in (previous, current))
    require(all(map(positive, a+b)), 'Invalid SPY')
    errors = [abs(a[i]/a[i-1]-b[i]/b[i-1])*10000 for i in range(1,len(a))]
    require(max(errors) < .02, 'SPY daily return mismatch')
    return dict(firstPrice=dates[0], lastPrice=dates[-1], pairedReturns=len(errors),
                maxDate=dates[1+errors.index(max(errors))], maxErrorBp=round(max(errors), 8),
                meanErrorBp=round(sum(errors)/len(errors), 8))


def audit(files):
    receipts()
    dates = calendar()
    pairs = [d for d in dates if d >= VIX_START]
    p, c, v = (records(name, files[name], pairs if name == 'vix.csv' else dates) for name in FIELDS)
    volume = [int(r['volume']) for r in p]
    require(all(map(positive, volume)), 'Invalid volume')
    etfs = {}
    for s in ETFS:
        etfs[s] = reconcile(dates, [float(r[s]) for r in p],
                            *([float(r[s+'_'+k]) for r in c] for k in ('close','dividend','split')))
    context = {r['date']: r['VIX'] for r in refs('context.csv', CONTEXT) if r['VIX']}
    require(all(r['VIX'] == context.get(r['date']) for r in v), 'Archived VIX differs')
    require(all(0 < float(r[s]) < 200 for r in v for s in INDICES), 'Invalid volatility')
    report = dict(
        sha256={**HASHES, 'sources.json': SOURCES, '../data/daily.csv': DAILY,
                '../data/spy.csv': SPY, '../data/context.csv': CONTEXT},
        sessionsSha256=SESSIONS, sessions=len(p), first=dates[0], last=dates[-1], currency='USD',
        excludedEWZDividend=EARLY, adjustments=etfs, spyComparison=spy_comparison(p),
        spyVolume=dict(minShares=min(volume), maxShares=max(volume)),
        volatility=dict(first=pairs[0], last=pairs[-1], sessions=len(pairs), matchedVIX=len(v)))
    return (json.dumps(report, indent=2, sort_keys=True, allow_nan=False)+'\n').encode()


def verify(rebuild=False):
    files = build() if rebuild else {name: (HERE/name).read_bytes() for name in FIELDS}
    files['manifest.json'] = audit(files)
    for name, raw in files.items():
        path = HERE/name
        if rebuild and not path.exists():
            with path.open('xb') as out:
                out.write(raw)
        else:
            require(path.read_bytes() == raw, 'Archive content mismatch '+name)
    return json.loads(files['manifest.json'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['check', 'build'], nargs='?', default='check')
    print(json.dumps(verify(parser.parse_args().action == 'build'), indent=2))
