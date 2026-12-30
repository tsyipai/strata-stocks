"""Matched random accounts for Phase 2. Run with python -B -m phase2.randoms."""
from __future__ import annotations

from collections import Counter, defaultdict
from hashlib import sha256
import json
import os
from pathlib import Path
import tempfile

import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent
OUT = BASE / 'random'
ROSTER = BASE / 'inputs.parquet'
N_PATHS = 10_000
SEED = 933827
RATE = 10 / 10_000
GROUPS = {
    **{f'annual{n}': (1, n, False, 1 if n == 10 else 2) for n in (8, 10, 12, 16, 20)},
    'semiannual12': (2, 12, False, 2),
    'quarterly12': (4, 12, False, 2),
    'monthly12': (12, 12, False, 2),
    'hold12': (12, 12, True, 2),
}
WINDOWS = {'2011-25': (0, 15), '2011-15': (0, 5), '2016-20': (5, 10), '2021-25': (10, 15)}


def sha(path):
    with path.open('rb') as f:
        import hashlib
        return hashlib.file_digest(f, 'sha256').hexdigest()


def sources():
    files = [ROSTER, BASE / 'randoms.py', BASE / 'quality/overlay.py', BASE / 'quality/daily.csv',
             BASE.parent / 'frequency/market.py', BASE.parent / 'frequency/protocol.json',
             BASE.parent / 'lab/ledger.py', BASE.parent / 'lab/valuation.py']
    return {str(p.relative_to(BASE.parent)): sha(p) for p in files}


def load():
    manifest = json.loads((OUT / 'manifest.json').read_text())
    if manifest['sources'] != sources():
        raise ValueError('Random controls need regeneration after a source change')
    for name, digest in manifest['files'].items():
        if sha(OUT / name) != digest:
            raise ValueError('Random control artifact mismatch')
    return pd.read_parquet(OUT / 'paths.parquet')


def group_for(spec):
    freq = spec.get('freq', 1)
    mode = 'hold' if spec.get('method') in ('hold', 'reset', 'exit') and freq == 12 else {
        1: 'annual', 2: 'semiannual', 4: 'quarterly', 12: 'monthly'}[freq]
    key = mode + str(spec.get('size', 12))
    if key not in GROUPS:
        raise KeyError(f'No matched group for {key}')
    return key


def percentile(draws, group, window, cagr):
    v = draws.loc[(draws.group == group) & (draws.window == window), 'cagr'].to_numpy()
    if not len(v) or not np.isfinite(cagr):
        raise ValueError('Missing comparison')
    return float(100 * ((v < cagr).sum() + .5 * (v == cagr).sum()) / len(v))


def sample(seed, paths, size, freq, hold, limit, starts, security, ticker, issuer, sector):
    """A partial uniform permutation per review. No price or return data is accessible."""
    np.random.seed(seed)
    n = 15 * freq
    orders = np.full((paths, n, size), -1, np.int32)
    counts = np.empty((paths, 15, 2), np.int16)
    pool = np.empty(np.max(np.diff(starts)), np.int32)
    seen = np.empty(1 + security.max(), np.bool_)
    syms = np.empty(1 + ticker.max(), np.bool_)
    owners = np.zeros(1 + issuer.max(), np.bool_)
    sectors = np.empty(1 + sector.max(), np.int16)
    for p in range(paths):
        a, b = 0, 0
        for k in range(n):
            j = k % freq
            if j == 0:
                seen[:] = False
                syms[:] = False
                a, b = 0, 0
            budget = size if not j else size + (20 - size) * j // (freq - 1)
            sectors[:] = 0
            used = 0
            # Restrict the pool when a cap binds. At all times the remaining
            # admissible queue has the order of a fresh uniform permutation.
            by_security = (hold and j > 0) or a == budget
            by_ticker = b == budget
            left = 0
            for i in range(starts[k], starts[k + 1]):
                if (by_security and not seen[security[i]]) or (by_ticker and not syms[ticker[i]]):
                    continue
                pool[left] = i
                left += 1
            while left and used < size:
                loc = np.random.randint(left)
                i = pool[loc]
                left -= 1
                pool[loc] = pool[left]
                if owners[issuer[i]] or sectors[sector[i]] >= limit:
                    continue
                orders[p, k, used] = i
                used += 1
                owners[issuer[i]] = True
                sectors[sector[i]] += 1
                if not seen[security[i]]:
                    seen[security[i]] = True
                    a += 1
                if not syms[ticker[i]]:
                    syms[ticker[i]] = True
                    b += 1
                if used < size and ((not by_security and a == budget) or (not by_ticker and b == budget)):
                    by_security = by_security or a == budget
                    by_ticker = b == budget
                    stop = left
                    left = 0
                    for t in range(stop):
                        h = pool[t]
                        if (by_security and not seen[security[h]]) or (by_ticker and not syms[ticker[h]]):
                            continue
                        pool[left] = h
                        left += 1
            for c in range(used):
                owners[issuer[orders[p, k, c]]] = False
            assert a <= budget and b <= budget and budget <= 20
            if j == freq - 1:
                counts[p, k // freq, 0] = a
                counts[p, k // freq, 1] = b
    return orders, counts


def account(orders, security, gross, successor, cash, unresolved, rate):
    """Self-financing net trades. Keep the same account across calendar years."""
    paths, n, size = orders.shape
    freq = n // 15
    yearly = np.zeros((paths, 15, 6))
    book = np.zeros(1 + max(security.max(), successor.max()))
    previous = np.empty(size)
    for p in range(paths):
        book[:] = 0.
        value = 10_000.
        inherited = 0.
        for k in range(n):
            y = k // freq
            live = 0
            for c in range(size):
                i = orders[p, k, c]
                if i >= 0 and gross[i] >= 0:
                    previous[live] = book[security[i]]
                    live += 1
            after = value
            for _ in range(20):
                slot = after / size
                volume = inherited + live * slot
                for c in range(live):
                    volume -= 2 * min(slot, previous[c])
                volume = max(0., volume)
                new = value - volume * rate
                if abs(after - new) < 1.e-10:
                    break
                after = new
            assert abs(new - after) < 1.e-7 and new > 0
            slot = new / size
            unallocated = slot * (size - live)
            yearly[p, y, 1] += volume * rate
            yearly[p, y, 2] += volume / value
            yearly[p, y, 3] += unallocated / value / freq
            value = unallocated
            inherited = 0.
            if k:
                for c in range(size):
                    i = orders[p, k - 1, c]
                    if i >= 0 and successor[i] >= 0:
                        book[successor[i]] = 0.
            for c in range(size):
                i = orders[p, k, c]
                if i < 0:
                    continue
                if gross[i] < 0:
                    yearly[p, y, 5] += 1
                    continue
                value += slot * gross[i]
                yearly[p, y, 4] += unresolved[i]
                if successor[i] >= 0:
                    amount = slot * max(0., gross[i] - cash[i])
                    book[successor[i]] += amount
                    inherited += amount
            assert value > 0 and inherited <= value + 1.e-6
            yearly[p, y, 0] = value
    return yearly


def inputs():
    fields = ['date', 'entry', 'ticker', 'security', 'issuer', 'sector']
    panel = pd.read_parquet(ROSTER, columns=fields)
    panel = panel[panel.date >= '2010-12'].sort_values(['date', 'ticker'])
    assert len(panel) == 88090 and panel.date.nunique() == 180
    assert not panel.isna().any().any() and not panel.duplicated(['date', 'security']).any()
    assert not panel.duplicated(['date', 'ticker']).any()
    return [g for _, g in panel.groupby('date')]


def prepare(months, market, freq):
    frames = months[::12 // freq]
    table = pd.concat(frames, ignore_index=True)
    starts = np.r_[0, np.cumsum([len(g) for g in frames])]
    codes = []
    for c in ['security', 'ticker', 'issuer', 'sector']:
        index, labels = pd.factorize(table[c], sort=True)
        codes.append(index.astype(np.int32))
        if c == 'security':
            keys = {s: i for i, s in enumerate(labels)}
    entries = [g.entry.unique().item() for g in frames] + ['2025-12-31']
    assert all(market.calendar[market.calendar.get_loc(g.date.iat[0]) + 1] == entries[k]
               for k, g in enumerate(frames))
    gross = np.full(len(table), -1.)
    successor = np.full(len(table), -1, np.int32)
    cash = np.zeros(len(table))
    unresolved = np.zeros(len(table), np.int32)
    prices = sha256()
    # Precompute all possible valuations independently of the random draws.
    for k in range(len(frames)):
        rows = table.iloc[starts[k]:starts[k + 1]]
        for row in rows.itertuples():
            i = row.Index
            q = market.value(row.ticker, row.security, row.entry, entries[k + 1])
            if q.curve is None:
                continue
            gross[i] = q.curve[-1]
            cash[i] = q.cash
            if q.successor:
                successor[i] = keys.setdefault(q.successor, len(keys))
            unresolved[i] = int(q.unresolved)
        market.value.cache_clear()
    assert np.isfinite(gross).all() and np.isfinite(cash).all()
    for x in (gross, successor, cash, unresolved):
        prices.update(x.tobytes())
    return (starts, *codes), (gross, successor, cash, unresolved), table, entries, prices.hexdigest()


def audit(market, spec, orders, counts, annual, table, entries):
    """Check a complete path by inspecting the schedule and solving fees via bisection."""
    freq, size, hold, limit = spec
    rows = list(table.itertuples())
    book = {}
    value = 10_000.
    for k, basket in enumerate(orders):
        j = k % freq
        if not j:
            seen, symbols = set(), set()
        selected = [rows[i] for i in basket if i >= 0]
        assert all(row.entry == entries[k] for row in selected)
        assert len({row.issuer for row in selected}) == len(selected) <= size
        assert max(Counter(row.sector for row in selected).values(), default=0) <= limit
        ids = {row.security for row in selected}
        if hold and j:
            assert ids <= seen
        seen |= ids
        symbols |= {row.ticker for row in selected}
        budget = size if not j else size + (20 - size) * j // (freq - 1)
        assert max(len(seen), len(symbols)) <= budget
        marks = {r.security: market.value(r.ticker, r.security, r.entry, entries[k + 1]) for r in selected}
        live = {key: m for key, m in marks.items() if m.curve is not None}
        lo, hi = 0., value
        for _ in range(55):
            mid = (lo + hi) / 2
            fee = RATE * sum(abs((mid / size if key in live else 0.) - book.get(key, 0.))
                             for key in live.keys() | book.keys())
            if mid + fee > value:
                hi = mid
            else:
                lo = mid
        slot = lo / size
        value = slot * (size - len(live))
        book = defaultdict(float)
        for m in live.values():
            value += slot * m.curve[-1]
            if m.successor:
                book[m.successor] += slot * (m.curve[-1] - m.cash)
        if j == freq - 1:
            y = k // freq
            np.testing.assert_allclose(value, annual[y, 0], rtol=1.e-11)
            assert tuple(counts[y]) == (len(seen), len(symbols))


def report(group, annual, counts):
    paths = np.arange(len(annual))
    for window, (a, b) in WINDOWS.items():
        opening = annual[:, a - 1, 0] if a else np.full(len(paths), 10_000.)
        closing = annual[:, b - 1, 0]
        block = annual[:, a:b]
        yield pd.DataFrame(dict(
            group=group, path=paths, window=window, opening=opening, closing=closing,
            cagr=(closing / opening) ** (1 / (b - a)) - 1, fees=block[:, :, 1].sum(axis=1),
            turnover=block[:, :, 2].mean(axis=1), cash=block[:, :, 3].mean(axis=1),
            unresolved=block[:, :, 4].sum(axis=1).astype(int), missed=block[:, :, 5].sum(axis=1).astype(int),
            avg_used=counts[:, a:b].max(axis=2).mean(axis=1),
            max_ids=counts[:, a:b, 0].max(axis=1), max_symbols=counts[:, a:b, 1].max(axis=1)))


def summary(draws):
    rows = []
    for (group, window), x in draws.groupby(['group', 'window']):
        assert len(x) == N_PATHS and x.path.is_unique
        assert x.max_ids.max() <= 20 and x.max_symbols.max() <= 20
        rows.append(dict(group=group, window=window, paths=len(x), mean=x.cagr.mean(),
                         **{f'p{q:02}': x.cagr.quantile(q / 100) for q in (5, 25, 50, 75, 95, 99)},
                         turnover=x.turnover.mean(), avg_used=x.avg_used.mean(),
                         max_ids=x.max_ids.max(), max_symbols=x.max_symbols.max(),
                         cash=x.cash.mean(), unresolved=(x.unresolved > 0).mean(), missed=(x.missed > 0).mean()))
    return pd.DataFrame(rows)


def run():
    import numba
    from campaign.bridge import verify
    from frequency.market import Market
    from phase2.quality.overlay import apply

    sample_jit, account_jit = numba.njit(sample), numba.njit(account)
    seal, origin = verify(), sources()
    months, market = inputs(), apply(Market())
    reports = []
    evidence = {}
    previous = 0
    for i, (group, spec) in enumerate(GROUPS.items()):
        freq, size, hold, limit = spec
        if freq != previous:
            print('Pricing', freq, 'reviews per year', flush=True)
            choices, values, table, entries, prices = prepare(months, market, freq)
            previous = freq
        orders, counts = sample_jit(SEED + i, N_PATHS, size, freq, hold, limit, *choices)
        digest = sha256(memoryview(orders)).hexdigest()
        annual = account_jit(orders, choices[1], *values, RATE)
        audit(market, spec, orders[0], counts[0], annual[0], table, entries)
        reports.extend(report(group, annual, counts))
        evidence[group] = dict(spec=spec, seed=SEED + i, orders=digest, marks=prices)
        print(group, N_PATHS, 'paths verified', flush=True)
        del orders
    draws = pd.concat(reports, ignore_index=True)
    assert len(draws) == N_PATHS * len(GROUPS) * len(WINDOWS)
    assert np.isfinite(draws.select_dtypes(include='number')).all().all()
    stats = summary(draws)
    assert seal == verify() and origin == sources()
    OUT.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=OUT) as temp:
        root = Path(temp)
        draws.to_parquet(root / 'paths.parquet', index=False, compression='zstd')
        stats.to_csv(root / 'summary.csv', index=False)
        manifest = dict(sources=origin, paths=N_PATHS, rate=RATE, groups=evidence, windows=WINDOWS,
                        versions=dict(numba=numba.__version__, numpy=np.__version__, pandas=pd.__version__),
                        files={f.name: sha(f) for f in sorted(root.iterdir())})
        (root / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
        for p in sorted(root.iterdir(), key=lambda f: f.name == 'manifest.json'):
            os.replace(p, OUT / p.name)
    pd.testing.assert_frame_equal(load(), draws)
    print(stats[stats.window == '2011-25'].to_string(index=False))


if __name__ == '__main__':
    run()
