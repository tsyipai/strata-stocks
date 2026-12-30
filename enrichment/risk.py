"""Monthly alignment. Latest-vintage history only."""
from .official import BASE, ROOT, links, CBOE, download, store_raw, raw_bytes, parse, select
from observatory.run import digest, encode, put
from observatory.parse import instant, valid
import json,sys
import pandas as pd

DIR=BASE/'risk'
INPUT=ROOT/'phase2/inputs.parquet'
SOURCES={**{k:links(2026)[k] for k in CBOE},
         **{f'UST{y}':links(y)['UST'] for y in range(2010,2026)}}

def build(fetch=False):
    path=DIR/'manifest.json'
    meta=json.loads(path.read_bytes()) if path.exists() else {}
    frames={}
    sources=meta.get('files',{})
    for k,url in SOURCES.items():
        if k not in sources:
            valid(fetch and not meta,'Missing source '+k)
            body,info=download(url)
            store_raw(DIR/'evidence',info,body)
            sources[k]=info
            print(k,len(body),file=sys.stderr)
        info=sources[k]
        valid(info['url']==url and instant(info['started'])<=instant(info['received']),'Source identity or clock')
        body=raw_bytes(DIR/'evidence',info)
        data=parse(k if k in CBOE else 'UST',body,int(k[-4:]) if k.startswith('UST') else 2026)
        if k.startswith('UST'):frames.setdefault('UST',{}).update(data)
        else:frames[k]=data
    old=pd.read_parquet(INPUT,columns=['date','x_vix']).drop_duplicates().sort_values('date')
    old=old[old.date>='2010-12']
    valid(len(old)==180 and old.date.is_unique,'Unexpected calendar')
    items=[]
    for d,v in old.itertuples(index=False,name=None):
        rec={'date':d}
        for key,frame in frames.items():
            date,obs=select(frame,d,False)
            rec[key+'_asof']=date
            rec.update(obs)
        rec['slope10y2y_bp']=round(100*(rec['10Y']-rec['2Y']),4)
        rec['vix3m_less_vix']=round(rec['VIX3M']-rec['VIX'],4) if rec['VIX_asof']==rec['VIX3M_asof'] else None
        items.append(rec)
    frame=pd.DataFrame(items)
    checks=pd.DataFrame([dict(date=d,originalVix=round(v*100,6),cboeVix=frames['VIX'].get(d,{}).get('VIX'))
                         for d,v in old.itertuples(index=False,name=None)])
    checks['difference']=(checks.cboeVix-checks.originalVix).round(6)
    outputs={}
    for name,x in [('panel.csv',frame),('vix-check.csv',checks)]:
        b=x.to_csv(index=False).encode()
        if fetch:put(DIR/name,b)
        valid((DIR/name).read_bytes()==b,'Stored '+name+' changed')
        outputs[name]=digest(b)
    stats=dict(months=len(frame),sharedVix=int(checks.cboeVix.count()),discrepancies=int((checks.difference.abs()>.01).sum()),
               maxVixDiff=float(checks.difference.abs().max()),alignedTerms=int(frame.vix3m_less_vix.count()))
    stored=encode(dict(files=sources,outputs=outputs,stats=stats,input=digest(INPUT.read_bytes())))
    if fetch:put(path,stored)
    valid(path.read_bytes()==stored,'Manifest mismatch')
    print(json.dumps(stats))
if __name__=='__main__':
    import argparse
    cli=argparse.ArgumentParser()
    cli.add_argument('action',choices=['build','check'])
    build(cli.parse_args().action=='build')
