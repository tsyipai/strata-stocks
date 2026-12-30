"""Freeze a small input subset from the unchanged Strata research archive."""
import shutil
import lzma
import gzip
import json
import pandas as pd

if __package__:
    from .build import SOURCE, HERE, K, LAST, CUTOFF, dated, require, digest, frame_digest
else:
    from build import SOURCE, HERE, K, LAST, CUTOFF, dated, require, digest, frame_digest

ROOT = HERE.parents[1]
LAB = ROOT/'lab/data'
EVIDENCE = ROOT/'evidence'


def freeze():
    SOURCE.mkdir(exist_ok=True)
    paths = [LAB/f for f in ('members.csv','fund_ids.csv','identity.csv.gz','identity_ranges.csv',
             'identity_events.csv.gz','roster-license.txt','identity_archives.csv','fundamentals.csv.gz','fund_accessions.jsonl.gz')]
    paths += [EVIDENCE/f for f in ('fundamentals_confirmed.csv.gz','fundamentals_corrected.csv.gz',
                                 'accession_review.csv','financial_review.csv')]
    paths += [ROOT/f for f in ('lab/identity.py','lab/fundamentals.py','evidence/repairs.py',
                               'evidence/refit.py','phase2/inputs.py')]
    original = {str(path.relative_to(ROOT)):digest(path) for path in paths}
    m = dated(pd.read_csv(LAB/'members.csv', usecols=K, keep_default_na=False))
    ids = dated(pd.read_csv(LAB/'identity.csv.gz', dtype=str))
    require(m.equals(ids[K]), 'member keys')
    m['security_id'] = ids.security_id
    m.to_parquet(SOURCE/'members.parquet', index=False, compression='zstd')
    links = pd.read_csv(LAB/'fund_ids.csv', usecols=['ticker','start','end','cik'],keep_default_na=False)
    links = links[links.start<=LAST]
    links['end'] = links.end.mask(links.end>LAST, '')
    links.to_csv(SOURCE/'mapping.csv',index=False)
    sub = pd.read_csv(LAB/'identity_events.csv.gz',dtype=str)
    sub[sub.classification_date<=CUTOFF].to_parquet(SOURCE/'clock.parquet',index=False,compression='zstd')
    shutil.copyfile(LAB/'identity_ranges.csv',SOURCE/'ranges.csv')
    shutil.copyfile(LAB/'roster-license.txt',SOURCE/'roster-license.txt')
    urls = pd.read_csv(LAB/'identity_archives.csv')
    urls[urls.quarter<'2025'].to_csv(SOURCE/'submissions.csv', index=False)
    with gzip.open(LAB/'fund_accessions.jsonl.gz','rt') as stream, \
            lzma.open(SOURCE/'accessions.jsonl.xz','wt',preset=3) as out:
        for line in stream:
            cik, _, rows = json.loads(line)
            rows = [r for r in rows if r[0]<=CUTOFF]
            if rows:
                out.write(json.dumps([cik, rows],separators=(',',':'))+'\n')
    # Save independent reference patches and just the changed original rows.
    # Absent replacements remain absent, even if the original was populated.
    raw = dated(pd.read_csv(LAB/'fundamentals.csv.gz'))
    require(m[K].equals(raw[K]), 'legacy roster')
    patches = []
    for version in ('confirmed','corrected'):
        patch = dated(pd.read_csv(EVIDENCE/f'fundamentals_{version}.csv.gz'))
        require(not patch.duplicated(K).any(), 'duplicate patch')
        patches.append(patch.assign(policy=version))
    both = pd.concat(patches,ignore_index=True)
    compare = raw.merge(both[K].drop_duplicates(),on=K,validate='1:1')
    pd.concat([compare.assign(policy='legacy'),both],ignore_index=True).to_parquet(
        SOURCE/'replacements.parquet', index=False,compression='zstd')
    # Compare all cells against the historical confirmed policy, including unchanged rows.
    fixed = pd.concat([raw,patches[0]]).drop_duplicates(K,keep='last').sort_values(K)
    fixed = fixed.reset_index(drop=True)
    fixed.loc[fixed.ticker.eq('ACS'),'cik']=2135
    fixed.loc[fixed.ticker.eq('JAVA'),'cik']=709519
    original['confirmed_panel_csv_8g'] = frame_digest(fixed)
    files = {path.name:digest(path) for path in sorted(SOURCE.iterdir()) if path.is_file()}
    (HERE/'sources.json').write_text(json.dumps({'archive':original,'local':files},indent=2)+'\n')


if __name__ == '__main__':
    freeze()
