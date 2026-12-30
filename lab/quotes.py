"""Join adjusted closes across dated tickers and overlapping historical archives."""
import json,sys,zipfile
from pathlib import Path
import pandas as pd
import numpy as np
from lab.universe import D
from lab.collect import MACRO
ALIASES=dict(x.split(':') for x in """
ABC:COR ANTM:ELV BBT:TFC BK:BNY BLL:BALL CBG:CBRE COH:TPR CTL:LUMN
ERTS:EA FB:META FI:FISV FLT:CPAY FPL:NEE HCN:WELL HRS:LHX JEC:J
KFT:MDLZ KORS:CPRI LB:BBWI LTD:BBWI LUK:JEF MHP:SPGI MHFI:SPGI MMC:MRSH
NLOK:GEN NU:ES PCLN:BKNG PKI:RVTY RE:EG SATS:ECHO SYMC:GEN TMK:GL
UTX:RTX WLP:ELV WLTW:WTW WPO:GHC ZMH:ZBH PEAK:DOC DWDP:DD
BHGE:BKR WAG:WBA HCP:DOC GPS:GAP
""".split())
DENY=set('ACT ADT ANSS APC BBBY BEAM BTU CA CAM CPWR CSRA DV EMC EP FB FII GENZ GR INFO JAVA KG LIFE LO MI MMI MOT NE NFX NU NYX PARA PCL PCLN PCS POM S SATS SBNY SE SHLD SII SLE SPLS STI SUN TE XTO'.split())
SA=set('AES ATVI AVB CMA CTLT CTRA DAY EA FL HBI HOLX IPG JNPR JWN K KVUE LEG MKTX OGN PDCO QRVO SEE SIVB SRCL TECH TGNA TWTR WBA WBD'.split())
BREAKS={'CEG':('2012-03-14','2022-01-01'),'DELL':('2013-10-29','2018-12-20'),
        'DOW':('2017-09-01','2019-04-02'),'DD':('2017-09-01','2019-06-03'),
        'Q':('2011-04-01','2025-11-03'),'SNDK':('2016-05-13','2025-11-28')}

def history(cache):
    quotes={}
    for f in sorted((cache/'yahoo').glob('*.json')):
        v=json.loads(f.read_bytes())['chart']['result'][0]
        if not v.get('timestamp') or f.stem in DENY:continue
        if v['meta'].get('currency')!='USD':continue
        if f.stem not in MACRO and v['meta'].get('instrumentType')!='EQUITY':continue
        vals=v['indicators']['adjclose'][0]['adjclose']
        a=pd.Series(vals,index=pd.to_datetime(v['timestamp'],unit='s').strftime('%Y-%m-%d'),dtype=float).dropna()
        if len(a)>200:quotes[f.stem]=a[~a.index.duplicated(keep='last')].sort_index()
    return quotes

def merge(new,old):
    if new.empty:return old
    if old.empty:return new
    common=new.index.intersection(old.index).sort_values()
    if len(common)<5:
        return pd.concat([old,new]).sort_index() if old.index[-1]<new.index[0] else new
    link=common[0]
    return pd.concat([old.loc[old.index<link]*(new[link]/old[link]),new])

def make(cache):
    base=pd.read_csv(D.parent.parent/'data/adjusted.csv.gz',index_col='date')
    tickers=pd.read_csv(D/'members.csv').ticker.unique()
    y=history(cache)
    wiki=pd.read_csv(cache/'wiki.csv')
    w={k.replace('_','.'):s.set_index('date').adjusted.sort_index() for k,s in wiki.groupby('ticker')}
    bridge={}
    for f in (cache/'bridge').glob('*.csv'):
        if f.stem in ['FI','CTRA']:continue
        z=pd.read_csv(f,compression='zip' if zipfile.is_zipfile(f) else None,index_col=0)
        bridge[f.stem]=z['Adj Close'].dropna().sort_index()
    y['WBA']=base.WBA.dropna()
    for key in ['SPY','QQQ']:y[key]=base[key]
    earlier={}
    for k in SA:
        f=cache/'stockanalysis'/(k+'.json')
        if not f.exists():continue
        v=pd.DataFrame(json.loads(f.read_bytes())['data']).set_index('t')['a'].dropna().sort_index()
        if len(v)>200:earlier[k]=v
    data={}
    audit=[]
    null=pd.Series(dtype=float)
    for k in sorted(set(tickers)|set(MACRO)):
        key=ALIASES.get(k,k)
        a=y.get(key,null)
        origin='Yahoo '+key if not a.empty else ''
        if key in earlier and (a.empty or len(a)<len(earlier[key])):
            a=earlier[key];origin='Stock Analysis '+key
        if k in BREAKS:a=a[a.index>=BREAKS[k][1]]
        if k=='DOW':
            a=pd.concat([y['DD'].loc[:'2017-08-31'],a])
            origin+=' + DD before merger'
        if k=='DD':
            a=pd.concat([base.DD_OLD.dropna(),a])
            origin+=' + DuPont archive'
        if k=='AA':
            a=bridge['ARNC'].loc[:'2016-10-31'];origin='ARNC predecessor'
        if k=='ARNC':
            a=bridge['ARNC'];origin='Arconic March 2020'
        if k=='CB':a=a.loc['2016-01-15':]
        if k=='ACE':
            a=y['CB'];origin='Yahoo CB (ACE predecessor)'
        if k=='IR':
            a=pd.concat([y['TT'].loc[:'2020-02-28'],y['IR'].loc['2020-03-03':]])
            origin='TT predecessor / IR with gap'
        if k=='UA':a=a.loc['2016-12-07':]
        if k in bridge and (a.empty or bridge[k].index[0]<a.index[0]):
            a=merge(a,bridge[k])
            origin+=' + 2020 archive'
        if k in w and k not in ('CB','DD','DOW','UA','IR','AA','ARNC','AGN','GAS','Q','WPI') and (a.empty or w[k].index[0]<a.index[0]):
            b=w[k]
            if k in BREAKS:b=b.loc[b.index<BREAKS[k][0]]
            a=merge(a,b)
            origin+=' + WIKI'
        a=a[~a.index.duplicated(keep='last')].reindex(base.index)
        if k not in MACRO:a=a.where(a>0)
        audit.append([k,origin.strip(' +'),a.first_valid_index(),a.last_valid_index(),a.count()])
        data[k]=a
    df=pd.DataFrame(data)
    pd.DataFrame(audit,columns=['ticker','price_sources','first','last','sessions']).to_csv(D/'quote_sources.csv',index=False)
    df.to_parquet(D/'quotes.parquet',compression='zstd')
    print(df.shape,df[MACRO].count())
    g=df.pct_change(fill_method=None).drop(columns=MACRO)
    print(g.max().nlargest(12),g.min().nsmallest(12))
if __name__=='__main__':make(Path(sys.argv[1]))
