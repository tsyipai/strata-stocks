"""Collect pre-2020 Yahoo prices preserved by Jackson Crow on Kaggle."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import urllib.request,sys
TICKERS="""ABMD ADS AES ALXN ANSS ARNC ATVI AVB BK BHF CA CDAY CERN COG CTLT CTXS CXO DFS DISCA DISCK DISH EA EQR ETFC FI FL FLIR FRC HBI HES HOLX INFO IPG JNPR JWN K KSU LEG LVLT MKTX MMC MRO MXIM MYL NBL NLSN PBCT PDCO PXD QRVO RHT RTN SBNY SEE SIVB SRCL TECH TGNA TIF TWTR UTX VAR VIAC WBA WCG WRK XEC XLNX ZION DRE LUMN CTL CTRA OGN CMCSA CAG CMA CTVA""".split()
def get(t):
    dest=cache/(t+'.csv')
    if dest.exists():return
    try:
        url='https://www.kaggle.com/api/v1/datasets/download/jacksoncrow/stock-market-dataset/stocks%2F'+t+'.csv'
        with urllib.request.urlopen(url,timeout=30) as r:
            b=r.read()
        if b[:2]==b'PK' or b'Adj Close' in b[:120]:
            dest.write_bytes(b)
            print(t,len(b),flush=True)
    except OSError:pass
if __name__=='__main__':
    cache=Path(sys.argv[1])/'bridge'
    cache.mkdir(exist_ok=True)
    with ThreadPoolExecutor(max_workers=3) as pool:list(pool.map(get,TICKERS))
