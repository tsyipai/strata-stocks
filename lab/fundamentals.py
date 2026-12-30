"""Build a point-in-time, issuer-level SEC feature panel. See FUNDAMENTALS.md."""
from __future__ import annotations
from pathlib import Path
from datetime import date
from functools import lru_cache
from collections import defaultdict
from multiprocessing import Pool
from concurrent.futures import ThreadPoolExecutor
from urllib.request import Request, urlopen
from urllib.error import HTTPError
import argparse
import io
import re
import json
import os
import gzip
import threading
import time
import pandas as pd
import numpy as np

DATA = Path(__file__).resolve().parent/'data'
AGENT = os.getenv('SEC_USER_AGENT', 'Strata private research reader 1.0')
BASE = 'https://data.sec.gov/api/xbrl/companyfacts/'
RATE_LOCK = threading.Lock()
released = 0.0


def fetch(cik: int, root: Path):
    """Cache raw JSON only during preparation. SEC rate limit is 10 calls/s."""
    global released
    name = f'CIK{cik:010d}.json'
    dest = root/(name+'.gz')
    if dest.exists():
        return True
    for attempt in range(3):
        with RATE_LOCK:
            time.sleep(max(0, released - time.monotonic()))
            released = time.monotonic() + .25
        try:
            req = Request(BASE + name, headers={'User-Agent':AGENT, 'Accept-Encoding':'gzip'})
            with urlopen(req,timeout=40) as resp:
                payload = resp.read()
            if payload[:2]!=b'\x1f\x8b':
                payload = gzip.compress(payload, compresslevel=1,mtime=0)
            with gzip.GzipFile(fileobj=io.BytesIO(payload)) as fp:
                prefix = fp.read(500).decode(errors='replace').replace(' ','')
            match = re.search(r'"cik":"?([0-9]+)',prefix)
            if not match or int(match[1])!=cik:
                raise ValueError('Unexpected SEC response')
            tmp = dest.with_suffix('.part')
            tmp.write_bytes(payload)
            tmp.replace(dest)
            return True
        except Exception as error:
            print(cik,error,flush=True)
            if isinstance(error,HTTPError):
                if error.code==404: return False
                if error.code in (403,429):
                    with RATE_LOCK:
                        released = time.monotonic()+int(error.headers.get('Retry-After',60))
                    if error.code==403: return False
            time.sleep(2**attempt)
    return False


def download(ciks, root):
    root.mkdir(exist_ok=True,parents=True)
    ciks = sorted(set(int(c) for c in ciks))
    done=0
    with ThreadPoolExecutor(max_workers=5) as pool:
        for i,status in enumerate(pool.map(lambda c:fetch(c,root),ciks),1):
            done += int(status)
            if i%25==0 or i==len(ciks):
                print(i,'/',len(ciks),done,'downloaded',flush=True)

# Listed in priority order within a single accession and timeframe.
# No combining revenue components or per-share data across corporate actions.
FLOW = {
    'sales': ('RevenuesNetOfInterestExpense','Revenues', 'SalesRevenueNet',
              'RevenueFromContractWithCustomerExcludingAssessedTax',
              'RevenueFromContractWithCustomerIncludingAssessedTax'),
    'income': ('NetIncomeLoss','ProfitLoss','NetIncomeLossAvailableToCommonStockholdersBasic'),
    'operating': ('OperatingIncomeLoss',),
    'cashflow': ('NetCashProvidedByUsedInOperatingActivities',
                 'NetCashProvidedByUsedInOperatingActivitiesContinuingOperations'),
}
BALANCE = {
    'assets': ('Assets',),
    'liabilities': ('Liabilities',),
    'cash': ('CashAndCashEquivalentsAtCarryingValue',),
    'equity': ('StockholdersEquity','StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest'),
    'float': ('EntityPublicFloat',),
}
FIELDS = {**FLOW,**BALANCE}
ALLOW = {'10-K','10-Q','10-K/A','10-Q/A'}
LAG = 2   # calendar days from SEC filing date, avoiding same-day records
STALE = 210  # maximum age of statement end date at decision
FLOAT_AGE = 610


@lru_cache(maxsize=100000)
def day(s):
    return date.fromisoformat(s).toordinal()


def duration(n):
    for code,(lo,hi) in enumerate(((74,111),(161,205),(249,299),(340,391)),1):
        if lo<=n<=hi:
            return code


def reduce_company(raw):
    """Retain filed-period USD facts, without SEC's retrospectively assigned frame."""
    filings=defaultdict(dict)
    for field, tags in FIELDS.items():
        taxonomy='dei' if field=='float' else 'us-gaap'
        entries=raw.get('facts',{}).get(taxonomy,{})
        for priority,tag in enumerate(tags):
            for r in entries.get(tag,{}).get('units',{}).get('USD',[]):
                if r['form'] not in ALLOW or r['end']>r['filed'] or r['filed']<'2009-01-01':
                    continue
                n=0
                if field in FLOW:
                    if 'start' not in r:
                        continue
                    n=duration(day(r['end'])-day(r['start'])+1)
                    if not n:
                        continue
                elif 'start' in r:
                    continue
                value=r.get('val')
                if not isinstance(value,(int,float)) or not abs(value)<=1e14:
                    continue
                key=(r['filed'],r['accn'],r['form'])
                bucket=filings[key]
                index=(r['end'],n,field)
                prev=bucket.get(index)
                # A second incompatible fact for the same concept and timeframe
                # makes that value ambiguous. Never resolve it via a future filing.
                if prev is None:
                    bucket[index]=(priority,value)
                elif priority==prev[0] and value!=prev[1]:
                    bucket[index]=(priority,None)
    result=[]
    for (stamp,acc,form),obs in sorted(filings.items()):
        parts=[]
        for (end,n,field),(order,val) in sorted(obs.items()):
            if val is not None:
                parts.append([end,n,field,order,val])
        if parts:
            result.append([stamp,acc,form,parts])
    return result


def parse_file(path):
    with gzip.open(path,'rb') as f:
        raw=json.load(f)
    cik=int(raw['cik'])
    result=reduce_company(raw)
    return json.dumps([cik,raw.get('entityName',''),result],separators=(',',':'))+'\n'


def compress(root, ids, dest):
    if not root.is_dir():
        raise FileNotFoundError(f'Missing raw folder {root}. Use --fetch for a new collection.')
    files=[root/f'CIK{c:010d}.json.gz' for c in sorted(set(ids)) if c]
    present=[p for p in files if p.exists()]
    # Keep the verified cache when a refresh only retrieves a subset of issuers.
    if dest.exists():
        with gzip.open(dest,'rt') as stream:
            old={int(json.loads(line)[0]) for line in stream}
        missing=old-{int(p.name[3:13]) for p in present}
        if missing:
            raise ValueError(f'Cannot refresh, {len(missing)} previously observed issuer histories missing')
    if not present:
        raise ValueError('No CompanyFacts files found')
    temp=dest.with_suffix('.tmp')
    with Pool(3) as pool, gzip.open(temp,'wt',compresslevel=4) as out:
        for i,row in enumerate(pool.imap(parse_file,present,chunksize=4),1):
            out.write(row)
            if i%100==0:print(i,'issuers normalized',flush=True)
    temp.replace(dest)
    print('Archived',len(present),'out of',len(files),'issuer histories',flush=True)

NAN = float('nan')


def ratio(a,b):
    return a/b if b>0 else NAN


def difference(now,then,earnings=False):
    # A symmetric denominator is bounded even on a transition through zero.
    if earnings:
        return ratio(2*(now-then),abs(now)+abs(then))
    return ratio(now,then)-1


def compute(state,period,float_day,filing,accession,form):
    """Compute features from facts that have already been disclosed."""
    def get(q,quarters,field):
        return periods[q].get((quarters,field),NAN)

    def quarter(q,field):
        current=periods[q]
        if (1,field) in current:
            return current[(1,field)]
        for n in (4,3,2):
            if (n,field) in current:
                return current[(n,field)]-get(q+1,n-1,field)
        return NAN

    def trailing(field):
        # End of fiscal year, or most recent FY + YTD - corresponding prior YTD.
        current=periods[0]
        if (4,field) in current:
            return current[(4,field)]
        for n in (3,2,1):
            if (n,field) in current and (4,field) in periods[n] and (n,field) in periods[4]:
                return current[(n,field)]+get(n,4,field)-get(4,n,field)
        return sum(quarter(q,field) for q in range(4))

    # Match reporting dates, never the quarter number assigned in today's frame.
    periods=[]
    recent=[d for d in state if 0<=period-d<600 and len(state[d])>0]
    for q in range(7):
        target=period-round(q*365.25/4)
        closest=min(recent,key=lambda d:abs(target-d))
        periods.append(state[closest] if abs(closest-target)<=17 else {})

    def growth(q,field):
        return difference(quarter(q,field),quarter(q+4,field),field=='income')

    sales,ni,op,cfo=[trailing(f) for f in ('sales','income','operating','cashflow')]
    assets,equity,liabilities,cash=[get(0,0,f) for f in ('assets','equity','liabilities','cash')]
    if not np.isfinite(liabilities) and np.isfinite(equity):
        liabilities=assets-equity
    float_usd=state[float_day][0,'float'] if float_day else NAN
    syoy,eyoy=growth(0,'sales'),growth(0,'income')
    return {
        '_assets':assets, '_float':float_usd,
        'filing_date':filing, 'accession':accession, 'form':form,
        'period_end':date.fromordinal(period).isoformat(),
        'float_date':date.fromordinal(float_day).isoformat() if float_day else None,
        'f_sales_yoy':syoy,'f_sales_accel':syoy-growth(1,'sales'),
        'f_earnings_yoy':eyoy,'f_earnings_accel':eyoy-growth(1,'income'),
        'f_roa':ratio(ni,assets), 'f_operating_margin':ratio(op,sales),
        'f_leverage':ratio(liabilities,assets),'f_cash_assets':ratio(cash,assets),
        'f_asset_growth':difference(assets,get(4,0,'assets')),
        'f_cashflow_assets':ratio(cfo,assets), 'f_accruals':ratio(ni-cfo,assets),
        'v_book_float':ratio(equity,float_usd),'v_earnings_float':ratio(ni,float_usd),
        'v_sales_float':ratio(sales,float_usd),'v_cashflow_float':ratio(cfo,float_usd),
    }


def events(rows):
    """As-filed replay. Amendments and comparative figures affect later dates only."""
    state=defaultdict(dict)
    float_day=period=0
    last=('', '')
    for filed,acc,form,parts in rows:
        if (filed, acc)<last:
            raise ValueError('Unsorted accession history')
        last=(filed, acc)
        for end,n,key,priority,value in parts:
            end=day(end)
            if end>day(filed):
                raise ValueError('Fact after filing date')
            state[end][n,key]=value
            if key=='float':
                float_day=max(float_day,end)
            elif key in ('assets','income','sales'):
                period=max(period,end)
        if not period or day(filed)-period>STALE:
            continue
        yield compute(state,period,float_day,filed,acc,form)


def load_events(path):
    records=[]
    audit=[]
    with gzip.open(path,'rt') as stream:
        for line in stream:
            cik,name,rows=json.loads(line)
            for row in events(rows):
                records.append(dict(cik=cik,**row))
            audit.append({'cik':cik,'issuer':name,'accessions':len(rows),
                          'first':rows[0][0] if rows else None,'last':rows[-1][0] if rows else None})
    return pd.DataFrame(records),pd.DataFrame(audit)


def map_ciks(members,ids):
    if members.duplicated(['date','ticker']).any():
        raise ValueError('Repeated decision')
    panel=members[['date','ticker']].merge(ids[['ticker','start','end','cik']],on='ticker',how='left')
    panel=panel[(panel.start<=panel.date) & (panel.date<panel.end.replace('','9999').fillna('9999'))]
    if panel.duplicated(['date','ticker']).any():
        raise ValueError('Overlapping company CIK mappings')
    panel=members[['date','ticker']].merge(panel[['date','ticker','cik']],how='left',on=['date','ticker'])
    panel['cik']=panel.cik.fillna(0).astype(int)
    return panel


def join_panel(members,ids,observations):
    panel=map_ciks(members,ids)
    panel['cutoff']=pd.to_datetime(panel.date)-pd.Timedelta(days=LAG)
    obs=observations.assign(filed=pd.to_datetime(observations.filing_date))
    # Later same-day accessions are ordered lexically in the normalized file.
    out=pd.merge_asof(panel.sort_values('cutoff'),obs.sort_values('filed',kind='stable'),
                      by='cik',left_on='cutoff',right_on='filed',direction='backward')
    dates=pd.to_datetime(out.date)
    age=(dates-pd.to_datetime(out.period_end)).dt.days
    out['f_filing_age']=(dates-out.filed).dt.days
    out['v_float_age']=(dates-pd.to_datetime(out.float_date)).dt.days
    stale=~age.between(0,STALE)
    out.loc[stale,[c for c in out if c not in ('date','ticker','cik','cutoff')]]=np.nan
    out.loc[~out.v_float_age.between(0,FLOAT_AGE),[c for c in out if c.startswith('v_')]+['float_date']]=np.nan
    if (out.filed>out.cutoff).any():
        raise ValueError('Look-ahead in SEC join')
    if len(out)!=len(members):
        raise ValueError('Membership coverage changed')
    return out.drop(columns=['cutoff','filed']).sort_values(['date','ticker'])


def screen(obs):
    """Drop ratios undermined by implausible XBRL units instead of scaling guesses."""
    cols=['f_roa','f_asset_growth','f_leverage','f_cash_assets','f_cashflow_assets','f_accruals']
    obs.loc[obs._assets<10_000_000,cols]=np.nan
    value=[c for c in obs if c.startswith('v_')]
    obs.loc[obs._float<10_000_000,value+['float_date']]=np.nan
    # Fixed magnitudes, specified independently of any return or future cross-section.
    bounds={'f_asset_growth':20,'f_leverage':6,'f_cashflow_assets':3,'f_roa':3,
            'f_accruals':3,'f_operating_margin':3,'f_sales_yoy':20,'f_sales_accel':20,
            'v_earnings_float':5,'v_cashflow_float':5,'v_book_float':20,'v_sales_float':60}
    for col,bound in bounds.items():
        obs.loc[obs[col].abs()>bound,col]=np.nan
    obs.loc[obs.f_sales_yoy<-1,'f_sales_yoy']=np.nan
    obs.loc[obs.v_sales_float<0,'v_sales_float']=np.nan
    return obs.drop(columns=['_assets','_float'])


def build(data=DATA):
    members=pd.read_csv(data/'members.csv',usecols=['date','ticker'],keep_default_na=False)
    ids=pd.read_csv(data/'fund_ids.csv',keep_default_na=False)
    obs,audit=load_events(data/'fund_accessions.jsonl.gz')
    audit.to_csv(data/'fund_audit.csv',index=False)
    print(len(obs),'events',len(audit),'issuers',audit.accessions.sum(),'filings',flush=True)
    table=join_panel(members,ids,screen(obs))
    cols=['filing_date']+[c for c in table if c.startswith(('f_','v_'))]
    coverage=table[cols].notna().groupby(table.date.str[:4]).mean()
    coverage['rows']=table.groupby(table.date.str[:4]).size()
    coverage.to_csv(data/'fund_coverage.csv',float_format='%.5f',index_label='year')
    tmp=data/'fundamentals.tmp'
    table.to_csv(tmp,index=False,float_format='%.8g',compression={'method':'gzip','mtime':0,'compresslevel':4})
    tmp.replace(data/'fundamentals.csv.gz')
    print(table[cols].notna().mean().round(4))
    print(coverage[['rows','filing_date','f_sales_yoy','f_roa','v_earnings_float']].round(3))


if __name__=='__main__':
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('--raw',type=Path,help='Rebuild compact accession cache using SEC CompanyFacts files in this folder')
    args.add_argument('--fetch',action='store_true',help='Download missing source histories into --raw')
    opt=args.parse_args()
    if opt.fetch and not opt.raw:
        args.error('--fetch requires --raw')
    if opt.raw:
        ciks=pd.read_csv(DATA/'fund_ids.csv').cik
        if opt.fetch:
            download(ciks[ciks>0],opt.raw)
        compress(opt.raw,ciks,DATA/'fund_accessions.jsonl.gz')
    build()
