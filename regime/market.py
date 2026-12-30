"""Trailing market state before each historical Strata signal."""
from pathlib import Path
import numpy as np
import pandas as pd
from enrichment.finra.fetch import digest, encode, require, write

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
QUOTES = ROOT/'lab/data/quotes.parquet'
SOURCES = ROOT/'lab/data/quote_sources.csv'
SIGNALS = ROOT/'phase2/inputs.parquet'


def state(previous):
    """Accept exactly 252 prior sessions. All measures are defined at the final close."""
    p = np.asarray(previous, dtype=float)
    require(p.shape == (252,) and (p > 0).all() and np.isfinite(p).all(),
            'Expected 252 consecutive valid prior closes')
    close = p[-1]
    high = p.max()
    ma200 = p[-200:].mean()
    vol21 = np.diff(np.log(p[-22:])).std(ddof=1) * np.sqrt(252)
    # Compare prices directly so that 90 / 100 - 1 rounds correctly at the boundary.
    stress = (close < ma200) or (close <= .90 * high) or (vol21 >= .25)
    return dict(close=close, ma200=ma200, drawdown=close/high-1,
                vol21=vol21, ret63=close/p[-64]-1, trend=close/ma200-1,
                stress=int(stress))


def panel(spy, dates):
    """Signal-day prices and later observations are excluded even on month ends."""
    dates = pd.Index(dates)
    for ix in (spy.index, dates):
        require(ix.is_unique and ix.is_monotonic_increasing and len(ix)>0,
                'Empty, duplicate or unordered dates')
        require((pd.to_datetime(ix).strftime('%Y-%m-%d') == ix).all(), 'Invalid date')
    rows = []
    for signal, i in zip(dates, spy.index.get_indexer(dates), strict=True):
        require(i >= 252, f'Missing session or insufficient history for {signal}')
        window = spy.iloc[i-252:i]
        rows.append(dict(date=signal, asof=window.index[-1], **state(window)))
    result = pd.DataFrame(rows)
    require((result['asof'] < result.date).all(), 'Time ordering')
    return result


def build():
    dates = pd.read_parquet(SIGNALS, columns=['date']).date.drop_duplicates().sort_values()
    spy = pd.read_parquet(QUOTES, columns=['SPY']).SPY
    require(dates.str[:7].tolist() == pd.period_range('2009-12','2025-11',freq='M').astype(str).tolist(),
            'Changed study calendar')
    frame = panel(spy, dates)
    body = frame.to_csv(index=False).encode()
    meta = dict(source='Yahoo SPY adjusted closes', rows=len(frame),
                first=frame.date.iloc[0], last=frame.date.iloc[-1],
                sessionsBeforeFirst=int(spy.index.get_loc(frame.date.iloc[0])),
                stressed=int(frame.stress.sum()), output=digest(body),
                hashes={str(p.relative_to(ROOT)):digest(p.read_bytes())
                        for p in [QUOTES, SOURCES, SIGNALS, HERE/'market.py']})
    return body, meta


if __name__ == '__main__':
    data, metadata = build()
    write(HERE/'market.csv', data)
    write(HERE/'market.json', encode(metadata))
    print(encode(metadata).decode())
