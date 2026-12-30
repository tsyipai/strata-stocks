"""Strict adapters. Event time and the collector's knowledge time are different clocks."""
import csv,io,json,math,re
from datetime import datetime,date,timezone,timedelta
from email.utils import parsedate_to_datetime
from urllib.parse import urlparse
import xml.etree.ElementTree as ET
from forward27.prices import NY,HALF,sessions

UTC=timezone.utc
MACRO={'UNRATE':'%','CPIAUCSL':'index 1982–84','PAYEMS':'thousands','INDPRO':'index 2017','DGS10':'%','DGS2':'%','DFF':'%'}
FORMS={'8-K','8-K/A','10-Q','10-Q/A','10-K','10-K/A','4','4/A'}
POS=set('beat beats tops gains gain grows raises climbs rallies rally rises rise rising jumps upgrade rebound rebounds higher surge surges record bullish growth stronger profit profits'.split())
NEG=set('miss misses loss losses falls fall falling slumps cuts cut drops drop plunges downgrade lower decline declining declines down weaker slump layoffs lawsuit bankruptcy bearish'.split())

def valid(v,msg):
    if not v:raise ValueError(msg)

def numeric(x):
    f=float(x)
    valid(math.isfinite(f),'Nonfinite number')
    return f

def day(s):
    valid(date.fromisoformat(s).isoformat()==s,'Invalid date')
    return s

def instant(s):
    t=datetime.fromisoformat(s)
    valid(t.tzinfo is not None,'Ambiguous publication time')
    return t.astimezone(UTC)

def quote(ticker,raw,received,session):
    charts=json.loads(raw)['chart']
    valid(not charts['error'] and len(charts['result'])==1,'Ambiguous returned symbol')
    c=charts['result'][0]
    m=c['meta']
    valid(m['symbol']==ticker.replace('.','-') and m['currency']=='USD' and m['dataGranularity']=='1d','Unexpected quote metadata')
    times=[datetime.fromtimestamp(s,NY).date().isoformat() for s in c['timestamp']]
    last=datetime.fromtimestamp(m['regularMarketTime'],NY)
    valid(last<=received,'Quote clock ahead of receipt')
    valid(times==sorted(set(times)),'Nonunique daily bars')
    cash=c['indicators']['quote'][0]['close']
    adj=c['indicators']['adjclose'][0]['adjclose']
    valid(len(cash)==len(times)==len(adj),'Incomplete returned arrays')
    current,prior=session,sessions((date.fromisoformat(session)-timedelta(days=12)).isoformat(),session)[-2]
    valid(current in times and prior in times and last.date().isoformat()>=current,'Missing scheduled close')
    j=times.index(current)
    i=times.index(prior)
    close=numeric(cash[j])
    prev,now=numeric(adj[i]),numeric(adj[j])
    valid(close>0 and prev>0 and now>0,'Invalid quote')
    if last.date().isoformat()==current:
        hour=13 if current in HALF else 15 if ticker in ('^IRX','^TNX') else 16
        valid((last.hour,last.minute)>=(hour-1,59),'Intraday quote')
        valid(abs(close-numeric(m['regularMarketPrice']))<.03,'Unconfirmed close')
    return [dict(ticker=ticker,date=current,close=close,change=now/prev-1,adjusted=now,previous=prev)]

def macro(key,raw,received):
    rows=csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
    valid(rows.fieldnames==['observation_date',key],'Unexpected FRED fields')
    cutoff=received.astimezone(NY).date().isoformat()
    a=[(day(r['observation_date']),numeric(r[key])) for r in rows if r[key] not in ('','.') and r['observation_date']<=cutoff]
    valid(len(a)>=2 and [x[0] for x in a]==sorted(set(x[0] for x in a)),'Invalid dated macro observations')
    return [dict(series=key,date=a[-1][0],value=a[-1][1],unit=MACRO[key],prior=a[-2][1],priorDate=a[-2][0])]

def tone(s):
    tokens=re.findall(r'[a-z]+',s.lower())
    total=sum(int(w in POS)-int(w in NEG) for w in tokens)
    return max(-1,min(1,total))

def xml(raw):
    valid(b'<!ENTITY' not in raw.upper() and b'<!DOCTYPE' not in raw.upper(),'Document types not accepted')
    return ET.fromstring(raw)

def news(key,raw,received):
    items=[]
    for r in xml(raw).findall('./channel/item'):
        title=' '.join((r.findtext('title') or '').split())
        url=(r.findtext('link') or '').strip()
        if not title or len(title)>400 or urlparse(url).scheme!='https' or not urlparse(url).hostname:continue
        try:pub=parsedate_to_datetime(r.findtext('pubDate'))
        except (ValueError,TypeError):continue
        if pub.tzinfo is None or pub>received or received-pub>timedelta(days=14):continue
        items.append(dict(title=title,published=pub.astimezone(UTC).isoformat(),url=url,source=key,tone=tone(title)))
    valid(items,'No dated headlines within 14 days')
    return items

def social(raw,received):
    out=[]
    for r in json.loads(raw)['symbols']:
        sym=r['symbol']
        if not re.fullmatch('[A-Z0-9.:-]{1,16}',sym) or not r['trending']:continue
        rank=int(r['rank'])
        if rank<=0:continue
        out.append(dict(ticker=sym,rank=rank,watchers=int(r['watchlist_count'])))
    valid(out,'No trend metadata')
    return sorted(out,key=lambda x:x['rank'])[:20]

def filings(key,cik,raw,received):
    d=json.loads(raw)
    valid(int(d['cik'])==cik,'Issuer mismatch')
    v=d['filings']['recent']
    out=[]
    for form,dt,ts,accession,items,doc in zip(*(v[k] for k in ('form','filingDate','acceptanceDateTime','accessionNumber','items','primaryDocument')),strict=True):
        if form not in FORMS:continue
        filed=day(dt)
        stamp=instant(ts)
        if stamp>received or stamp<received-timedelta(days=40) or filed>received.astimezone(NY).date().isoformat():continue
        valid(re.fullmatch(r'[0-9]{10}-[0-9]{2}-[0-9]{6}',accession),'Bad accession')
        kind='insider' if form.startswith('4') else 'earnings' if form.startswith('8-K') and '2.02' in re.split(r'[, ]+',items) else 'filing'
        path=f"https://www.sec.gov/Archives/edgar/data/{cik}/{accession.replace('-','')}/"
        url=path+accession+'-index.htm'
        rec=dict(ticker=key,date=filed,accepted=stamp.isoformat(),form=form,accession=accession,
                 items=items,kind=kind,url=url)
        if kind=='insider':
            name=doc.split('/')[-1]
            if re.fullmatch(r'[a-zA-Z0-9_.-]+\.xml',name):
                rec['xml']=path+name
        out.append(rec)
    return out

def transactions(key,cik,accession,url,raw,received):
    root=xml(raw)
    valid(root.tag=='ownershipDocument' and root.findtext('documentType') in ('4','4/A'),'Wrong filing type')
    valid(int(root.findtext('issuer/issuerCik'))==cik,'Transaction issuer mismatch')
    out=[]
    for i,row in enumerate(root.findall('nonDerivativeTable/nonDerivativeTransaction')):
        when=day(row.findtext('transactionDate/value'))
        valid(when<=received.astimezone(NY).date().isoformat(),'Future transaction')
        code=row.findtext('transactionCoding/transactionCode')
        side=row.findtext('transactionAmounts/transactionAcquiredDisposedCode/value')
        valid(code and side in ('A','D'),'Bad transaction code')
        action={('P','A'):'purchase',('S','D'):'sale'}.get((code,side),'other')
        shares=numeric(row.findtext('transactionAmounts/transactionShares/value'))
        price=row.findtext('transactionAmounts/transactionPricePerShare/value')
        price=numeric(price) if price else None
        valid(shares>=0 and (price is None or price>=0),'Negative transaction')
        out.append(dict(ticker=key,accession=accession,date=when,code=code,side=side,action=action,
                        line=i,shares=shares,price=price,url=url))
    return out

def parse(task,raw,received,session):
    name,key,url=task['name'],task['key'],task['url']
    if name=='quotes':return quote(key,raw,received,session)
    if name=='news':return news(key,raw,received)
    if name=='macro':return macro(key,raw,received)
    if name=='filings':return filings(key,task['cik'],raw,received)
    if name=='transactions':return transactions(key,task['cik'],task['accession'],url,raw,received)
    if name=='social':return social(raw,received)
    raise ValueError(name)

