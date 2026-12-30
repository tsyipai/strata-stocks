"""Extract archived histories from the Nasdaq/Quandl WIKI dump in legacy.py."""
import sys
import zipfile
from pathlib import Path
from lab.universe import D

def extract(path,dest):
    import pandas as pd
    symbols={s.encode() for s in pd.read_csv(D/'members.csv').ticker.str.replace('.','_',regex=False)}
    with zipfile.ZipFile(path) as z, z.open('WIKI_PRICES.csv') as stream, dest.open('wb') as out:
        out.write(b'ticker,date,adjusted\n')
        next(stream)
        for b in stream:
            t,day,row=b.split(b',',2)
            if t in symbols and day>=b'2008-01-01':
                out.write(t+b','+day+b','+row.rsplit(b',',2)[1]+b'\n')
if __name__=='__main__':extract(sys.argv[1],Path(sys.argv[2]))
