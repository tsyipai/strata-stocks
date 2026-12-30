"""Point-in-time ETF total-return paths, restricted to the Phase 3 study dates."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import gzip

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent/'etf'
SYMBOLS = ('BIL','SHY','IEF','TLT','GLD')
OBS = 'dfe921b58da0bbb0ed41d04a792fbf07b2270200207e13bf8129a97bc37ffb46'
CALENDAR = 'de8e7b7148e774ce9e09cd2ef4a2d3d37e05503d6b2b3a446f7f7b1faf0b040f'


def observations():
    raw = gzip.decompress((HERE/'observations.csv.gz').read_bytes())
    if sha256(raw).hexdigest() != OBS:
        raise ValueError('Defensive ETF observations differ from the validated archive')
    o = pd.read_csv(BytesIO(raw), float_precision='round_trip')
    if len(o)!=4024*len(SYMBOLS) or set(o.ticker)!=set(SYMBOLS) or o.duplicated(['ticker','date']).any():
        raise ValueError('Invalid ETF symbol or session coverage')
    if not (np.isfinite(o.select_dtypes('number')).all().all()
            and o[['close','adjusted','volume']].gt(0).all().all() and o.distribution.ge(0).all()):
        raise ValueError('Invalid ETF close, volume or distribution')
    return o


def chain(close, distribution):
    """Apply the vendor's ex-date adjustment in forward order. Prices already reflect splits."""
    previous = close.shift(1) - distribution
    if previous.iloc[1:].le(0).any().any():
        raise ValueError('ETF distribution cannot exceed prior price')
    gross = close / previous
    gross.iloc[0] = 1.
    return gross.cumprod(skipna=False) * close.iloc[0]


def load():
    """2010-01 through 2025-12 on the exact trading dates, no filling or extrapolation."""
    o = observations()
    def wide(field):
        return o.pivot(index='date',columns='ticker',values=field).loc[:,list(SYMBOLS)].rename_axis(columns=None)
    close = wide('close')
    if sha256('\n'.join(close.index).encode()).hexdigest() != CALENDAR:
        raise ValueError('ETF session drift')
    paths = chain(close, wide('distribution'))
    if not np.isfinite(paths).all().all() or paths.le(0).any().any():
        raise ValueError('ETF history incomplete')
    return paths

