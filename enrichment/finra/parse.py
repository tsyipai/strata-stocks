"""Validate both FINRA layouts. ShortVolume already includes ShortExemptVolume."""
from math import isfinite
from datetime import datetime
from .fetch import BOARD,digest,url,require,clock

H1='Date|Symbol|ShortVolume|TotalVolume|Market'
H2='Date|Symbol|ShortVolume|ShortExemptVolume|TotalVolume|Market'
CLASS={'BRK/B':'BRK.B','BF/B':'BF.B'}

def metadata(meta,raw):
    require(url(meta['file'],meta['tradeDate'])==meta['url'],'Source mismatch')
    start,received=[datetime.fromisoformat(meta[k]) for k in ('started','received')]
    require(start.utcoffset() is not None and received.utcoffset() is not None and
            start<=received<=datetime.fromisoformat(clock()),'Retrieval clock')
    require(meta['bytes']==len(raw) and meta['sha256']==digest(raw),'Changed FINRA bytes')

def parse(raw,kind,day):
    rows=raw.decode('ascii').splitlines()
    have_exempt=day>='2011-02-28'
    key=day.replace('-','')
    require(len(rows)>=2 and rows[0]==(H2 if have_exempt else H1),'Wrong header')
    require(rows[-1].isdigit() and int(rows[-1])==len(rows)-2,'Wrong trailer')
    allowed=set(BOARD[kind].split(','))
    out={}
    n=6 if have_exempt else 5
    for r in rows[1:-1]:
        row=r.split('|')
        require(len(row)==n and row[0]==key,'Fields or date mismatch')
        sym=CLASS.get(row[1],row[1])
        require(sym and sym.strip()==sym and sym not in out,'Repeated or missing ticker '+sym)
        short,total=float(row[2]),float(row[-2])
        exempt=float(row[3]) if have_exempt else None
        require(0<=short<=total and isfinite(total) and (exempt is None or 0<=exempt<=short),'Bad share volume')
        markets=row[-1]
        parts=markets.split(',')
        require(set(parts)<=allowed and len(set(parts))==len(parts),'Unexpected reporting market')
        out[sym]=(short,total,exempt,markets)
    return out

def extract(raw,kind,day,tickers):
    data=parse(raw,kind,day)
    out=[]
    for t in tickers:
        short,total,exempt,markets=data.get(t,(None,)*4)
        out.append(dict(ticker=t,ratio=short/total if total else None,total=total,short=short,
                        exempt=exempt,markets=markets))
    return out
