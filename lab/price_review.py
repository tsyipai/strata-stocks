"""Apply a reversible, point-checked price review. See PRICE_REVIEW.md."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd

DATA = Path(__file__).resolve().parent / 'data'
EDITS = DATA / 'price_edits.parquet'
BRIDGE = 'AES AVB CMA EA HOLX IPG JNPR K MKTX QRVO SEE TECH'.split()
DISPUTED = {
    'DHR': ['2016-07-05'], 'XRX': ['2017-01-03'], 'VTR': ['2015-08-18'],
    'EXPE': ['2011-12-21', '2011-12-22'],
}


def reviewed_prices(px):
    """Apply the supplied edits offline, rejecting missing keys or changed originals."""
    edits = pd.read_parquet(EDITS)
    if not px.index.is_unique or not px.columns.is_unique or edits.duplicated(['date', 'ticker']).any():
        raise ValueError('Duplicate quote or edit keys')
    if edits.empty or edits[['date', 'ticker', 'source', 'reason']].isna().any().any():
        raise ValueError('Incomplete edit ledger')
    prices = edits.new.dropna()
    if not np.isfinite(prices).all() or (prices <= 0).any():
        raise ValueError('Invalid reviewed price')
    out = px.copy()
    for ticker, changes in edits.groupby('ticker'):
        if ticker not in px or not changes.date.isin(px.index).all():
            raise ValueError(f'Missing original quote keys for {ticker}')
        before = px.loc[changes.date, ticker].to_numpy()
        original = changes.old.to_numpy()
        same = (before == original) | (np.isnan(before) & np.isnan(original))
        if not same.all():
            day = changes.loc[~same, 'date'].iloc[0]
            raise ValueError(f'Original quote mismatch for {ticker} on {day}')
        out.loc[changes.date, ticker] = changes.new.to_numpy()
    return out


def _checked_source(path, digest):
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f'Source snapshot changed: {path}')
    return path


def _anchor(old, extra, day, side):
    """Use the exact overlap price ratio only after checking nearby daily returns."""
    sample = extra.loc[:day].tail(91) if side == 'left' else extra.loc[day:].head(91)
    original = old.reindex(sample.index)
    a, b = original.pct_change(fill_method=None), sample.pct_change(fill_method=None)
    if (len(sample) != 91 or original.isna().any() or not a.corr(b) > .999
            or not (a - b).abs().max() < .005):
        raise ValueError(f'Unverified {side} overlap for {old.name} at {day}')
    return old.at[day] / extra.at[day]


def _bridge(old, extra):
    left = '2020-04-01'
    tail = old.loc['2020-04-02':].first_valid_index()
    right = min(tail, extra.index[-1])
    gap = old.loc[left:right]
    raw = extra.reindex(gap.index)
    if (raw.isna().any() or (raw <= 0).any() or gap.iloc[1:-1].notna().any()
            or raw.pct_change().abs().max() > .21):
        raise ValueError(f'Invalid historical bridge for {old.name}')
    pre = _anchor(old, extra, left, 'left')
    result = old.copy()
    # Preserve the current tail's scale. The constant rescaling of the old block
    # leaves every return within that block unchanged.
    if right == tail:
        post = _anchor(old, extra, right, 'right')
        result.loc[:left] *= post / pre
        result.loc[raw.index[1:-1]] = raw.iloc[1:-1] * post
    else:
        # The later series does not overlap. Preserve the remaining gap.
        result.loc[raw.index[1:]] = raw.iloc[1:] * pre
    if not np.allclose(result.loc[left:right].pct_change().iloc[1:],
                       raw.pct_change().iloc[1:], rtol=0, atol=1e-12):
        raise ValueError('Return discontinuity at a bridge endpoint')
    return result


def create_edits(cache):
    """Regenerate the bundled patch only from the audited, pinned input files."""
    original = _checked_source(DATA/'quotes.parquet',
        '68747d29398d353ddcd42d56d3d2b6f51fc080cf90139654c7149ebdfa7ff4c9')
    px = pd.read_parquet(original)
    identities = pd.read_csv(DATA/'fund_ids.csv', dtype={'cik': str})
    for ticker, expected in {
        'GCI': {'39899'}, 'TGNA': {'39899'}, 'ERTS': {'712515'}, 'EA': {'712515'},
        'JCI': {'53669', '833444'}, 'SNDK': {'1000180', '2023554'},
    }.items():
        if set(identities.loc[identities.ticker == ticker, 'cik']) != expected:
            raise ValueError(f'Review changed issuer mappings for {ticker}')
    changes = []

    def record(ticker, new, reason, source):
        old = px.loc[new.index, ticker]
        changed = ~(old.eq(new) | (old.isna() & new.isna()))
        changes.append(pd.DataFrame({'date': new.index[changed], 'ticker': ticker,
                        'old': old[changed].to_numpy(), 'new': new[changed].to_numpy(),
                        'reason': reason, 'source': source}))

    for ticker, dates in DISPUTED.items():
        record(ticker, pd.Series(np.nan, index=dates), 'Disputed corporate action',
               'Yahoo and WIKI return comparison')
    record('JCI', px.JCI.where(px.index >= '2016-09-06'), 'Unverified predecessor before Tyco merger',
           'Yahoo JCI and membership intervals')
    record('LSI', pd.Series(np.nan, index=px.index), 'Ambiguous reused security symbol',
           'WIKI LSI and membership intervals')

    # Preserve the original Gannett price scale through the close before separation.
    anchor = '2015-06-26'
    pre = px.loc['2009-12-30':anchor, ['GCI', 'TGNA']].pct_change(fill_method=None)
    if not pre.GCI.corr(pre.TGNA) > .998:
        raise ValueError('GCI predecessor mismatch')
    tgna = px.TGNA.loc['2015-06-29':px.GCI.last_valid_index()]
    record('GCI', tgna * (px.at[anchor, 'GCI'] / px.at[anchor, 'TGNA']),
           'Continue former Gannett through TEGNA', 'TGNA adjusted returns in original quotes')
    # ERTS switched to EA in December 2011. Keep enough history for every member
    # lookback and its final one-year label.
    record('ERTS', px.EA.loc[:'2012-12-31'], 'Electronic Arts symbol change',
           'EA adjusted history in original quotes')

    larxel = _checked_source(cache/'sp315.zip',
        'cde651eb5623fb02ded5d0fdf5de297bb58e3a4f5335f5b9970e480802f06319')
    with ZipFile(larxel) as z, z.open('sp500_stocks.csv') as fp:
        stocks = pd.read_csv(fp, usecols=['Date', 'Symbol', 'Adj Close']).dropna()
    for ticker in BRIDGE:
        extra = stocks.loc[stocks.Symbol == ticker].set_index('Date')['Adj Close'].sort_index()
        if not extra.index.is_unique:
            raise ValueError(f'Duplicate dates for {ticker}')
        revised = _bridge(px[ticker], extra)
        record(ticker, revised.loc[:'2020-04-01'], 'Align early block to later adjusted basis',
               'Larxel S&P 500 v315 and original overlap')
        record(ticker, revised.loc['2020-04-02':], 'Recover interior quote gap',
               'Larxel S&P 500 v315 adjusted closes')

    sndk = _checked_source(cache/'yahoo/SNDK.json',
        '40dfdb8ed3d2ddb41eacaae30fe91f6deae731d1b621b46269520338f5e89b08')
    data = json.loads(sndk.read_bytes())['chart']['result'][0]
    dates = pd.to_datetime(data['timestamp'], unit='s', utc=True).tz_convert('America/New_York')
    series = pd.Series(data['indicators']['adjclose'][0]['adjclose'], index=dates.strftime('%Y-%m-%d'))
    modern = px.SNDK.loc['2025-02-24':]
    shared = modern.dropna()
    if (data['meta']['longName'] != 'Sandisk Corporation' or len(shared) < 200
            or not shared.equals(series.reindex(shared.index)) or series.reindex(modern.index).isna().any()):
        raise ValueError('Unverified Sandisk history')
    record('SNDK', series.reindex(modern.index), 'Regular trading after 2025 separation',
           'Yahoo SNDK adjusted closes')

    edits = pd.concat(changes, ignore_index=True).sort_values(['ticker', 'date'])
    if edits.duplicated(['date', 'ticker']).any():
        raise ValueError('Duplicate edits')
    return edits


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cache', type=Path)
    generated = create_edits(parser.parse_args().cache)
    generated.to_parquet(EDITS, index=False, compression='zstd')
    print(generated.groupby(['ticker', 'reason']).size())
