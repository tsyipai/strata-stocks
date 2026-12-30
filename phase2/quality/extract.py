"""Reproduce compact, date-bounded extracts from the pinned public archives."""
import csv
import gzip
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
from zipfile import ZipFile

HERE = Path(__file__).parent
TICKERS = ('AVB', 'HES', 'MRO', 'PXD', 'TECH', 'WRK')
ARCHIVE = 'a53b971216126d76918553fbee637cf26e6e2978c3f960d7c0f92b03771071bf'


def extract(archive, yahoo, ftr, swn):
    assert hashlib.sha256(archive.read_bytes()).hexdigest() == ARCHIVE
    rows = []
    with ZipFile(archive).open('sp500_stocks.csv') as stream:
        for line in stream:
            day, ticker, adj, raw, _, _, _, volume = line.decode().rstrip().split(',')
            if ticker in TICKERS and '2022-12-30' <= day <= '2023-12-29':
                rows.append((day, ticker, adj, raw, volume))
    for ticker, source, sha in [
        ("FTR", ftr, "ac8eeb67891c0ce65fdadb4b80ceca2f759e3753896e7e7c6b90593d20df7761"),
        ("SWN", swn, "60fc636061e2f1f64d46bfcea927c75ef57b329407df2c693affe29e3770081e"),
    ]:
        assert hashlib.sha256(gzip.decompress(source.read_bytes())).hexdigest() == sha
        for record in csv.DictReader(gzip.decompress(source.read_bytes()).decode().splitlines()):
            if '2017-04-25' <= record['Date'] <= '2017-12-29':
                rows.append((record['Date'], ticker, record['Adj Close'], record['Close'], record['Volume']))
    assert hashlib.sha256(gzip.decompress(yahoo.read_bytes())).hexdigest() == "6981bcb03694ae45f5e3f4eb335e170a38eb80e6c0f4de7ba519832066415f6e"
    result, = json.loads(gzip.decompress(yahoo.read_bytes()))['chart']['result']
    meta = result['meta']
    assert (meta['symbol'], meta['currency'], meta['exchangeName']) == ('ENB', 'USD', 'NYQ')
    quote, = result['indicators']['quote']
    adjusted, = result['indicators']['adjclose']
    for ts, adj, raw, vol in zip(result['timestamp'], adjusted['adjclose'], quote['close'],
                                 quote['volume'], strict=True):
        day = datetime.fromtimestamp(ts, timezone.utc).date().isoformat()
        if '2017-02-27' <= day <= '2017-12-29':
            rows.append((day, 'ENB', adj, raw, vol))
    with open(HERE/'daily.csv', 'w') as file:
        writer = csv.writer(file, lineterminator='\n')
        writer.writerow(['date', 'ticker', 'adjusted', 'close', 'volume'])
        writer.writerows(sorted(rows))


if __name__ == '__main__':
    extract(*map(Path, sys.argv[1:]))
