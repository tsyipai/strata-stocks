"""Timestamped official releases and ticker-tagged headlines, independent of orders."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from email.utils import parsedate_to_datetime
from urllib.parse import urlparse
import csv,fcntl,gzip,json,time
from observatory.parse import instant,valid,xml,UTC
from observatory.run import encode,put,digest,WATCH
from forward27.prices import last_session
from .official import BASE,ROOT,utc,links,download,store_raw,raw_bytes,parse,select,CBOE

DIR=BASE/'daily'
PUBLISHED=DIR/'latest.json'
SNAPS=DIR/'snapshots'
EVIDENCE=DIR/'objects'
ROSTER=ROOT/'lab/paper/inputs/roster.csv'
with ROSTER.open() as f:MEMBERS={r['ticker'] for r in csv.DictReader(f)}
NEWS={
    'BEA':'https://www.bea.gov/rss/rss.xml',
    'Federal Reserve speeches':'https://www.federalreserve.gov/feeds/speeches.xml',
    'GlobeNewswire':'https://www.globenewswire.com/RssFeed/subjectcode/13-Earnings%20Releases%20and%20Operating%20Results/feedTitle/GlobeNewswire%20-%20Earnings%20Releases%20and%20Operating%20Results',
    **{'Nasdaq '+s:'https://www.nasdaq.com/feed/rssoutbound?symbol='+s for s in WATCH}}
def sources(session):return {**links(int(session[:4])),**NEWS}

def headlines(key,body,received):
    root=xml(body)
    valid(root.tag=='rss' and root.find('channel') is not None,'Invalid feed')
    nasdaq=key.startswith('Nasdaq ')
    if nasdaq:
        ticker=key.split()[1]
        valid(root.findtext('channel/title','').strip().upper()==ticker+' FEED','Wrong ticker feed')
    result=[]
    for node in root.findall('./channel/item'):
        title=' '.join(node.findtext('title','').split())
        url=node.findtext('link','').strip()
        target=urlparse(url)
        if not title or len(title)>400 or target.scheme!='https' or not target.hostname:continue
        try:stamp=parsedate_to_datetime(node.findtext('pubDate',''))
        except (ValueError,TypeError,OverflowError):continue
        if stamp.tzinfo is None or not received-timedelta(days=14)<=stamp<=received:continue
        tags=set()
        if nasdaq:
            raw=node.findtext('{http://nasdaq.com/reference/feeds/1.0}tickers','')
            tags={s.strip().upper() for s in raw.split(',')}
            if ticker not in tags:continue
        if key=='GlobeNewswire':
            for cat in node.findall('category'):
                if cat.attrib.get('domain','').endswith('/rss/stock'):
                    exchange,_,sym=(cat.text or '').upper().partition(':')
                    if exchange in ('NASDAQ','NYSE','NYSE AMERICAN'):tags.add(sym.strip())
            if not tags.intersection(MEMBERS):continue
        name='Nasdaq' if nasdaq else key
        byline=' '.join(node.findtext('{*}creator','').split())[:90]
        result.append(dict(source=name,publisher=byline,url=url,title=title,tickers=sorted(MEMBERS & tags),
                           published=stamp.astimezone(UTC).isoformat()))
    return sorted(result,key=lambda r:(r['published'],r['url']),reverse=True)

def load_row(key,body,session,received):
    if key in NEWS:return headlines(key,body,received)
    values=parse(key,body,int(session[:4]))
    d,v=select(values,session)
    return [dict(date=d,key=k,value=n,source='Treasury' if key=='UST' else 'Cboe' if key in CBOE else 'NY Fed',
                unit='index' if key in CBOE else '%') for k,n in v.items()]

def retrieve(pair,session):
    key,url=pair
    try:
        body,info=download(url)
        records=load_row(key,body,session,instant(info['received']))
        if key in NEWS:
            info['responseHash']=info['sha256']
            body=encode(records)
            info['sha256']=digest(body)
        store_raw(EVIDENCE,info,body)
        return dict(key=key,rows=records,**info)
    except Exception as ex:
        return dict(key=key,url=url,received=utc().isoformat(),rows=[],error=type(ex).__name__+' '+str(ex)[:110])
    finally:
        if key in NEWS:time.sleep(.45)

def check_snap(s,deep):
    at=instant(s['asOf'])
    start=instant(s['started'])
    valid(start<=at<=utc() and s['session']==last_session(start),'Bad capture time')
    requested=sources(s['session'])
    valid([(r['key'],r['url']) for r in s['sources']]==list(requested.items()),'Changed source list')
    valid(s['roster']==digest(ROSTER.read_bytes()),'Roster changed')
    for r in s['sources']:
        key=r['key']
        rec=instant(r['received'])
        valid(start<=rec<=at,'Invalid receipt time')
        if 'error' in r:
            valid(not r['rows'] and 'sha256' not in r,'Error contains data')
            continue
        valid(start<=instant(r['started'])<=rec,'Invalid download clock')
        if key in NEWS:
            for row in r['rows']:
                valid(rec-timedelta(days=14)<=instant(row['published'])<=rec,'Out-of-window news')
                valid(set(row['tickers'])<=MEMBERS,'Unknown ticker')
                if key.startswith('Nasdaq '):valid(key.split()[1] in row['tickers'],'Untagged ticker')
        if deep:
            raw=raw_bytes(EVIDENCE,r)
            rows=json.loads(raw) if key in NEWS else load_row(key,raw,s['session'],rec)
            valid(encode(rows)==encode(r['rows']),'Evidence mismatch')

def read_chain(deep=False,cutoff=None):
    last=chain=None
    seen={}
    files=sorted(SNAPS.glob('*.json.gz'))
    for f in files:
        body=gzip.decompress(f.read_bytes())
        s=json.loads(body)
        if cutoff is not None and instant(s['asOf'])>cutoff:break
        valid(s['previous']==chain and (not last or last['asOf']<s['started']),'Broken snapshot chain')
        if deep:check_snap(s,True)
        for item in s['sources']:
            if item['key'] in NEWS:
                for row in item['rows']:
                    seen.setdefault(digest(encode(row)),s['asOf'])
        chain=digest(body)
        last=s
    if last and not deep:check_snap(last,True)
    return last,chain,seen

def summarize(s,chain,seen):
    valid(s,'No verified snapshot at this time')
    news={}
    numbers=[]
    issues=[]
    feeds=[]
    for r in s['sources']:
        key=r['key']
        feeds.append(dict(key=key,rows=len(r['rows']),url=r['url'],received=r['received'],ok='error' not in r))
        if 'error' in r:issues.append(key+' failed. '+r['error'])
        for row in r['rows']:
            if key in NEWS:
                news.setdefault(row['url'],dict(**row,firstSeen=seen[digest(encode(row))],received=r['received']))
            else:
                numbers.append(dict(**row,received=r['received'],url=r['url']))
                if key in CBOE and row['date']!=s['session']:issues.append('Delayed '+key+' observation.')
    return dict(asOf=s['asOf'],snapshot=chain,session=s['session'],feeds=feeds,observations=numbers,
                news=sorted(news.values(),key=lambda x:x['published'],reverse=True),warnings=issues)

def asof(cutoff):
    limit=instant(cutoff)
    valid(limit<=utc(),'Future cutoff')
    return summarize(*read_chain(cutoff=limit))

def run(action):
    last,chain,seen=read_chain(deep=action=='audit')
    if action=='collect':
        start=utc()
        valid(not last or instant(last['asOf'])<start,'Clock regression')
        valid(start.year<=2027,'Update the market calendar first')
        session=last_session(start)
        with ThreadPoolExecutor(max_workers=2) as workers:
            results=list(workers.map(lambda pair:retrieve(pair,session),sources(session).items()))
        s=dict(previous=chain,sources=results,session=session,started=start.isoformat(),
               asOf=utc().isoformat(),roster=digest(ROSTER.read_bytes()))
        check_snap(s,True)
        put(SNAPS/(start.strftime('%Y%m%dT%H%M%S%fZ')+'.json.gz'),gzip.compress(encode(s),mtime=0))
        last,chain,seen=read_chain()
    output=summarize(last,chain,seen)
    if action in ('collect','publish'):put(PUBLISHED,encode(output),True)
    valid(encode(output)==PUBLISHED.read_bytes(),'Daily archive differs from published file')
    return dict(asOf=output['asOf'],snapshot=chain,session=output['session'],observations=len(output['observations']),
                headlines=len(output['news']),feeds=len(output['feeds']),warnings=output['warnings'])

if __name__=='__main__':
    import argparse
    cli=argparse.ArgumentParser()
    cli.add_argument('action',choices=['collect','publish','audit','check'])
    DIR.mkdir(exist_ok=True)
    with (DIR/'.lock').open('a') as f:
        fcntl.flock(f,fcntl.LOCK_EX)
        print(json.dumps(run(cli.parse_args().action)))

