"""Dated security keys and industry assignment from historical SEC filings."""
from pathlib import Path
import pandas as pd
import numpy as np
import csv, hashlib, gzip, argparse
from datetime import datetime

DATA = Path(__file__).resolve().parent/'data'
PAPER = DATA.parent/'paper'/'inputs'/'roster.csv'
MAX_AGE = 550
LAG = 2
# Dated share classes. Unspecified ordinary shares use a local COMMON key.
CLASSES = {
    'A':'CMCSA DISCA FOXA GOOGL NWSA TFCFA UAA',
    'B':'BF.B BRK.B FOX NWS TFCF CBS VIA.B VIAB VIAC PARA',
    'C':'DISCK UA.C',
    'A-SPECIAL':'CMCSK',
}
CLASS_CODES = {t:c for c,ts in CLASSES.items() for t in ts.split()}
BANKS = {'FRC':('59017','2018-09-30'), 'SBNY':('57053','2021-06-30')}

def security_class(ticker, when):
    if ticker=='GOOG': return 'A' if when<'2014-04-03' else 'C'
    if ticker=='UA': return 'A' if when<'2016-12-07' else 'C'
    # The old Chesapeake equity was cancelled on emergence from bankruptcy.
    if ticker=='EXE': return 'COMMON-2021'
    return CLASS_CODES.get(ticker,"COMMON")


def crosswalk():
    ids = pd.read_csv(DATA/'fund_ids.csv',keep_default_na=False)
    for ticker, cik in {'ACS':2135,'JAVA':709519}.items():
        ids.loc[ids.ticker.eq(ticker),'cik'] = cik
    ids['issuer_id'] = ids.cik.map(lambda v:f'SEC:{v:010d}' if v else None)
    for ticker,(cert,_) in BANKS.items():
        ids.loc[ids.ticker.eq(ticker),'issuer_id'] = 'FDIC:'+cert
    return ids[['ticker','start','end','cik','issuer_id']]


def identity(data):
    """Preserve all original columns, index and order. Unmapped keys fail closed."""
    raw = data[['date','ticker']].reset_index(drop=True).copy()
    raw['row'] = np.arange(len(raw))
    raw['asof'] = pd.to_datetime(raw.date).dt.strftime('%Y-%m-%d')
    raw.loc[raw["asof"]=='2026-12-30','asof'] = '2026-12-27'
    m = raw.merge(crosswalk(),on='ticker',how='left')
    m = m[(m.start<=m["asof"])&((m.end=='')|(m.end>m["asof"]))]
    if m.row.duplicated().any(): raise ValueError('Ambiguous issuer interval')
    match = raw.merge(m[['row','issuer_id','cik']],on='row',how='left')
    if 'cik' in data:
        given = pd.to_numeric(data.cik.reset_index(drop=True),errors='raise').fillna(0)
        if ((given!=0)&(given!=match.cik.fillna(0))).any():
            raise ValueError('CIK conflicts with dated issuer map')
    match['identity_status'] = np.where(match.issuer_id.isna(),'unmapped',
        np.where(match.cik==0,'fdic','sec'))
    # Preserve separate unknowns so they cannot be mistaken for a single issuer.
    match['issuer_id'] = match.issuer_id.fillna('UNKNOWN:'+match.ticker+':'+match["asof"])
    keys = match[['ticker','asof']].drop_duplicates()
    cls = {k:security_class(*k) for k in keys.itertuples(index=False,name=None)}
    match['security_id'] = match.issuer_id+':'+pd.Series(
        [cls[k] for k in zip(match.ticker,match["asof"])],dtype='str')
    events = pd.read_csv(DATA/'identity_events.csv.gz',dtype='str')
    events['visible'] = pd.to_datetime(events.classification_date)+pd.Timedelta(days=LAG)
    match['cut'] = pd.to_datetime(match["asof"])
    out = pd.merge_asof(match.sort_values('cut'),events.sort_values(
        ['visible','classification_accession']),by='issuer_id',
        left_on='cut',right_on='visible',direction='backward').sort_values('row')
    stale = (out.cut-out.visible).dt.days+LAG>MAX_AGE
    for c in ['classification_date','classification_accession','historical_sic','classification_source']:
        out.loc[stale,c] = None
    ranges = pd.read_csv(DATA/'identity_ranges.csv')
    groups = {i:r.sector for r in ranges.itertuples() for i in range(r.low,r.high+1)}
    out['historical_sector'] = out.historical_sic.map(
        lambda x:groups.get(int(x),'Other') if pd.notna(x) else 'Unknown')
    out['historical_industry'] = ('SIC '+out.historical_sic).fillna('Unknown')
    for cert,report in BANKS.values():
        # FDIC reporting periods are screened after 90 days, never called SEC filings.
        mask = out.issuer_id.eq('FDIC:'+cert)&(out.cut>=pd.Timestamp(report)+pd.Timedelta(days=90))
        out.loc[mask,['historical_sector','historical_industry','classification_date',
                      'classification_source']] = ['Finance','Banking',report,'FDIC financials']
    result = data.copy()
    for c in ('issuer_id','security_id','identity_status','historical_sector','historical_industry',
              'historical_sic','classification_date','classification_accession','classification_source'):
        result[c] = out[c].to_numpy()
    return result


def normalize(cache):
    """Verify historical SUB extracts, then keep only relevant dated metadata."""
    wanted = set(crosswalk().cik)
    logs,events = [],[]
    for path in sorted(cache.glob('????q?.txt.gz')):
        q = path.name[:6]
        raw = gzip.decompress(path.read_bytes())
        source = f'https://www.sec.gov/files/dera/data/financial-statement-data-sets/{q}.zip'
        rows = csv.DictReader(raw.decode('latin1').splitlines(),delimiter='\t',quoting=csv.QUOTE_NONE)
        before = len(events)
        for r in rows:
            if r['form'].removesuffix('/A') not in {'10-K','10-Q','20-F','40-F'}: continue
            if int(r['cik']) not in wanted or not r['sic'].isdigit() or not int(r['sic']): continue
            day = datetime.strptime(r['filed'],'%Y%m%d').date().isoformat()
            accepted = r['accepted'][:10]
            if not accepted: continue
            events.append([f"SEC:{int(r['cik']):010d}",r['adsh'],max(day,accepted),
                           r['sic'].zfill(4),q,day,accepted,r['form']])
        logs.append([q,source,hashlib.sha256(raw).hexdigest(),len(events)-before])
    if len(logs)!=71: raise ValueError('Expected 2009Q1 to 2026Q3 archive set')
    with (cache/'headers.csv').open() as f:
        for cik,acc,day,accepted,sic,form in csv.reader(f):
            stamp = datetime.strptime(accepted,'%Y%m%d').date().isoformat()
            events.append([f'SEC:{int(cik):010d}',acc,max(day,stamp),sic.zfill(4),
                           'SEC header',day,stamp,form])
    events = pd.DataFrame(events,columns=['issuer_id','classification_accession','classification_date',
                                         'historical_sic','classification_source','filed','accepted','form'])
    events = events.sort_values(['issuer_id','classification_date','classification_accession'])
    events.drop_duplicates(['issuer_id','classification_accession']).to_csv(
        DATA/'identity_events.csv.gz',index=False,compression={'method':'gzip','mtime':0})
    pd.DataFrame(logs,columns=['quarter','url','sub_sha256','events']).to_csv(
        DATA/'identity_archives.csv',index=False)


def build():
    m = pd.concat([pd.read_csv(DATA/'members.csv'),pd.read_csv(PAPER)],ignore_index=True)
    result = identity(m)
    if result.duplicated(['date','security_id']).any(): raise ValueError('Duplicate security')
    result.drop(columns=['name','entry','start_date','sector']).to_csv(
        DATA/'identity.csv.gz',index=False,compression={'method':'gzip','mtime':0})
    print(result.identity_status.value_counts())
    print(result.groupby(result.date.str[:4]).classification_date.agg(['size','count']))
    print(result.loc[result.historical_sector=='Unknown','ticker'].value_counts().head(12))


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--normalize',type=Path)
    args = parser.parse_args()
    if args.normalize: normalize(args.normalize)
    build()
