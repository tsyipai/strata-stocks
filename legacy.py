"""Optional rebuild of archived closes. Run in a scratch directory with 600 MB free."""
from pathlib import Path
import json
import shutil
from urllib.request import Request, urlopen
import zipfile

import pandas as pd

KAGGLE = 'https://www.kaggle.com/api/v1/datasets/download/'
URLS = {
    "arconic": KAGGLE + "jacksoncrow/stock-market-dataset/stocks%2FARNC.csv",
    "wbak": KAGGLE + "nitirajkulkarni/wba-stock-performance",
    "wba2": "https://stockanalysis.com/api/symbol/s/WBA/history?range=Max",
    "qu.zip": KAGGLE + "marketneutral/quandl-wiki-prices-us-equites",
    "ddmodern": "https://query1.finance.yahoo.com/v8/finance/chart/DD?range=20y&interval=1d",
}

def fetch(name):
    p = Path(name)
    if not p.exists():
        request = Request(URLS[name], headers={"User-Agent": "Mozilla/5.0 (compatible; portfolio research app)"})
        with urlopen(request, timeout=180) as stream, p.with_suffix('.part').open('wb') as dst:
            shutil.copyfileobj(stream,dst)
        p.with_suffix('.part').replace(p)
    return p

def save(prices, ticker, end):
    s = prices.sort_index().loc["2008-01-01":end].rename(ticker)
    assert not s.index.has_duplicates and (s > 0).all()
    s.to_csv(ticker + ".csv", index_label="date", float_format="%.8f")
    print(ticker, len(s), s.index.min(), s.index.max(), s.pct_change().abs().max())

# Alcoa (old AA), parent of Arconic and later Howmet.
aa = pd.read_csv(fetch('arconic'), compression='infer' if not zipfile.is_zipfile(fetch('arconic')) else 'zip', index_col=0)
save(aa['Adj Close'], "HWM", "2014-12-31")

# Walgreens. Chain through the last complete day in the Kaggle archive to avoid its partial session.
early = pd.read_csv(fetch('wbak'), compression='zip', index_col=0).adjclose
late = pd.DataFrame(json.loads(fetch('wba2').read_text())['data']).set_index('t').sort_index().a
anchor = '2024-06-20'
before = early.loc[:anchor] * (late[anchor] / early[anchor])
save(pd.concat([before, late.loc[late.index > anchor]]), "WBA", "2025-08-27")

# The DuPont predecessor. Modern Yahoo DD pre-merger follows Dow Chemical.
# Source for the merger ratio:
# https://s2.q4cdn.com/784171052/files/doc_downloads/1/Letter-to-Shareholders-final-9-13-17.pdf
import io
with zipfile.ZipFile(fetch('qu.zip')) as z, z.open('WIKI_PRICES.csv') as stream:
    buf = io.BytesIO()
    buf.write(next(stream))
    for record in stream:
        if record.startswith((b'DD,',b'DWDP,')):
            buf.write(record)
        elif record[:1] > b'D':  # the archive is sorted by ticker
            break
    buf.seek(0)
    wiki = pd.read_csv(buf, index_col='date')
old = wiki[wiki.ticker.eq("DD")].adj_close
assert old.index.max() == "2017-08-31" and old.iloc[-1] == 83.93
first = wiki[wiki.ticker.eq("DWDP")].loc["2017-09-01", "close"]
assert first == 67.18
# Yahoo's post-merger adjustment accounts for dividends, missing from WIKI DWDP.
result = json.loads(fetch('ddmodern').read_text())['chart']['result'][0]
dates = pd.to_datetime(result['timestamp'],unit='s').strftime('%Y-%m-%d')
new = pd.Series(result['indicators']['adjclose'][0]['adjclose'], index=dates).loc["2017-09-01":]
assert new.index[0] == "2017-09-01"
save(pd.concat([old, new * (1.282 * first / new.iloc[0])]), "DD_OLD", "2018-12-31")
