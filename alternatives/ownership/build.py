"""Derive the monthly research panel. Pass --prepare to compact the raw extraction."""
from .fetch import HERE, CACHE, ROOT, digest, require, MANAGERS
from .extract import day
import sys, json, shutil
import pandas as pd
BASE = ROOT / 'phase2/inputs.parquet'
FEATURES = ['own_active', 'own_change', 'own_breadth']
LAG = 3
MAX_AGE = 155

def prepare():
    p = pd.read_parquet(CACHE / 'parsed.parquet')
    m = pd.read_csv(CACHE / 'manager.csv')
    m['public'] = [day(r) for r in m.to_dict('records')]
    m = m.join(p.groupby('accession').agg(total=('value', 'sum'), positions=('value', 'size'), lines=('lines', 'first'), sha256=('source', 'first')), on='accession')
    require(m.total.notna().all(), 'missing filing')
    m.to_csv(HERE / 'filings.csv', index=False)
    ids = {k: digest(k.encode())[:24] for k in p.cusip.unique()}
    require(len(set(ids.values())) == len(ids), 'digest collision')
    p['stock'] = p.cusip.map(ids)
    p = p.loc[p.stock.isin(pd.read_csv(HERE / 'links.csv').stock), ['stock', 'accession', 'name', 'class', 'value', 'shares']]
    p.to_parquet(HERE / 'positions.parquet', index=False)
    shutil.copyfile(CACHE / 'sources.csv', HERE / 'sources.csv')

def timeline(m):
    require(len(m) == 200 and (not m.duplicated(['manager', 'report']).any()), 'incomplete archive')
    require(set(m.manager) == set(MANAGERS) and (m.groupby('report').size() == 4).all(), 'manager coverage')
    q = m.groupby('report').public.max().reset_index()
    require(q.report.tolist() == pd.period_range('2013Q2', '2025Q3', freq='Q').asfreq('D').astype(str).tolist(), 'quarter mismatch')
    q['available'] = pd.to_datetime(q.public) + pd.Timedelta(days=LAG)
    require(q.available.is_monotonic_increasing, 'timing')
    return q

def quarterly(m, p, l):
    breadth = m.pivot(index='report', columns='manager', values='positions').sort_index()
    suspect = (breadth < 0.75 * breadth.shift()).any(axis=1)
    d = p.merge(m, on='accession', validate='many_to_one')
    require(len(d) == len(p) and d.value.gt(0).all() and d.value.le(d.total).all(), 'holdings mismatch')
    d = d.loc[~d.report.isin(suspect.index[suspect])].copy()
    d['w'] = d.value / d.total
    u = d.pivot(index=['report', 'stock'], columns='manager', values='w').fillna(0.0)
    u = u[u.Vanguard > 0].copy()
    active = u[['Dodge', 'FMR', 'Primecap']]
    u['own_active'] = active.mean(axis=1) - u.Vanguard
    u['own_breadth'] = active.gt(0).mean(axis=1)
    t = u.reset_index().merge(l[['security', 'stock']], on='stock')
    t = t[~t.duplicated(['report', 'security'], keep=False)].sort_values('report').copy()
    by = t.groupby(['security', 'stock'])
    consecutive = pd.to_datetime(t.report).sub(pd.to_datetime(by.report.shift())).dt.days.between(89, 92)
    t['own_change'] = by.own_active.diff().where(consecutive)
    return t[['report', 'security', 'stock', *FEATURES]]

def align(f, q, t):
    days = pd.DataFrame({'signal': pd.to_datetime(f.date.unique())}).sort_values('signal')
    dates = pd.merge_asof(days, q, left_on='signal', right_on='available')
    dates['date'] = dates.signal.dt.strftime('%Y-%m-%d')
    x = f.merge(dates, on='date', how='left', validate='many_to_one').merge(t, on=['report', 'security'], how='left', validate='many_to_one')
    valid = x.stock.notna() & (x.signal - pd.to_datetime(x.report)).dt.days.between(0, MAX_AGE) & (pd.to_datetime(x.start_date) <= pd.to_datetime(x.report)) & ~x.duplicated(['date', 'stock'], keep=False)
    x.loc[~valid, [*FEATURES, 'public', 'report']] = None
    return x[['date', 'ticker', 'report', 'public', *FEATURES]].rename(columns={'report': 'own_report', 'public': 'own_asof'})

def build():
    m = pd.read_csv(HERE / 'filings.csv')
    q = timeline(m)
    t = quarterly(m, pd.read_parquet(HERE / 'positions.parquet'), pd.read_csv(HERE / 'links.csv'))
    f = pd.read_parquet(BASE, columns=['date', 'ticker', 'security', 'start_date'])
    f = f[f.date >= '2010-12'].reset_index(drop=True)
    return align(f, q, t)

def main():
    if '--prepare' in sys.argv:
        prepare()
    a = build()
    require(len(a) == 88090 and (not a.duplicated(['date', 'ticker']).any()), 'unexpected panel')
    a.to_parquet(HERE / 'panel.parquet', index=False)
    b = a.groupby('date').agg(rows=('ticker', 'size'), reported=('own_active', 'count'), delta=('own_change', 'count'), report=('own_report', 'first'), public=('own_asof', 'first'))
    b.to_csv(HERE / 'coverage.csv')
    paths = [BASE] + [HERE / i for i in ['sources.csv', 'filings.csv', 'links.csv', 'positions.parquet', 'panel.parquet', 'coverage.csv']]
    meta = {'rows': len(a), 'coverage': a[FEATURES].count().to_dict(), 'lag_days': LAG, 'max_report_age_days': MAX_AGE, 'sha256': {str(i.relative_to(ROOT)): digest(i.read_bytes()) for i in paths}}
    (HERE / 'manifest.json').write_text(json.dumps(meta, indent=2) + '\n')
    print(a.count(), b[b.report.notna()].head(), b.tail())
if __name__ == '__main__':
    main()
