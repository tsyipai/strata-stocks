"""Collect original 13F long-share holdings from the four reporting managers."""
from .fetch import CACHE, holding, require, filings, MANAGERS, digest
from datetime import datetime, timezone
from xml.etree import ElementTree as tree
import pandas as pd

def readxml(body):
    x = tree.fromstring(body)
    require(x.tag.rsplit('}', 1)[-1] == 'informationTable', 'Not an information table')
    result = {}
    total = n = 0
    for h in x:
        tags = {k.tag.rsplit('}', 1)[-1]: k for k in h}
        if 'putCall' in tags:
            continue
        pieces = {p.tag.rsplit('}', 1)[-1]: p.text for p in tags['shrsOrPrnAmt']}
        if pieces['sshPrnamtType'].strip().upper() != 'SH':
            continue
        name = tags['nameOfIssuer'].text.strip().upper()
        klass = tags['titleOfClass'].text.strip().upper()
        key = tags['cusip'].text.strip().upper()
        value = int(tags['value'].text.strip())
        shares = int(pieces['sshPrnamt'])
        require(value >= 0 and shares >= 0, (key, value, shares))
        if not value or not shares:
            continue
        rec = result.setdefault(key, [name, klass, 0, 0])
        rec[2] += value
        rec[3] += shares
        total += value
        n += 1
    require(total > 0 and len(result) > 20, 'No positions')
    return (result, total, n)

def day(r):
    return max(r['filed'], datetime.fromisoformat(r['accepted']).astimezone(timezone.utc).date().isoformat())

def parse(r, inventory):
    body = holding(r, inventory, True)
    holdings, total, n = readxml(body)
    d = pd.DataFrame([(r['manager'], r['report'], r['accession'], k, *v, n) for k, v in holdings.items()], columns=['manager', 'report', 'accession', 'cusip', 'name', 'class', 'value', 'shares', 'lines'])
    d['source'] = digest(body)
    return d

def extract():
    inventory = []
    rows = [r for name in MANAGERS for r in filings(name, inventory, True) if r['report'] >= '2013-06-30']
    require(len(rows) == 200, 'incomplete filings')
    data = [parse(r, inventory) for r in rows]
    d = pd.concat(data, ignore_index=True)
    print(d.groupby('manager').report.nunique())
    d.to_parquet(CACHE / 'parsed.parquet', index=False)
    pd.DataFrame(rows).to_csv(CACHE / 'manager.csv', index=False)
    pd.DataFrame(inventory).to_csv(CACHE / 'sources.csv', index=False)
if __name__ == '__main__':
    extract()
