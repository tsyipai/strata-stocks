"""Bridge price gaps with dated CC0 snapshots, after checking identity."""
from zipfile import ZipFile
import sys
from pathlib import Path
from urllib.request import urlretrieve
import pandas as pd
from lab.universe import D
from lab.quotes import merge

USE=set('ABMD AES ALXN ANSS AVB CERN CMA COG CTXS CXO DFS DISCA DISCK DISH DRE EA EQR FBHS FLIR FRC GPS HBI HES HFC HOLX INFO IPG IR JNPR K KSU MRO NLSN OGN PBCT PXD QRVO SBNY SEE TECH TGNA VAR WCG WRK XLNX XEC WBD CTRA MKTX CDAY DISH DISCA PARA'.split())
def main(cache):
    p=pd.read_parquet(D/'quotes.parquet')
    audit=pd.read_csv(D/'quote_sources.csv',index_col=0)
    for num in [70,315,1023]:
        path=cache/f'sp{num}.zip'
        if not path.exists():
            urlretrieve('https://www.kaggle.com/api/v1/datasets/download/andrewmvd/sp-500-stocks?datasetVersionNumber='+str(num),path)
        with ZipFile(path) as z, z.open('sp500_stocks.csv') as stream:
            v=pd.read_csv(stream,usecols=['Date','Symbol','Adj Close']).dropna()
        for k,group in v[v.Symbol.isin(USE)].groupby('Symbol'):
            if k=='IR':continue
            other=group.set_index('Date')['Adj Close'].sort_index()
            existing=p[k].dropna()
            if len(other)<253 or not other.index.is_unique:continue
            if existing.empty or other.index[-1]>existing.index[-1]:
                combined=merge(other,existing)
            elif other.index[0]<existing.index[0]:combined=merge(existing,other)
            else:continue
            p[k]=combined.reindex(p.index)
            audit.loc[k,'price_sources']=str(audit.loc[k,'price_sources'])+' + Larxel v'+str(num)
    # No crossing of earlier unrelated or obsolete listings.
    for k,date in [('EVHC','2016-12-02'),('BHF','2017-08-07'),('IR','2020-03-02')]:
        if k!='IR':p.loc[p.index<date,k]=float('nan')
    for k in audit.index:
        audit.loc[k,['first','last','sessions']]=[p[k].first_valid_index(),p[k].last_valid_index(),p[k].count()]
    audit.to_csv(D/'quote_sources.csv')
    print(audit.loc[['FRC','SBNY','HES','DFS','AVB','ANSS','PARA']])
    p.to_parquet(D/'quotes.parquet',compression='zstd')
if __name__=='__main__':main(Path(sys.argv[1]))
