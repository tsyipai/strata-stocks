"""Independent verification using retained per-underlying volumes and historical identities."""
from collections import defaultdict
from datetime import date,datetime,timezone
from math import log1p,isclose
import json
import pandas as pd
from lab.identity import crosswalk,security_class
from .fetch import HERE,ROOT,PRICES,INPUT,CROSS,REPORTS,digest,require,url

def audit(raw=False):
    m=json.loads((HERE/'manifest.json').read_bytes())
    for grouped,folder in [('inputs',ROOT),('outputs',HERE)]:
        for k,h in m[grouped].items():require(digest((folder/k).read_bytes())==h,k+' changed')
    files=pd.read_csv(HERE/'sources.csv',keep_default_na=False,dtype='str')
    require(files.period.tolist()==REPORTS,'File roster')
    for row in files.itertuples():
        require(row.url==url(row.period) and len(row.sha256)==64,'Bad file URL')
        require(datetime.fromisoformat(row.started)<=datetime.fromisoformat(row.received)<=datetime.now(timezone.utc),'Capture clock')
    ledger=pd.read_parquet(HERE/'volumes.parquet')
    require(not ledger.duplicated(['month','ticker']).any() and ledger.volume.ge(0).all(),'Invalid observation')
    vols={(r.ticker,r.month):int(r.volume) for r in ledger.itertuples()}
    px=pd.read_parquet(PRICES,columns=['SPY']).dropna()
    days=defaultdict(list)
    for t in px.index:days[t[:7]].append(t)
    months=sorted(days)
    membership=defaultdict(list)
    for t,a,b,c,issuer in crosswalk().itertuples(index=False,name=None):
        membership[t].append((a,b or '9999-12-31',issuer))
    def observation(k,sec,start,ym):
        first,last=days[ym][0],days[ym][-1]
        if start>first:return 'pre-membership',None,None
        n=vols.get((k,ym))
        seq=[issuer for a,b,issuer in membership[k] if a<=first and b>last]
        if n is None or len(seq)!=1:return 'unmatched',None,None
        x=security_class(k,first)
        if x!=security_class(k,last):return 'unmatched',None,None
        if seq[0]+':'+x!=sec:return 'security transition',None,None
        if n<=0:return 'no activity',None,None
        return 'observed',n,log1p(n/len(days[ym]))
    old=pd.read_parquet(INPUT,columns=['date','ticker','start_date','security'])
    old=old[old.date>='2010-12'].reset_index(drop=True)
    p=pd.read_parquet(HERE/'panel.parquet')
    require(len(p)==88090 and p[['date','ticker']].equals(old[['date','ticker']]),'Signal keys')
    lag=[]
    for row,expected in zip(old.itertuples(),p.itertuples(),strict=True):
        idx=months.index(row.date[:7])
        prior=months[idx-1]
        require(days[prior][-1]==expected.options_asof and len(days[prior])==expected.options_sessions,'Wrong calendar')
        lag.append((date.fromisoformat(row.date)-date.fromisoformat(expected.options_asof)).days)
        obs=[observation(row.ticker,row.security,row.start_date,months[idx-i]) for i in range(1,8)]
        status,count,value=obs[0]
        require(status==expected.options_status,'Status mismatch')
        require(pd.isna(expected.options_volume) if count is None else int(expected.options_volume)==count,'Volume mismatch')
        require(pd.isna(expected.options_log_adv) if value is None else isclose(value,expected.options_log_adv,abs_tol=1e-12),'ADV mismatch')
        if any(v is None for _,_,v in obs):
            require(pd.isna(expected.options_surge),'Unexpected trailing history')
        else:
            change=value-sum(v for _,_,v in obs[1:])/6
            require(isclose(change,expected.options_surge,abs_tol=1e-12),'Trend mismatch')
    require(min(lag)>=20,'Insufficient data lag')
    if raw:
        from .build import assemble
        _,manifest=assemble()
        require(manifest==m,'Raw archives mismatch')
    return dict(rows=len(p),observed=int(p.options_log_adv.count()),withTrend=int(p.options_surge.count()),
                minimumLag=min(lag),maximumLag=max(lag),observations=len(vols),rawChecked=raw)

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--archives',action='store_true')
    print(json.dumps(audit(parser.parse_args().archives),indent=2))
