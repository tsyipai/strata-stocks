"""Rebuild or verify Phase 7 international ETF histories offline."""
import argparse
import csv
from datetime import datetime
from hashlib import sha256
from io import StringIO
import json
from math import isfinite
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
DAILY = HERE.parents[1] / 'phase6/market/daily.csv'
PACKAGED = HERE.parent / 'data/daily.csv'
CACHE = HERE.parents[2] / 'scratch/phase7/international'
SYMBOLS = ('EFA', 'EEM')
NY = ZoneInfo('America/New_York')
URL = ('https://query1.finance.yahoo.com/v8/finance/chart/{}?period1=1072915200'
       '&period2=1767225600&interval=1d&events=div%2Csplits&includeAdjustedClose=true')
SOURCE = {
    'EFA': 'af1dd21c4eb0b3b5603b932d47d1fd1afab414674a50677555000855f3d39e29',
    'EEM': '9a01f0d542e5e8f1f1111047e74c4c838c32270babb37eef660a68183398a1e6',
}
CALENDAR = 'e005fc2686d2141e4ac9d24d0c17f959f0560cbe42c2c93dae61864348f8101d'
DATES = '63bed4ce5e54c34c162b042eeec2859c414b4689f816e36f2bc72108c98b08b0'
PRICES = '38c7dff48309cefa763f8df3067394eff2f690e7b8ecba086f1a6cf7d0ee9af8'
CHECKS = 'd0833738925f0e90da9eaf131cc45e31ce2151d4922f48edcfb4e92b49c5b893'
# Yahoo groups one earlier distribution under the first in-window session key.
PRIOR_EVENT = {'key': '1073053800', 'date': 1072881000, 'amount': 0.013444}
PRICE_FIELDS = ['date', *SYMBOLS]
CHECK_FIELDS = ['date'] + [s+'_'+f for s in SYMBOLS for f in ('close', 'dividend', 'split')]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(body):
    return sha256(body).hexdigest()


def sessions(dates):
    """Match the exact ordered calendar even in a portable archive with no Phase 6 tree."""
    require(digest(('\n'.join(dates)+'\n').encode()) == DATES, 'Unexpected ETF sessions')
    require(PACKAGED.is_file(), 'Missing Phase 7 daily reference')
    for path in ([PACKAGED, DAILY] if DAILY.is_file() else [PACKAGED]):
        raw = path.read_bytes()
        require(digest(raw) == CALENDAR, 'Phase 6 daily reference changed')
        expected = [r['date'] for r in csv.DictReader(StringIO(raw.decode('ascii')))
                    if '2004' <= r['date'] < '2026']
        require(dates == expected, 'US session mismatch')


def day(stamp):
    return datetime.fromtimestamp(stamp, NY).date().isoformat()


def positive(x):
    return type(x) in (int, float) and isfinite(x) and x > 0


def parse(chart, symbol):
    require(chart['error'] is None and len(chart['result']) == 1, 'Unexpected chart response')
    q = chart['result'][0]
    expected = dict(symbol=symbol, instrumentType='ETF', fullExchangeName='NYSEArca',
                    currency='USD', exchangeTimezoneName=NY.key, dataGranularity='1d')
    require(all(q['meta'][k] == v for k, v in expected.items()), 'Incorrect ETF or price units')
    dates = [day(t) for t in q['timestamp']]
    sessions(dates)
    adj = q['indicators']['adjclose'][0]['adjclose']
    close = q['indicators']['quote'][0]['close']
    require(len(adj) == len(close) == len(dates) and all(map(positive, adj+close)), 'Invalid prices')
    actions = {}
    for kind in ('dividends', 'splits'):
        values = {}
        for key, event in q['events'][kind].items():
            if symbol == 'EEM' and kind == 'dividends' and dict(key=key, **event) == PRIOR_EVENT:
                continue
            date = day(event['date'])
            require(str(event['date']) == key and date in dates and date not in values,
                    'Ambiguous corporate action')
            value = event['amount'] if kind == 'dividends' else event['numerator']/event['denominator']
            require(positive(value), 'Invalid corporate action')
            values[date] = value
        actions[kind] = values
    checks = [(c, actions['dividends'].get(d, 0), actions['splits'].get(d, 1))
              for d, c in zip(dates, close, strict=True)]
    return dates, adj, checks


def csv_bytes(header, rows):
    out = StringIO()
    writer = csv.writer(out, lineterminator='\n')
    writer.writerow(header)
    writer.writerows(rows)
    return out.getvalue().encode('ascii')


def build(cache=CACHE):
    inputs = []
    for s in SYMBOLS:
        data = (cache/(s+'.json')).read_bytes()
        require(digest(data) == SOURCE[s], 'Unexpected Yahoo vintage for '+s)
        inputs.append(parse(json.loads(data)['chart'], s))
    (dates, efa, left), (other, eem, right) = inputs
    require(dates == other, 'ETF sessions differ')
    return (csv_bytes(PRICE_FIELDS, zip(dates, efa, eem, strict=True)),
            csv_bytes(CHECK_FIELDS, ([d, *a, *b] for d, a, b in zip(dates, left, right, strict=True))))


def reconcile(dates, adj, close, div, split):
    require(len(dates) == len(adj) == len(close) == len(div) == len(split), 'Unpaired observations')
    require(all(map(positive, adj+close+split)), 'Missing or invalid value')
    require(div[0] == 0 and all(positive(d) or d == 0 for d in div), 'Invalid distribution')
    errors = []
    for i in range(1, len(dates)):
        require(close[i-1] > div[i], 'Impossible ex-dividend adjustment')
        # Both close series already account for splits. Apply each dividend only in this check.
        gap = abs(adj[i]/adj[i-1] - close[i]/(close[i-1]-div[i])) * 10000
        require(gap < .02, 'Adjustment mismatch on '+dates[i])
        errors.append(gap)
    return dict(dividends=sum(x > 0 for x in div),
                splits={d: x for d, x in zip(dates, split) if x != 1},
                maxErrorBp=round(max(errors), 8), pairedReturns=len(errors))


def audit(prices, checks):
    require(digest(prices) == PRICES, 'Prices changed')
    require(digest(checks) == CHECKS, 'Adjustment evidence changed')
    records = []
    for body, fields in ((prices, PRICE_FIELDS), (checks, CHECK_FIELDS)):
        reader = csv.DictReader(StringIO(body.decode('ascii')))
        require(reader.fieldnames == fields, 'Unexpected fields')
        rows = list(reader)
        dates = [r['date'] for r in rows]
        sessions(dates)
        records.append(rows)
    quotes, details = records
    report = dict(first=dates[0], last=dates[-1], sessions=len(dates), currency='USD',
                  phase6DailySha256=CALENDAR, sessionsSha256=DATES, pricesSha256=digest(prices),
                  checksSha256=digest(checks), retrievedUtc='2026-12-29T06:56:41Z',
                  excludedEemDividend=PRIOR_EVENT, source={})
    for s in SYMBOLS:
        stats = reconcile(dates, [float(r[s]) for r in quotes],
                          *([float(r[s+'_'+k]) for r in details] for k in ('close', 'dividend', 'split')))
        report['source'][s] = dict(url=URL.format(s), sha256=SOURCE[s], **stats)
    return (json.dumps(report, indent=2, sort_keys=True, allow_nan=False)+'\n').encode()


def verify(rebuild=False):
    prices, checks, manifest = [HERE/name for name in ('prices.csv', 'checks.csv', 'manifest.json')]
    p, c = build() if rebuild else (prices.read_bytes(), checks.read_bytes())
    m = audit(p, c)
    for path, data in ((prices, p), (checks, c), (manifest, m)):
        if rebuild and not path.exists():
            with path.open('xb') as f:
                f.write(data)
        else:
            require(path.read_bytes() == data, 'Conflict in '+path.name)
    return json.loads(m)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['build', 'check'], nargs='?', default='check')
    print(json.dumps(verify(parser.parse_args().action == 'build'), indent=2))
