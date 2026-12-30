"""Verify the separate, post-lock sensitivity. No historical orders or prices are changed."""
from pathlib import Path
from decimal import Decimal as N
from datetime import date
import csv, hashlib, gzip, html, io, json, re, sys
from zipfile import ZipFile
from .overlay import HERE, require

def amounts():
    docs={}
    for key,m in json.loads((HERE/'audit_sources.json').read_text()).items():
        data=gzip.decompress((HERE/'addendum'/('audit_'+key+'.gz')).read_bytes())
        require(hashlib.sha256(data).hexdigest()==m['sha256'],'Additional source changed')
        docs[key]=' '.join(html.unescape(re.sub('<[^<>]+>',' ',data.decode(errors='replace'))).split())
    for key,terms in dict(srcwec2_71=['$0.007234 per share per day','May 30, 2015','including the day prior'],
          srcteg=['On June 29, 2015','1.128','$18.58 in cash'],
          wec_dec=['Wisconsin Energy shareholders of record at the close of business on the day preceding','Aug. 14, 2015'],
          wec1_305=['$0.2067 45 days through June 28, 2015'],ksu2=['April 2020','March 2020','$130.55','$127.18']).items():
        for term in terms:require(term in docs[key],'Missing term '+term)
    quoted=list(csv.DictReader((HERE/'audit_prices.csv').open()))
    require(all(float(r['volume'])>0 and N(r['split'])==1 for r in quoted),'Invalid stock observation')
    p={(r['ticker'],r['date']):N(r['close']) for r in quoted}
    require(len(p)==len(quoted)==24,'Quote count')
    div=list(csv.DictReader((HERE/'audit_dividends.csv').open()))
    require(len(div)==4 and not any('2020-03-31'<r['date']<='2020-04-30' for r in div),'Inspect distributions')
    days=(date(2015,6,29)-date(2015,5,30)).days
    require(days==30,'Dividend period')
    proceeds=N('18.58')+N('1.128')*p['WEC','2015-06-30']+days*N('.007234')
    return [('TEG','2015-05-29','2015-06-30',proceeds/p['TEG','2015-05-29']-1),
            ('KSU','2020-03-31','2020-04-30',p['KSU','2020-04-30']/p['KSU','2020-03-31']-1)]

def verify_archives(qu,ta):
    manifest=json.loads((HERE/'sources.json').read_text())
    for label,path in [('qu.zip',qu),('tsaustin.zip',ta)]:
        with open(path,'rb') as f:
            require(hashlib.file_digest(f,'sha256').hexdigest()==manifest[label]['sha256'],'Wrong public archive')
    with ZipFile(qu).open('WIKI_PRICES.csv') as f:
        rows=[[r[1],r[0],r[5],r[6],r[8]] for line in f if line.startswith((b'TEG,2015-05-29,',b'WEC,2015-06-30,')) for r in [line.decode().split(',')]]
    with ZipFile(ta) as z:
        with z.open('stocks_latest/stock_prices_latest.csv') as f:
            rows.extend([r[1],r[0],r[5],r[7],r[8]] for line in f if line.startswith((b'"KSU","2020-03-31"',b'"KSU","2020-04-')) for r in csv.reader([line.decode()]))
        with z.open('stocks_latest/dividends_latest.csv') as f:
            ds=sorted(r.decode().rstrip() for r in f if r.startswith(b'"KSU","2020-'))
    require(sorted(rows)==list(csv.reader((HERE/'audit_prices.csv').open()))[1:],'Additional price discrepancy')
    require(ds==(HERE/'audit_dividends.csv').read_text().splitlines()[1:],'Dividend discrepancy')

if __name__=='__main__':
    if len(sys.argv)>1:verify_archives(*sys.argv[1:])
    s=io.StringIO()
    w=csv.writer(s,lineterminator='\n')
    w.writerow(['ticker','entry','end','gross'])
    w.writerows(amounts())
    path=HERE/'audit_extra.csv'
    if path.exists():require(path.read_text()==s.getvalue(),'Changed extra endpoints')
    else:path.write_text(s.getvalue())
    print(s.getvalue())
