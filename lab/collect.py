"""Download, cache and audit one source per symbol. Run in small batches."""
import argparse, json, time, urllib.request, urllib.error, urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import pandas as pd
from lab.universe import D

MACRO = ['^VIX','^TNX','^IRX','TLT','HYG','LQD','GLD','IWM','USO','SPY','QQQ']
def fetch(src,ticker,cache,span='20y'):
    dest=cache/(ticker+'.json')
    if dest.exists(): return
    key=urllib.parse.quote(ticker.replace('.','-'))
    url = ('https://query1.finance.yahoo.com/v8/finance/chart/'+key+'?range='+span+'&interval=1d'
           if src=='yahoo' else 'https://stockanalysis.com/api/symbol/s/'+key+'/history?range=Max')
    for _ in range(2):
        try:
            req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0 (compatible; portfolio research app)'})
            with urllib.request.urlopen(req,timeout=25) as r:
                b=r.read()
            json.loads(b)
            dest.write_bytes(b)
            print(ticker,len(b),flush=True)
            return
        except Exception as e:
            print(ticker,'error',e,flush=True)
            if getattr(e,'code',None) in [404,403,429]:return
            time.sleep(2)
def main():
    p=argparse.ArgumentParser()
    p.add_argument('cache',type=Path)
    p.add_argument('symbols',nargs='*')
    p.add_argument('--source',choices=['yahoo','stockanalysis'],default='yahoo')
    a=p.parse_args()
    c=a.cache/a.source
    c.mkdir(exist_ok=True,parents=True)
    m=pd.read_csv(D/'members.csv')
    syms=a.symbols or MACRO+list(m.groupby('ticker').date.max().sort_values(ascending=False).index)
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda t:fetch(a.source,t,c),syms))
if __name__=='__main__':main()
