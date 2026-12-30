"""Point-in-time text context from dated GDELT archives. See NEWS.md."""
import argparse
import hashlib
import json
import re
import time
import unicodedata
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.request import Request, urlopen
from zipfile import ZipFile

import numpy as np
import pandas as pd

DATA = Path(__file__).resolve().parent / 'data'
GKG_URL = 'https://data.gdeltproject.org/gkg/{}.gkg.csv.zip'
GZIP = {'method': 'gzip', 'mtime': 0}
LATENCY = timedelta(hours=48)


def to_utc(ts):
    return ts.astimezone(timezone.utc).isoformat(timespec='seconds').replace('+00:00', 'Z')


def third_wednesday(month):
    start = month.replace(day=15)
    return start + timedelta(days=(2 - start.weekday()) % 7)


def get_archive(cache, day):
    """Require dated origin metadata, even for local reruns."""
    stem = day.strftime('%Y%m%d')
    dest = cache / f'{stem}.zip'
    header = cache / f'{stem}.json'
    if dest.exists() and header.exists():
        info = json.loads(header.read_text())
        if hashlib.sha256(dest.read_bytes()).hexdigest() == info['sha256']:
            return info
    url = GKG_URL.format(stem)
    req = Request(url, headers={'User-Agent': 'MonthlyResearchReader/1.0'})
    with urlopen(req, timeout=65) as resp:
        modified = parsedate_to_datetime(resp.headers['Last-Modified'])
        if not modified.tzinfo or modified.date() < day:
            raise ValueError('Unverifiable object timestamp')
        body = resp.read()
    dest.write_bytes(body)
    with ZipFile(dest) as z:
        if z.namelist() != [f'{stem}.gkg.csv']:
            raise ValueError('Unexpected archive contents')
    info = {'gkg_day': day.isoformat(), 'modified_utc': to_utc(modified),
            'screen_utc': to_utc(modified + LATENCY), 'url': url,
            'sha256': hashlib.sha256(body).hexdigest()}
    header.write_text(json.dumps(info))
    return info


def get_month(cache, month):
    for offset in (0, 1, 2, 5):
        day = third_wednesday(month) - timedelta(days=offset)
        try:
            info = get_archive(cache, day)
            if info['screen_utc'][:7] == month.isoformat()[:7]:
                print('OK', day, flush=True)
                return info
        except Exception as exc:
            print('Unavailable', day, exc, flush=True)
            if getattr(exc, 'code', None) in (403, 429):
                break
            time.sleep(0.3)
    return None


def fetch(cache, start, end, workers):
    cache.mkdir(parents=True, exist_ok=True)
    months = pd.date_range(start, end, freq='MS').date
    with ThreadPoolExecutor(max_workers=workers) as pool:
        rows = list(pool.map(lambda m: get_month(cache, m), months))
    return pd.DataFrame([row for row in rows if row])


# GDELT's ORGANIZATIONS field contains lowercase names.
# Only full entity matches are allowed. Many tickers identify several unrelated
# companies over time, so alternate names are bound to specific roster names.
EXTRA = {
    'Advanced Micro Devices': ['amd'], 'American Airlines Group': ['american airlines'],
    'Adobe Systems': ['adobe'], 'Amazon.com': ['amazon web services', 'amazon com'],
    'Automatic Data Processing': ['adp'],
    'Becton Dickinson': ['becton dickinson co'], 'BNY': ['bank of new york mellon', 'bny mellon'],
    'Bristol Myers Squibb': ['bristol myers squibb'], 'Capital One Financial': ['capital one'],
    'ChevronTexaco': ['chevron'],
    'Chicago Mercantile Exchange Holdings': ['cme group'],
    'Chipotle Mexican Grill': ['chipotle'], 'Cisco': ['cisco systems'],
    'Costco Companies': ['costco wholesale', 'costco'],
    'CVS Corporation': ['cvs health', 'cvs caremark'], 'Delta Air Lines': ['delta airlines'],
    'Deere & Company': ['john deere'],
    'Exxon Mobil': ['exxonmobil'], 'Ford Motor Company': ['ford motor'],
    'GE Aerospace': ['general electric'], 'Goldman Sachs Group': ['goldman sachs'],
    'Hewlett-Packard': ['hp inc'], 'Honeywell Technologies': ['honeywell international', 'honeywell'],
    'IBM': ['international business machines'], 'JPMorgan Chase': ['jpmorgan', 'jp morgan chase'],
    'Johnson & Johnson': ['johnson johnson'], 'Kellanova': ['kellogg'],
    'Kraft Heinz': ['kraft heinz co'], 'Lilly (Eli)': ['eli lilly'],
    'McKesson HBOC': ['mckesson'], 'McDonald\'s': ['mcdonalds'],
    'Meta Platforms': ['facebook'], 'Micron Technology': ['micron technology inc'],
    'Motorola Solutions': ['motorola solutions inc'], 'Nasdaq OMX Group': ['nasdaq inc'],
    'Network Appliance': ['netapp'], 'PepsiCo': ['pepsi co'],
    'Procter & Gamble': ['procter gamble'], 'Salesforce': ['salesforce com'],
    'The Charles Schwab Corporation': ['charles schwab'],
    'Thermo Electron': ['thermo fisher scientific'],
    'Tricon Global Restaurants': ['yum brands'],
    'United Continental Holdings': ['united airlines', 'united airlines holdings'],
    'UnitedHealth Group': ['unitedhealth', 'united healthcare', 'unitedhealthcare'],
    'Verizon Communications': ['verizon'], 'Walmart': ['wal mart', 'wal mart stores'],
    'Walt Disney Company (The)': ['disney', 'walt disney'],
}
AMBIGUOUS = set('''ace act ads amazon anthem apache apple ball block broad brown carnival
carrier casey caterpillar charter coach coherent corning discovery dow dover everest fisher
flex ford fossil frontier gap general hartford hess international iron liberty live
lowe match mcdonald meta mosaic news alphabet noble oracle paramount pool principal progressive public
republic ross signature southern staples target travel travelers united visa waste waters
western williams workday'''.split())
MARKET_TAGS = (
    b'ECON_STOCKMARKET', b'ECON_EARNINGSREPORT', b'ECON_IPO', b'ECON_BANKRUPTCY',
    b'TAX_FNCACT_INVESTOR', b'TAX_FNCACT_CHIEF_FINANCIAL_OFFICER',
)


def names_for(company, as_of):
    title = re.sub(r'\s*\(Class [^)]+\)$', '', company)
    plain = unicodedata.normalize('NFKD', title).lower().replace('–', '-')
    plain = re.sub(r'^the | \(the\)$', '', plain).replace("'s", 's')
    variants = [plain.replace('&', ' '), plain.replace('&', ' and ')] + EXTRA.get(title, [])
    if title == 'Avago Technologies' and as_of >= '2016-02-01':
        variants = ['broadcom']
    if title == 'Google' and as_of >= '2015-10-02':
        variants += ['alphabet inc']
    if title == 'Facebook' and as_of >= '2021-10-28':
        variants += ['meta platforms']
    if title == 'Biogen Idec' and as_of >= '2015-03-23':
        variants += ['biogen']
    candidates = set()
    for variant in variants:
        name = ' '.join(re.sub('[^a-z0-9 ]', ' ', variant).split())
        root = re.sub(r' (inc|corp|co|plc|ltd|limited|company|corporation)$', '', name)
        if not root:
            continue
        candidates.update([name, root])
        if name == root:
            candidates.update(root + ending for ending in [' inc', ' corp', ' co'])
        if name.endswith(' corporation'):
            candidates.add(root + ' corp')
        if name.endswith(' company'):
            candidates.add(root + ' co')
    return {c.encode() for c in candidates if c not in AMBIGUOUS and len(c) >= 3 and not c.endswith(' and')}


def entity_lookup(roster, as_of):
    lookup = defaultdict(set)
    for row in roster.itertuples():
        for name in names_for(row.name, as_of):
            lookup[name].add(row.ticker)
    return dict(lookup)


def aggregate(lines, day, lookup):
    """Count each dated GKG cluster once per security, regardless of its syndication size."""
    expected = day.replace('-', '').encode()
    if next(lines).split(b'\t')[6:8] != [b'ORGANIZATIONS', b'TONE']:
        raise ValueError('Unexpected GKG schema')
    stats = defaultdict(lambda: [0, 0., 0, 0.])
    total = hits = dropped = 0
    for line in lines:
        total += 1
        cols = line.split(b'\t', 8)
        if len(cols) < 9 or cols[0] != expected:
            dropped += 1
            continue
        if not cols[6]:
            continue
        tickers = set()
        for org in cols[6].split(b';'):
            if org in lookup:
                tickers.update(lookup[org])
        if not tickers:
            continue
        try:
            tone = float(cols[7].partition(b',')[0])
        except ValueError:
            dropped += 1
            continue
        if not -100 <= tone <= 100:
            dropped += 1
            continue
        tone = min(10., max(-10., tone))
        market = any(tag in cols[3] for tag in MARKET_TAGS)
        hits += 1
        for ticker in tickers:
            s = stats[ticker]
            s[0] += 1
            s[1] += tone
            if market:
                s[2] += 1
                s[3] += tone
    return dict(stats), dict(clusters=total, matched=hits, malformed=dropped)


def parse_archive(job):
    cache, meta, roster = job
    day = meta['gkg_day']
    lookup = entity_lookup(roster, day)
    stamp = day.replace('-', '')
    path = cache / f'{stamp}.zip'
    with ZipFile(path) as z, z.open(f'{stamp}.gkg.csv') as lines:
        stats, summary = aggregate(lines, day, lookup)
    print(day, summary, len(stats), flush=True)
    return {'archive': {**meta, **summary}, 'stats': stats}


def save_records(records, target=DATA):
    manifests = []
    matches = []
    for event in records:
        meta = event['archive']
        manifests.append(meta)
        matches.extend((meta['gkg_day'], ticker, *values) for ticker, values in event['stats'].items())
    if not manifests:
        raise ValueError('No usable news archive. No output written.')
    archives = pd.DataFrame(manifests).sort_values('gkg_day')
    hits = pd.DataFrame(matches, columns=['gkg_day', 'ticker', 'count', 'tone_sum',
                                          'market_count', 'market_tone_sum'])
    archives.to_csv(target/'news_archives.csv', index=False)
    hits.sort_values(['gkg_day', 'ticker']).to_csv(target/'news_clusters.csv.gz',
                                                   index=False, compression=GZIP)


def make_features(members, archives, hits):
    """Match only the dated snapshot in this signal month. Never fill an archive gap."""
    archive = archives.copy()
    archive['month'] = archive.gkg_day.str[:7]
    modified = archive.modified_utc.map(parse_time)
    screen = archive.screen_utc.map(parse_time)
    if (modified < pd.to_datetime(archive.gkg_day, utc=True)).any() or (screen < modified + LATENCY).any():
        raise ValueError('Unverified date or delay')
    if (archive.matched <= 0).any() or (archive.clusters < archive.matched).any():
        raise ValueError('Invalid GKG sample size')
    if (hits['count'] <= 0).any() or not hits.market_count.between(0, hits['count']).all():
        raise ValueError('Invalid ticker cluster totals')
    if set(hits.gkg_day) != set(archive.gkg_day):
        raise ValueError('Cluster table and archive dates do not agree')
    if members.duplicated(['date', 'ticker']).any():
        raise ValueError('Duplicate index members')
    m = members[['date', 'ticker']].copy()
    m['month'] = m.date.str[:7]
    m = m.merge(archive, on='month', how='left', validate='many_to_one')
    m = m.merge(hits, on=['gkg_day', 'ticker'], how='left', validate='many_to_one')
    # Strictly before 00:00 UTC on the signal date, including on shortened sessions.
    usable = pd.to_datetime(m.screen_utc, utc=True) < pd.to_datetime(m.date, utc=True)
    m['news_date'] = m.screen_utc.str[:10].where(usable)
    m['n_coverage'] = m['count'].gt(0).astype(float).where(usable)
    m['n_log_clusters'] = np.log1p(m['count'].fillna(0)).where(usable)
    m['n_tone'] = (m.tone_sum / m['count'].replace(0, np.nan)).where(usable)
    m['n_market_tone'] = (m.market_tone_sum / m.market_count.replace(0, np.nan)).where(usable)
    return m[['date', 'ticker', 'news_date', 'n_coverage', 'n_log_clusters', 'n_tone', 'n_market_tone']]


def build():
    members = pd.read_csv(DATA/'members.csv', keep_default_na=False)
    archives = pd.read_csv(DATA/'news_archives.csv', keep_default_na=False)
    hits = pd.read_csv(DATA/'news_clusters.csv.gz', keep_default_na=False)
    features = make_features(members, archives, hits)
    features.to_csv(DATA/'news.csv.gz', index=False, compression=GZIP, float_format='%.7f')
    print(features.count().to_dict())


def check_sec(pilot, sessions, members):
    """Audit acceptance time separately from any SEC numeric factor."""
    columns = ['ticker', 'accession', 'form', 'filing_date', 'sec_accepted_utc',
               'conservative_screen_after_close']
    if 'sec_index' in pilot:
        columns.append('sec_index')
    p = pilot[columns].copy()
    if not p.accession.is_unique:
        raise ValueError('Duplicate accessions')
    accepted = p.sec_accepted_utc.map(parse_time)
    ny_day = accepted.dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
    calendar = np.array(sorted(set(sessions)))
    cutoff = pd.concat([ny_day, p.filing_date], axis=1).max(axis=1)
    first = np.searchsorted(calendar, cutoff, side='right')
    if (first >= len(calendar)).any() or not (calendar[first] == p.conservative_screen_after_close).all():
        raise ValueError('Expected first session after both SEC acceptance and filing dates')
    by_symbol = {sym: np.array(sorted(set(part.date))) for sym, part in members.groupby('ticker')}
    def next_signal(row):
        dates = by_symbol.get(row.ticker)
        if dates is not None:
            ix = np.searchsorted(dates, row.conservative_screen_after_close, side='right')
            if ix < len(dates):
                return dates[ix]
        return None
    p['first_later_member_signal'] = p.apply(next_signal, axis=1)
    return p


MODEL = 'Xenova/finbert'
REVISION = '8f269abebfdd9009d7d9b5e96af7e5c6bfe50b20'
MODEL_DIGESTS = {
    'config.json': '3629c9707884176d61af8452d8779ee167169db85d81e2183afe939a88c483b8',
    'tokenizer.json': 'd241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66',
    'onnx/model_quantized.onnx': '56cd19c7068ca5670c326816845bb7d7edda508b68a228697a1460d0e821ce76',
}


def finbert(model_dir, download=False):
    """Load only the pinned translation of ProsusAI/finbert. Keep input text local."""
    import onnxruntime as ort
    from tokenizers import Tokenizer
    ort.disable_telemetry_events()
    model_dir.mkdir(parents=True, exist_ok=True)
    for filename, digest in MODEL_DIGESTS.items():
        path = model_dir / Path(filename).name
        if download and not path.exists():
            url = f'https://huggingface.co/{MODEL}/resolve/{REVISION}/{filename}'
            with urlopen(url, timeout=180) as resp:
                payload = resp.read()
            if hashlib.sha256(payload).hexdigest() != digest:
                raise ValueError(f'Unexpected model download {filename}')
            path.write_bytes(payload)
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f'Model integrity check failed for {filename}')
    labels = json.loads((model_dir/'config.json').read_text())['id2label']
    tokenizer = Tokenizer.from_file(str(model_dir/'tokenizer.json'))
    if hasattr(tokenizer, 'compile'):
        tokenizer = tokenizer.compile()
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    session = ort.InferenceSession(str(model_dir/'model_quantized.onnx'), options,
                                   providers=['CPUExecutionProvider'])

    def predict(text):
        ids = list(tokenizer.encode(text).ids)
        if len(ids) > 512:
            ids = ids[:511] + [ids[-1]]
        tokens = np.asarray([ids], dtype=np.int64)
        inputs = {'input_ids': tokens, 'attention_mask': np.ones_like(tokens),
                  'token_type_ids': np.zeros_like(tokens)}
        logits = session.run(None, inputs)[0][0].astype(float)
        weights = np.exp(logits - logits.max())
        prob = weights / weights.sum()
        result = {labels[str(i)]: round(float(p), 7) for i, p in enumerate(prob)}
        result['net'] = round(result['positive'] - result['negative'], 7)
        result['label'] = labels[str(prob.argmax())]
        return result
    return predict


def parse_time(text):
    if not isinstance(text, str):
        raise ValueError('An ISO timestamp is required')
    dt = datetime.fromisoformat(text)
    if not dt.tzinfo:
        raise ValueError('An explicit UTC offset is required')
    return dt.astimezone(timezone.utc)


def score_evidence(items, predict):
    """No time travel. Only a new forward observation can result from running this today."""
    start = datetime.now(timezone.utc)
    scores = {}
    for item in items:
        if item['kind'] not in ('news', 'social'):
            continue
        seen = parse_time(item['seen'])
        ready = max(seen, parse_time(item['published']) if item.get('published') else seen)
        available = parse_time(item['available'])
        if available < ready:
            raise ValueError(f"Backdated input {item['id']}")
        if available > start:
            continue
        if item['id'] not in scores:
            scores[item['id']] = {'ticker': item['ticker'], **predict(item['text'])}
    finish = datetime.now(timezone.utc)
    # Round up, including the actual scoring time, so fractions of a second never leak.
    for result in scores.values():
        result['available'] = to_utc(finish + LATENCY + timedelta(seconds=1))
    return dict(model=MODEL, revision=REVISION, scored_utc=to_utc(finish), scores=scores)


def audit(path):
    pilot = pd.read_csv(path, keep_default_na=False)
    sessions = pd.read_csv(DATA.parent.parent/'data/adjusted.csv.gz', usecols=['date', 'SPY'])
    members = pd.read_csv(DATA/'members.csv', keep_default_na=False)
    result = check_sec(pilot, sessions.dropna().date, members)
    result.to_csv(DATA/'news_sec_audit.csv', index=False)
    print('Checked SEC accessions', len(result))


def collect(cache, workers):
    from concurrent.futures import ProcessPoolExecutor
    members = pd.read_csv(DATA/'members.csv', keep_default_na=False)
    rosters = {key: part for key, part in members.groupby(members.date.str[:7])}
    months = [key for key in sorted(rosters) if key >= '2014-02']
    archives = fetch(cache, months[0] + '-01', months[-1] + '-01', workers)
    if len(archives) != len(months):
        raise ValueError('Incomplete archive downloads. Output unchanged. Retry with the same cache.')
    jobs = [(cache, item, rosters[item['gkg_day'][:7]]) for item in archives.to_dict('records')]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        save_records(list(pool.map(parse_archive, jobs)))
    build()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='action', required=True)
    commands.add_parser('build', help='Regenerate the historical panel from bundled numeric aggregates')
    download = commands.add_parser('archives', help='Collect original GDELT files and recompute aggregates')
    download.add_argument('--cache', type=Path, required=True)
    download.add_argument('--workers', type=int, default=2, choices=(1, 2, 3, 4))
    sec = commands.add_parser('audit', help='Verify the supplied SEC timing sample')
    sec.add_argument('--pilot', type=Path, default=DATA/'news_sec_audit.csv')
    score = commands.add_parser('score', help='Prospective FinBERT inference on news and X records')
    score.add_argument('--evidence', type=Path, required=True)
    score.add_argument('--model-dir', type=Path, required=True)
    score.add_argument('--download-model', action='store_true')
    score.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.action == 'archives':
        collect(args.cache, args.workers)
    elif args.action == 'audit':
        audit(args.pilot)
    elif args.action == 'score':
        if args.output.resolve() == args.evidence.resolve():
            parser.error('Choose a separate output path for the scores')
        items = json.loads(args.evidence.read_text(encoding='utf-8'))['items']
        result = score_evidence(items, finbert(args.model_dir, args.download_model))
        args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + '\n', encoding='utf-8')
        print('Scored', len(result['scores']), 'records for prospective review')
    else:
        build()


if __name__ == '__main__':
    main()
