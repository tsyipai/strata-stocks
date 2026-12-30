"""Merge archived histories, validate the full replay and promote it atomically."""
import csv
import gzip
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

from prices import DATA, PRICES, ETFS, CONTROLS, rosters
from strategy import snapshot, targets, START, SPLIT

# NYSE sessions in calendar years 2010 through 2025, including ad hoc closures.
SESSION_COUNTS = (252, 252, 250, 252, 252, 252, 252, 251,
                  251, 252, 253, 252, 251, 250, 252, 250)
ARCHIVES = ('HWM', 'DD_OLD', 'WBA')
COMPARATORS = [*CONTROLS, 'NVDA', 'MSFT', 'AAPL']


def check_dates(days, previous=None):
    if (not isinstance(days, pd.DatetimeIndex) or len(days) == 0 or days.hasnans
            or days.tz is not None or not days.equals(days.normalize())
            or not days.is_unique or not days.is_monotonic_increasing
            or (days.dayofweek >= 5).any()):
        raise ValueError('Expected unique ascending weekday dates')
    if pd.Timestamp('2025-12-31') not in days:
        raise ValueError('Missing December 31, 2025 close')
    for year, count in enumerate(SESSION_COUNTS, 2010):
        if (days.year == year).sum() != count:
            raise ValueError(f'Expected {count} trading sessions in {year}')
    if previous is not None:
        missing = previous[previous.year >= 2010].difference(days)
        if len(missing):
            raise ValueError(f'Previously verified session missing: {missing[0].date()}')
    # Before a subsequent January can use December signals, check every
    # scheduled weekday except Christmas (or its observed holiday).
    for year in range(2026, days[-1].year):
        christmas = pd.Timestamp(year, 12, 25)
        observed = christmas + pd.Timedelta(days={5: -1, 6: 1}.get(christmas.weekday(), 0))
        expected = pd.bdate_range(f'{year}-12-01', f'{year}-12-31').drop(observed)
        actual = days[(days.year == year) & (days.month == 12)]
        if not actual.equals(expected):
            raise ValueError(f'Check the December {year} market calendar before rebalancing')


def verify(d, dow, previous=None):
    check_dates(d.index, previous)
    if not d.columns.is_unique:
        raise ValueError('Duplicate price columns')
    if (dow[['year', 'ticker', 'name', 'sector']].isna().any().any()
            or dow.duplicated(['year', 'ticker']).any()
            or dow.ticker.isin([*ETFS, *CONTROLS]).any()):
        raise ValueError('Incomplete or conflicting roster entries')
    required = set(dow.ticker).union(ETFS, COMPARATORS)
    missing = required.difference(d.columns[d.notna().any()])
    if missing:
        raise ValueError(f'Missing price columns: {sorted(missing)}')
    if ((d <= 0) | np.isinf(d)).any().any():
        raise ValueError('Prices must be finite and positive')
    if d.SPY.isna().any() or d.loc['2020-12-31':, COMPARATORS].isna().any().any():
        raise ValueError('Missing benchmark prices')
    for year in range(START, d.index[-1].year + 1):
        s = snapshot(d, dow, year)
        if year < SPLIT:
            targets(d, s)
        elif d.loc[s.trade:f'{year}-12-31', s.members.index].isna().any().any():
            raise ValueError(f'Missing evaluation prices in {year}')


def assemble():
    candidate = DATA / 'candidate.csv.gz'
    # Pandas would silently append numeric suffixes to duplicate headers.
    with gzip.open(candidate, 'rt') as source:
        header = next(csv.reader(source))
    if len(header) != len(set(header)):
        raise ValueError('Duplicate candidate price columns')
    d = pd.read_csv(candidate, index_col='date', parse_dates=True)
    for ticker in ARCHIVES:
        d[ticker] = pd.read_csv(DATA / (ticker + '.csv'), index_col='date', parse_dates=True)[ticker]
    for ticker, until in [('DD', '2017-08-31'), ('DOW', '2019-04-01')]:
        if ticker in d:
            d.loc[d.index <= pd.Timestamp(until), ticker] = np.nan
    dow = rosters(DATA)
    previous = None
    if PRICES.exists():
        previous = pd.read_csv(PRICES, usecols=['date'], index_col='date', parse_dates=True).index
    verify(d, dow, previous)
    with TemporaryDirectory(dir=PRICES.parent) as folder:
        temp = Path(folder) / PRICES.name
        d.sort_index(axis=1).to_csv(temp, compression={'method': 'gzip', 'mtime': 0})
        temp.replace(PRICES)
    print(PRICES, d.shape)


if __name__ == '__main__':
    assemble()
