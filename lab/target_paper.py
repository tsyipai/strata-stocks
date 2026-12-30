"""Prospective 2027 paper portfolio. No broker, retrospective mode or clock flags."""
import argparse
from datetime import datetime, timedelta, timezone
import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import sys
import tempfile

import numpy as np
import pandas as pd

from lab import forward
from lab.prepare_paper import OBSERVED, SIGNAL, ENTRY, roster

LAB = Path(__file__).resolve().parent
BASE = LAB.parent
DEST = LAB / 'results' / 'targets' / 'paper'
MODEL = DEST.parent / 'model-2027.joblib'
INPUT = forward.INPUT
NY = forward.NY
FREEZE_BY = datetime(2026, 12, 30, 16, 0, tzinfo=NY)
ELSEWHERE = [LAB / 'paper/2027.json', BASE / 'data/paper-2027.json']
RULES = dict(year=2027, signal=SIGNAL, entry=ENTRY, observed=OBSERVED,
             count=12, max_sector=2, max_issuer=1, weight='equal', bps=10, capital=10000)
FIELDS = ['ticker', 'sector', 'issuer_id', 'security_id', 'beat_prob', 'upside',
          'downside', 'score', 'selected_rank']


def now():
    return datetime.now(timezone.utc)


def digest(path):
    with path.open('rb') as src:
        return hashlib.file_digest(src, 'sha256').hexdigest()


def checksum(body):
    raw = json.dumps(body, sort_keys=True, allow_nan=False, separators=(',', ':')).encode()
    return hashlib.sha256(raw).hexdigest()


def save(path, body):
    """Expose only a complete file, with exclusive creation even on concurrent runs."""
    body = dict(body, sha256=checksum(body))
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w', dir=path.parent, delete=False) as file:
        tmp = Path(file.name)
        try:
            json.dump(body, file, indent=2, allow_nan=False)
            file.flush()
            os.fsync(file.fileno())
            tmp.chmod(0o444)
            os.link(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)
    return body


def read(path):
    item = json.loads(path.read_text())
    actual = item.pop('sha256')
    if checksum(item) != actual:
        raise ValueError(f'Invalid checksum for {path}')
    return dict(item, sha256=actual)


def pinned():
    rules = json.loads((LAB/'target_protocol.json').read_text())
    expected = {'paper_year': 2027, 'horizon_months': 12, 'size': 12,
                'max_per_industry': 2, 'max_per_issuer': 1, 'trade_cost_bps': 10}
    if any(rules[k] != v for k,v in expected.items()) or MODEL.stat().st_size == 0:
        raise ValueError('Invalid paper protocol or empty model')
    scripts = ('targets target_data target_paper identity forward prepare_paper forward_news '
               'replay learn collect quotes features fundamentals news vintages '
               'universe walk price_review realized').split()
    files = [LAB / (s + '.py') for s in scripts]
    files += list(LAB.glob('exit_review.py'))
    files += [f for f in (LAB/'data').glob('exit*') if f.is_file()]
    files += [MODEL.parent/'manifest.json', MODEL, BASE/'paper.py', BASE/'strategy.py', BASE/'prices.py', LAB/'target_protocol.json',
              LAB/'walk_protocol.json', LAB/'__init__.py']
    sources = ('quotes.parquet members.csv fundamentals.csv.gz news.csv.gz vintages.csv '
               'intervals.csv current.csv fund_ids.csv price_edits.parquet '
               'acquisitions.csv acquisition_prices.csv news_archives.csv history.csv fund_accessions.jsonl.gz').split()
    files += [LAB / 'data' / f for f in sources]
    identities = [f for f in (LAB/'data').glob('identity*') if f.is_file()]
    if not identities:
        raise ValueError('Missing identity inputs')
    files += identities
    files += [INPUT/f for f in ['roster.csv','source.json','financials.csv','news.csv','macro.csv']]
    return {str(f.relative_to(BASE)): digest(f) for f in sorted(files)}


def runtime():
    packages = ['numpy','pandas','pyarrow','scipy','scikit-learn','joblib','lightgbm','xgboost','threadpoolctl']
    versions = {}
    for package in packages:
        try:
            versions[package] = version(package)
        except ModuleNotFoundError:
            if package != 'xgboost':
                raise
            versions['xgboost-cpu'] = version('xgboost-cpu')
    return dict(python=sys.version.split()[0], packages=versions)


def sources():
    """Check the frozen, non-price observations separately from live close data."""
    source = json.loads((INPUT/'source.json').read_text())
    archive = source['news']
    published = datetime.fromisoformat(archive['modified_utc'])
    screen = datetime.fromisoformat(archive['screen_utc'])
    if (source['observed'] != OBSERVED or screen != published + timedelta(hours=48)
            or screen.date().isoformat() >= OBSERVED
            or published.date().isoformat() < archive['gkg_day']):
        raise ValueError('Invalid news provenance')
    frames = [pd.read_csv(INPUT/(f+'.csv')) for f in ('roster','financials','news','macro')]
    universe, fin, news, macro = frames
    if not all(set(f.date) == {OBSERVED} for f in frames):
        raise ValueError('Non-price snapshot date mismatch')
    if not universe.equals(roster().reset_index(drop=True)):
        raise ValueError('Unverified security roster')
    for frame in (fin, news):
        if frame.ticker.duplicated().any() or set(frame.ticker) != set(universe.ticker):
            raise ValueError('Incomplete company snapshot')
    if set(news.news_date) != {screen.date().isoformat()}:
        raise ValueError('News screen mismatch')
    if len(macro) != 1 or not all(macro[k+'_screen'].iloc[0] < OBSERVED
                                for k in ['cpi','payroll','production','unemployment']):
        raise ValueError('Late macro input')
    known = fin.filing_date.notna()
    if (fin.loc[~known].filter(regex='^[fv]_').notna().any().any()
            or fin.loc[known, 'accession'].isna().any()
            or (fin.loc[known, 'filing_date'] > '2026-12-25').any()
            or (fin.period_end > fin.filing_date).any() or (fin.float_date > fin.filing_date).any()):
        raise ValueError('Undated or late filing')
    return universe.ticker.tolist()


def seal_time(stamp):
    if stamp.tzinfo is None or not (datetime.fromisoformat(OBSERVED).replace(tzinfo=NY) <= stamp < FREEZE_BY):
        raise ValueError('Seal after the input snapshot and before the December 30 signal close')


def seal():
    seal_time(now())
    unused()
    sources()
    files = pinned()
    stamp = now()
    seal_time(stamp)
    return save(DEST/'manifest.json', dict(**RULES, sealed=stamp.isoformat(), files=files, runtime=runtime()))


def manifest():
    frozen = read(DEST/'manifest.json')
    stamp = datetime.fromisoformat(frozen['sealed'])
    seal_time(stamp)
    if stamp > now() or any(frozen[k] != v for k,v in RULES.items()):
        raise ValueError('Invalid seal timestamp or terms')
    if frozen['files'] != pinned() or frozen['runtime'] != runtime():
        raise ValueError('Model, inputs, source or runtime changed after sealing')
    return frozen


def forecast(panel):
    from lab.targets import paper_predictions
    return paper_predictions(panel)


def selections(predictions):
    if predictions.ticker.duplicated().any():
        raise ValueError('Duplicate candidate')
    chosen = predictions.loc[predictions.selected_rank.notna(), FIELDS].sort_values('selected_rank').copy()
    if (chosen.selected_rank.tolist() != list(range(1,13)) or chosen.isna().any().any()
            or chosen.issuer_id.duplicated().any() or chosen.security_id.duplicated().any()
            or chosen.groupby('sector').size().max() > 2):
        raise ValueError('Need exactly 12 distinct ranked issuers with at most two per sector')
    if (not np.isfinite(chosen[['beat_prob','upside','downside','score']].to_numpy(float)).all()
            or not chosen.beat_prob.between(0,1).all() or not chosen.downside.between(0,1).all()
            or not chosen.score.between(0,100).all()):
        raise ValueError('Invalid forecast range')
    chosen['selected_rank'] = chosen.selected_rank.astype(int)
    chosen['weight'] = 1 / 12
    return chosen.to_dict('records')


def evidence(run):
    return {str(f.relative_to(DEST)): digest(f) for f in sorted(run.rglob('*')) if f.is_file()}


def verify_evidence(item):
    if not item['files']:
        raise ValueError('No source evidence')
    for name, known in item['files'].items():
        path = (DEST/name).resolve()
        if not path.is_relative_to((DEST/'evidence').resolve()) or digest(path) != known:
            raise ValueError('Evidence changed: '+name)


def unused():
    if any(p.exists() for p in [DEST/'2027.json', *ELSEWHERE]):
        raise FileExistsError('An annual paper selection already exists. No second basket.')


def record():
    started = now()
    forward.window(started)
    unused()
    frozen = manifest()
    names = sources()
    px, run = forward.refreshed(DEST/'evidence', names+forward.MACRO, SIGNAL)
    # Require every roster response. An unavailable feed must not silently
    # remove a stock from contention. Short genuine histories remain ineligible.
    required = names+forward.MACRO
    missing = [t for t in required if not (run/'yahoo'/(t+'.json')).is_file()]
    if missing:
        raise ValueError(f'Missing source quotes: {missing}')
    if (px.index[-4:].tolist() != ['2026-12-24','2026-12-28','2026-12-29',SIGNAL]
            or px.SPY.tail(253).isna().any() or px.loc[SIGNAL,forward.MACRO].isna().any()
            or not px.index.is_unique or not px.index.is_monotonic_increasing):
        raise ValueError('Stale or incomplete signal prices')
    panel = forward.panel_for(SIGNAL, px, prospective=True)
    if (set(panel.date) != {SIGNAL} or set(panel.entry) != {ENTRY}
            or 'forward' in panel or panel.outcome_day.notna().any()):
        raise ValueError('Invalid observation window')
    predictions = forecast(panel)
    if (predictions.ticker.tolist() != panel.ticker.tolist()
            or not set(predictions.ticker).issubset(names)):
        raise ValueError('Ranking changed the candidate set or its order')
    picks = selections(predictions)
    predictions.to_parquet(run/'ranked.parquet', index=False)
    files = evidence(run)
    if frozen != manifest():
        raise ValueError('Seal changed while recording')
    unused()
    stamp = now()
    forward.window(stamp)
    if stamp < started:
        raise ValueError('Clock moved backwards')
    return save(DEST/'2027.json', dict(**RULES, recorded=stamp.isoformat(), started=started.isoformat(),
                manifest_sha256=frozen['sha256'], usable=len(panel), files=files, picks=picks))


def decision(frozen):
    card = read(DEST/'2027.json')
    stamp = datetime.fromisoformat(card['recorded'])
    start = datetime.fromisoformat(card['started'])
    forward.window(start)
    forward.window(stamp)
    if not start <= stamp <= now() or any(card[k]!=v for k,v in RULES.items()):
        raise ValueError('Invalid recorded timing or rules')
    if card['manifest_sha256'] != frozen['sha256'] or selections(pd.DataFrame(card['picks'])) != card['picks']:
        raise ValueError('Invalid paper record')
    verify_evidence(card)
    return card


def cutoff(stamp):
    local = stamp.astimezone(NY)
    day = local.date() - timedelta(days=int((local.hour,local.minute)<(16,15)))
    return min(day.isoformat(), '2027-12-31')


def history(card):
    previous = card['sha256']
    last = None
    for file in sorted((DEST/'marks').glob('*.json')):
        item = read(file)
        stamp = datetime.fromisoformat(item['recorded'])
        if (item['record_sha256'] != card['sha256'] or item['previous_sha256'] != previous
                or file.stem != item['asof'] or not ENTRY <= file.stem <= cutoff(stamp)
                or stamp > now() or (last and datetime.fromisoformat(last['recorded']) >= stamp)):
            raise ValueError('Invalid performance snapshot or chain')
        verify_evidence(item)
        previous = item['sha256']
        last = item
    return last


def check():
    frozen = manifest()
    sources()
    if not (DEST/'2027.json').exists():
        if list((DEST/'marks').glob('*.json')):
            raise ValueError('Missing paper decision')
        return dict(status='sealed, pending annual decision', manifest_sha256=frozen['sha256'])
    card = decision(frozen)
    latest = history(card)
    return dict(status='recorded', record_sha256=card['sha256'], latest=latest and latest['asof'])


def mark():
    through = cutoff(now())
    if through < ENTRY:
        raise ValueError('Entry close still pending')
    card = decision(manifest())
    previous = history(card)
    if previous and previous['asof'] >= through:
        raise FileExistsError('Already marked through this date')
    names = [p['ticker'] for p in card['picks']]
    px, run = forward.refreshed(DEST/'evidence', names+['SPY','QQQ'], through)
    if px.empty or not ENTRY <= px.index[-1] <= through or not px.index.is_monotonic_increasing or not px.index.is_unique:
        raise ValueError('No eligible closing observation')
    day = px.index[-1]
    if previous and day <= previous['asof']:
        raise FileExistsError('No new closing data')
    values = px.loc[ENTRY:].to_numpy(float)
    if np.isinf(values).any() or (values <= 0).any():
        raise ValueError('Invalid closing price')
    balances, events = forward.marks(px, ENTRY, names)
    balances.to_csv(run/'daily.csv', index_label='date')
    levels = balances.iloc[-1].to_dict()
    returns = {k:v/RULES['capital']-1 for k,v in levels.items()}
    files = evidence(run)
    stamp = now()
    if day > cutoff(stamp) or previous != history(card):
        raise ValueError('Clock or snapshot chain changed')
    item = dict(year=2027, asof=day, entry=ENTRY, recorded=stamp.isoformat(),
                record_sha256=card['sha256'], previous_sha256=(previous or card)['sha256'],
                files=files, values=levels, returns=returns, capital=RULES['capital'], events=events)
    return save(DEST/'marks'/(day+'.json'), item)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = dict(seal=seal, check=check, record=record, mark=mark)
    parser.add_argument('action', choices=commands)
    item = commands[parser.parse_args().action]()
    print(json.dumps({k:v for k,v in item.items() if k!='files'}, indent=2))


if __name__ == '__main__':
    main()
