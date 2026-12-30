"""Compute a single prospective news snapshot without modifying the training panel."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError

import numpy as np
import pandas as pd

from lab import news


def forward_news(members: pd.DataFrame, cache: Path) -> pd.DataFrame:
    """Return the news.csv.gz columns for one supplied, point-in-time roster.

    Only the requested ZIP and source metadata are cached. The archive must be
    available by both the signal cutoff and the current UTC time. Network failures,
    late data and invalid dates stop the run instead of fabricating zero coverage.
    """
    if members.empty or members.date.nunique(dropna=False) != 1:
        raise ValueError('Expected one nonempty signal date')
    if members[['ticker', 'name']].isna().any().any() or members.ticker.duplicated().any():
        raise ValueError('Expected named securities and unique tickers')
    signal = members.date.iloc[0]
    start = datetime.strptime(signal, '%Y-%m-%d').replace(tzinfo=timezone.utc)
    if signal != start.date().isoformat() or signal < '2014-02-01':
        raise ValueError('Expected YYYY-MM-DD in or after February 2014')
    cutoff = min(start, datetime.now(timezone.utc))
    if 'start_date' in members:
        joined = pd.to_datetime(members.start_date, utc=True)
        if joined.isna().any() or (joined > cutoff).any():
            raise ValueError('Roster includes a member whose effective date is unknown or in the future')

    # No switching to an earlier sample because this month's planned date is still ahead.
    day = news.third_wednesday(start.date())
    if datetime.combine(day, start.time(), tzinfo=timezone.utc) + news.LATENCY >= cutoff:
        raise ValueError('Monthly GDELT sample is not yet eligible')

    cache.mkdir(parents=True, exist_ok=True)
    for offset in (0, 1, 2, 5):
        sample = day - timedelta(days=offset)
        try:
            meta = news.get_archive(cache, sample)
        except HTTPError as exc:
            if exc.code in (404, 410):
                continue
            raise
        if meta['gkg_day'] != sample.isoformat() or meta['url'] != news.GKG_URL.format(sample.strftime('%Y%m%d')):
            raise ValueError('GDELT metadata does not match the requested day')
        published = news.parse_time(meta['modified_utc'])
        eligible = news.parse_time(meta['screen_utc'])
        if published.date() < sample or eligible != published + news.LATENCY:
            raise ValueError('Invalid GDELT timestamp or delay')
        if eligible >= cutoff:
            raise ValueError('Delayed GDELT screen falls after the available cutoff')
        break
    else:
        raise RuntimeError('No GDELT archive for the monthly sample or its fallback dates')

    record = news.parse_archive((cache, meta, members))
    archive = record['archive']
    if archive['clusters'] <= archive['malformed']:
        raise ValueError('GDELT archive contains no valid clusters')
    if record['stats']:
        hits = pd.DataFrame(
            [(meta['gkg_day'], ticker, *values) for ticker, values in record['stats'].items()],
            columns=['gkg_day', 'ticker', 'count', 'tone_sum', 'market_count', 'market_tone_sum'])
        result = news.make_features(members, pd.DataFrame([archive]), hits)
    else:
        # A small roster can legitimately have no match in an otherwise valid archive.
        result = members[['date', 'ticker']].reset_index(drop=True).assign(
            news_date=eligible.date().isoformat(), n_coverage=0., n_log_clusters=0.,
            n_tone=np.nan, n_market_tone=np.nan)
    result.attrs['archive'] = archive
    return result.round(7)
