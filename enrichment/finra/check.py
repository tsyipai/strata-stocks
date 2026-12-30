"""Offline audit of archived facility observations and the lagged historical panel."""
import argparse,json
import pandas as pd
from .fetch import ROOT,HERE,KEYS,digest,require,url,names
from .build import MANIFEST,assemble,schedule

def verify(raw=False):
    head=json.loads(MANIFEST.read_text())
    for folder,section in [(ROOT,'inputs'),(HERE,'outputs')]:
        for file,sha in head[section].items():
            require(digest((folder/file).read_bytes())==sha,file+' changed')
    a=pd.read_csv(HERE/'archives.csv')
    d=pd.read_parquet(HERE/'panel.parquet')
    x=pd.read_parquet(HERE/'observations.parquet')
    s=schedule()
    require(d[KEYS+['finra_date']].equals(s[KEYS+['finra_date']]),'Date or symbol mismatch')
    require(a[['tradeDate','file']].values.tolist()==[[day,k] for day in s.finra_date.unique() for k in names(day)],'Gaps')
    require(all(url(r.file,r.tradeDate)==r.url for r in a.itertuples()),'Provenance')
    require(not x.duplicated(['finra_date','file','ticker']).any(),'Duplicate facility match')
    hits=x.groupby(['finra_date','file']).size()
    require(all(hits[r.tradeDate,r.file]==r.matches for r in a.itertuples()),'Counts')
    eligible=~s.transition & s.finra_date.ge(s.start_date)
    for code,prefix in [('CNMS','finra_cnms_'),('TRF','finra_')]:
        subset=x[x.file.eq('CNMS')==(code=='CNMS')]
        for field in ['total','short']:
            matrix=subset.pivot(index=['finra_date','ticker'],columns='file',values=field)
            values=matrix.sum(axis=1,min_count=1).reindex(pd.MultiIndex.from_frame(d[['finra_date','ticker']]))
            expected=values.reset_index(drop=True).where(eligible)
            require(expected.equals(d[prefix+field]),'Volume mismatch')
        ratio=d[prefix+'short']/d[prefix+'total']
        require(ratio.equals(d[prefix+'ratio']) and ratio.dropna().between(0,1).all(),'Ratio')
    both=d.dropna()
    for field in ('short','total'):
        require(both['finra_cnms_'+field].ge(both['finra_'+field]).all(),'Consolidated check')
    if raw:
        from io import BytesIO
        payload,rebuilt=assemble()
        identity=['tradeDate','file','url','sha256','bytes','records','matches']
        require(pd.read_csv(BytesIO(payload['archives.csv']))[identity].equals(a[identity]),'Archive mismatch')
        for k,h in head['outputs'].items():
            if k!='archives.csv':require(rebuilt['outputs'][k]==h,'Raw replay mismatch')
    return dict(**head['summary'],comparisons=len(both),rawVerified=raw)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--archives',action='store_true')
    print(json.dumps(verify(p.parse_args().archives)))
