"""Paper B–G only. Adjusted close snapshots with an explicit NYSE trading clock."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
from http.client import HTTPException
import json
from pathlib import Path
import re
import tempfile
import time
from urllib import error, parse, request
from zipfile import ZipFile, ZIP_DEFLATED
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

NY = ZoneInfo('America/New_York')
INDEX = {'^VIX', '^IRX', '^TNX'}
CORE = {'SPY', 'QQQ'} | INDEX
FINAL = '2027-12-31'
# NYSE published closures and the January 9, 2025 national day of mourning.
CLOSED = frozenset("""
2024-01-01 2024-01-15 2024-02-19 2024-03-29 2024-05-27 2024-06-19 2024-07-04 2024-09-02 2024-11-28 2024-12-25
2025-01-01 2025-01-09 2025-01-20 2025-02-17 2025-04-18 2025-05-26 2025-06-19 2025-07-04 2025-09-01 2025-11-27 2025-12-25
2026-01-01 2026-01-19 2026-02-16 2026-04-03 2026-05-25 2026-06-19 2026-07-03 2026-09-07 2026-11-26 2026-12-25
2027-01-01 2027-01-18 2027-02-15 2027-03-26 2027-05-31 2027-06-18 2027-07-05 2027-09-06 2027-11-25 2027-12-24
""".split())
HALF = frozenset("""
2024-07-03 2024-11-29 2024-12-24 2025-07-03 2025-11-28 2025-12-24 2026-11-27 2026-12-24 2027-11-26
""".split())


def _day(s):
    d = date.fromisoformat(s)
    if s != d.isoformat():
        raise ValueError('Date must be YYYY-MM-DD')
    return d


def sessions(start, end):
    """Inclusive range of market dates in ISO format, even when endpoints are holidays."""
    a, b = _day(start), _day(end)
    if not 2024 <= a.year <= b.year <= 2027 or a > b:
        raise ValueError('Calendar covers 2024–2027 only')
    return [d.isoformat() for d in (a+timedelta(days=i) for i in range((b-a).days+1))
            if d.weekday() < 5 and d.isoformat() not in CLOSED]


def last_session(now):
    """No early marks, even on half days. Never advance beyond the experiment."""
    if now.utcoffset() is None:
        raise ValueError('Aware timestamp required')
    local = now.astimezone(NY)
    last = local.date()-timedelta(days=int((local.hour, local.minute) < (16, 15)))
    end = min(last.isoformat(), FINAL)
    begin = max('2024-01-01', (_day(end)-timedelta(days=10)).isoformat())
    recent = sessions(begin, end)
    if not recent:
        raise ValueError('No closed session in range')
    return recent[-1]


def _now():
    return datetime.now(timezone.utc)


def _vendor(ticker):
    if not isinstance(ticker, str) or not (
        ticker in INDEX or re.fullmatch(r'[A-Z][A-Z0-9]{0,9}(?:[.-][A-Z])?', ticker)
    ):
        raise ValueError('Invalid symbol')
    return ticker.replace('.', '-')


def _url(ticker):
    return ('https://query1.finance.yahoo.com/v8/finance/chart/'
            + parse.quote(_vendor(ticker), safe='') + '?range=2y&interval=1d')


def _download(url):
    req = request.Request(url, headers={'User-Agent':'Mozilla/5.0 (compatible; portfolio research app)'})
    for attempt in range(3):
        try:
            with request.urlopen(req, timeout=18) as res:
                if res.status != 200:
                    raise ValueError('HTTP status {}'.format(res.status))
                data = res.read(2_000_001)
                if len(data) > 2_000_000:
                    raise ValueError('Oversized price response')
                return data
        except (OSError, HTTPException) as exc:
            if attempt == 2 or (isinstance(exc, error.HTTPError) and exc.code < 500):
                raise
            time.sleep(2**attempt)


def _read(ticker, raw, days, received):
    chart = json.loads(raw)['chart']
    if chart.get('error') or not chart.get('result') or len(chart['result']) != 1:
        raise ValueError('No unambiguous chart')
    r = chart['result'][0]
    m = r['meta']
    kind = 'INDEX' if ticker in INDEX else 'ETF' if ticker in CORE else 'EQUITY'
    if (m['symbol'] != _vendor(ticker) or m['currency'] != 'USD' or
            m['instrumentType'] != kind or m['dataGranularity'] != '1d' or
            m['exchangeTimezoneName'] not in ('America/New_York', 'America/Chicago')):
        raise ValueError('Unexpected market, symbol or quote type')
    dates = [datetime.fromtimestamp(t, NY).date().isoformat() for t in r['timestamp']]
    adj = r['indicators']['adjclose'][0]['adjclose']
    cash = r['indicators']['quote'][0]['close']
    if not (len(adj) == len(cash) == len(dates)) or dates != sorted(set(dates)):
        raise ValueError('Mismatched, duplicated or unordered sessions')
    # Yahoo daily bars can be stamped at the open. The independent market-time
    # metadata must confirm that the most recent bar has had time to close.
    latest = datetime.fromtimestamp(m['regularMarketTime'], NY)
    asof = latest.date().isoformat()
    if latest > received:
        raise ValueError('Source clock is ahead of receipt')
    if asof == days[-1]:
        close = 13 if asof in HALF else 16
        if ticker in ('^TNX', '^IRX'):
            close = min(15, close)
        if (latest.hour, latest.minute) < (close-1, 59):
            raise ValueError('Source has not reached the regular close')
        if asof not in dates:
            raise ValueError('Missing terminal session')
        terminal = cash[dates.index(asof)]
        if not np.isclose(float(terminal), float(m['regularMarketPrice']), rtol=1e-5, atol=.011):
            raise ValueError('Terminal close inconsistent with regular price')
    # Market holidays may appear on index feeds. Only regular equity sessions
    # on or before the requested cutoff may reach the trading code.
    v = pd.Series(adj, index=dates, dtype=float).reindex(days)
    close = pd.Series(cash, index=dates, dtype=float).reindex(days)
    if np.isinf(v).any() or np.isinf(close).any():
        raise ValueError('Infinite daily quote')
    if ticker not in ('^TNX', '^IRX') and ((v <= 0).any() or (close <= 0).any()):
        raise ValueError('Non-positive daily quote')
    return v.where(close.notna() & (v.index <= asof))


def _get(ticker, days):
    url = _url(ticker)
    raw = b''
    values = pd.Series(index=days, dtype=float)
    reported = None
    try:
        raw = _download(url)
        received = _now()
        values = _read(ticker, raw, days, received)
    except (OSError, HTTPException, ValueError, KeyError, IndexError, TypeError, OverflowError) as exc:
        received = _now()
        reported = type(exc).__name__ + ' ' + str(exc)[:128]
    if not reported and values.isna().any():
        reported = '{} absent closes, latest {}'.format(
            int(values.isna().sum()), values.last_valid_index() or 'unavailable')
    return values, raw, dict(url=url, received=received.isoformat(), issue=reported,
                             sha256=sha256(raw).hexdigest() if raw else None)


def fetch(symbols, start, end, folder, allow_missing=False):
    """Return dated closes and publish a new evidence snapshot under folder/quotes.

    Missing non-core values are never filled. By default a missing final quote
    blocks a snapshot. A successful short trading history may have leading gaps.
    """
    names = list(symbols)
    if isinstance(symbols, str) or not names or len({_vendor(t) for t in names}) != len(names):
        raise ValueError('Expected distinct ticker symbols')
    days = sessions(start, end)
    started = _now()
    if not days or days[-1] != end or end > last_session(started):
        raise ValueError('Expected a completed NYSE closing session')
    root = Path(folder)
    dest = root/'quotes'
    if dest.exists():
        raise FileExistsError(dest)
    root.mkdir(parents=True, exist_ok=True)
    symbols = ['SPY'] + [t for t in names if t != 'SPY']
    meta = {}
    data = {}

    def accept(t, result, archive):
        values, raw, info = result
        if ((t in {'SPY', 'QQQ'} and values.isna().any()) or
                (t in CORE or not allow_missing) and pd.isna(values.iloc[-1])):
            raise ValueError(t + ' incomplete price history: ' + str(info['issue']))
        if raw:
            archive.writestr(t+'.json', raw)
        data[t] = values
        meta[t] = info

    with tempfile.TemporaryDirectory(dir=root) as tmp:
        staging = Path(tmp)/'quotes'
        staging.mkdir()
        with ZipFile(staging/'raw.zip', 'x', compression=ZIP_DEFLATED, compresslevel=4) as archive:
            # Verify feed availability before requesting an entire roster.
            for ticker in symbols:
                if ticker in CORE:
                    accept(ticker, _get(ticker, days), archive)
            stocks = [t for t in symbols if t not in CORE]
            with ThreadPoolExecutor(max_workers=3) as pool:
                for t, result in zip(stocks, pool.map(lambda s: _get(s, days), stocks), strict=True):
                    accept(t, result, archive)
        df = pd.DataFrame(data, index=days, columns=names, dtype=float)
        df.index.name = 'date'
        df.attrs['issues'] = {k:m['issue'] for k,m in meta.items() if m['issue']}
        df.to_parquet(staging/'close.parquet', compression='zstd')
        finished = _now()
        if finished < started:
            raise ValueError('Clock moved backwards')
        report = dict(start=start, end=end, started=started.isoformat(), finished=finished.isoformat(),
                      names=names, calendar='NYSE', allow_missing=allow_missing,
                      sources=meta, files={p.name:sha256(p.read_bytes()).hexdigest()
                                          for p in sorted(staging.iterdir())})
        (staging/'manifest.json').write_text(json.dumps(report, indent=2, sort_keys=True)+'\n')
        # An existing nonempty destination cannot be replaced by directory rename.
        if dest.exists():
            raise FileExistsError(dest)
        staging.rename(dest)
    return df

