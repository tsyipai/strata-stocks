"""Retrieve unrounded daily adjusted closes for local, personal research."""
import argparse
import json
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
from pathlib import Path

import pandas as pd

BASE = Path(__file__).resolve().parent
DATA = BASE / 'data'
ETFS = {'XLB':'Materials', 'XLE':'Energy', 'XLF':'Financials', 'XLI':'Industrials',
        'XLK':'Information Technology', 'XLP':'Consumer Staples', 'XLU':'Utilities',
        'XLV':'Health Care', 'XLY':'Consumer Discretionary'}
CONTROLS = ['SPY','QQQ']
PRICES = DATA / 'adjusted.csv.gz'


def rosters(directory=DATA):
    """Load recorded prospective universes alongside the historical snapshots."""
    frames = [pd.read_csv(directory/'dow.csv')]
    for f in sorted(directory.glob('paper-*.json')):
        record = json.loads(f.read_text())
        roster = pd.DataFrame(record['universe'])
        if len(roster)!=30 or not roster.year.eq(record['year']-1).all():
            raise ValueError(f'Invalid roster for {f}')
        frames.append(roster)
    result = pd.concat(frames,ignore_index=True)
    if result.duplicated(['year','ticker']).any():
        raise ValueError('Repeated Dow member for the same December')
    return result


def get_series(ticker):
    """Use the supplied provider's adjusted closes, without forward filling gaps."""
    for tries in range(3):
        try:
            base = 'https://query1.finance.yahoo.com/v8/finance/chart/'
            url = base + ticker + '?range=20y&interval=1d'
            req = urllib.request.Request(url, headers={'User-Agent':'Mozilla/5.0 (compatible; portfolio research app)'})
            with urllib.request.urlopen(req, timeout=45) as response:
                data = json.load(response)['chart']['result'][0]
            meta = data['meta']
            if meta['symbol'] != ticker or meta['currency'] != 'USD' or meta['dataGranularity'] != '1d':
                raise ValueError('Unexpected metadata')
            dates = pd.to_datetime(data['timestamp'],unit='s',utc=True).tz_convert('America/New_York').tz_localize(None).normalize()
            s = pd.Series(data['indicators']['adjclose'][0]['adjclose'], index=dates,name=ticker).dropna().sort_index()
            if len(s) < 250 or s.index.has_duplicates or (s <= 0).any():
                raise ValueError('Invalid series')
            print(f'{ticker:6} {s.index[0].date()} – {s.index[-1].date()}  {len(s)}', flush=True)
            return s
        except Exception as exc:
            print(ticker,exc,flush=True)
            if tries == 2 or getattr(exc,'code',None) in (404,429):
                return None
            time.sleep(2**tries)


def last_completed_date():
    now = datetime.now(ZoneInfo('America/New_York'))
    # Leave time for the provider to finalize the adjusted close.
    return (now if now.hour>=18 else now-timedelta(days=1)).date()


def extend(old, new):
    """Chain fresh returns to the last verified close. Preserve all earlier rows."""
    anchor = old.index[-1]
    if anchor not in new.index or new.index[-1]<anchor:
        raise ValueError('Provider missing the verified anchor date')
    additional = new.columns.difference(old.columns)
    shared = old.columns.intersection(new.columns)
    valid = [t for t in shared if pd.notna(old.at[anchor,t]) and pd.notna(new.at[anchor,t])]
    if 'SPY' not in valid:
        raise ValueError('No SPY anchor')
    joined = old.join(new[additional],how='left')
    after = new.loc[new.index>anchor, [*additional,*valid]].copy()
    after[valid] *= old.loc[anchor,valid]/new.loc[anchor,valid]
    return pd.concat([joined,after]).sort_index(axis=1)


def download(symbols, dest, asof):
    with ThreadPoolExecutor(max_workers=3) as pool:
        series = list(pool.map(get_series,sorted(symbols)))
    failed = [t for t,s in zip(sorted(symbols),series) if s is None]
    if failed:
        raise ValueError(f'Unavailable: {failed}')
    d = pd.concat([s for s in series if s is not None],axis=1).sort_index().loc['2008':asof]
    if PRICES.exists():
        old = pd.read_csv(PRICES, index_col='date', parse_dates=True)
        d = extend(old, d)
    d.index.name = 'date'
    d.to_csv(dest,compression={'method':'gzip','mtime':0})
    print(dest,d.shape)

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--asof', default=last_completed_date(),type=date.fromisoformat)
    ap.add_argument('--out', default=DATA/'candidate.csv.gz',type=Path)
    ap.add_argument('symbols',nargs='*')
    args=ap.parse_args()
    if args.asof>last_completed_date():
        ap.error('Wait for a completed session')
    if args.out.resolve() == PRICES.resolve():
        ap.error('Use a candidate path; verify coverage before promoting the data.')
    if not args.symbols:
        args.symbols = list(set(rosters().ticker)-{'DD_OLD','WBA','HWM'})
        pending = DATA / 'next_roster.csv'
        if pending.exists():
            args.symbols += pd.read_csv(pending).ticker.to_list()
    download(set(args.symbols).union(ETFS,CONTROLS),args.out,args.asof.isoformat())
