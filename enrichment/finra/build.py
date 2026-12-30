"""Lag FINRA observations one exchange session, keeping fixed facilities over all years."""
from datetime import datetime
from io import BytesIO
import gzip,json
import pandas as pd
from .fetch import HERE,ROOT,PAN,PX,KEYS,digest,encode,write,require,dates,files,names
from .parse import parse,metadata

MANIFEST=HERE/'manifest.json'

def schedule():
    s=pd.read_parquet(PAN,columns=KEYS+['start_date','security'])
    s=s.sort_values(KEYS)
    g=s.groupby('ticker',sort=False)
    previous=g.security.shift()
    s['transition']=previous.notna() & s.security.ne(previous)
    s=s[s.date>='2010-12'].reset_index(drop=True)
    require(len(s)==88090 and not s.duplicated(KEYS).any(),'Historical sample')
    s['finra_date']=s.date.map(dates())
    require(s.finra_date.lt(s.date).all(),'Non-lagged FINRA date')
    return s

def sources(s):
    archive=[]
    led=[]
    for day,x in s.groupby('finra_date'):
        for kind in names(day):
            r,m=files(kind,day)
            meta=json.loads(m.read_text())
            require(meta['file']==kind and meta['tradeDate']==day,'Mismatched file')
            raw=gzip.decompress(r.read_bytes())
            metadata(meta,raw)
            data=parse(raw,kind,day)
            symbols=sorted(set(x.ticker).intersection(data))
            archive.append({**meta,'records':len(data),'matches':len(symbols)})
            led.extend((day,kind,t,*data[t]) for t in symbols)
    return pd.DataFrame(archive),pd.DataFrame(led,columns=['finra_date','file','ticker','short','total','exempt','markets'])

def classify(row):
    if row.start_date>row.finra_date:return 'before membership'
    if row.transition:return 'security transition'
    if not row.finra_total>0:return 'unmatched'
    return 'observed'

def panel(s,led):
    data=s.copy()
    keys=['finra_date','ticker']
    for code,prefix in [('CNMS','finra_cnms_'),('TRF','finra_')]:
        part=led[led.file.eq('CNMS') if code=='CNMS' else led.file.isin(['FNSQ','FNYX'])]
        agg=part.groupby(keys)[['short','total']].sum().add_prefix(prefix)
        data=data.join(agg,on=keys,validate='1:1')
    data['finra_status']=[classify(r) for r in data.itertuples()]
    quarantine=data.finra_status.isin(['before membership','security transition'])
    for p in ['finra_','finra_cnms_']:
        t,h=p+'total',p+'short'
        data.loc[quarantine | data[t].eq(0),[t,h]]=float('nan')
        data[p+'ratio']=data[h]/data[t]
    return data.drop(columns=['transition','security','start_date'])

def parquet(df):
    f=BytesIO()
    df.to_parquet(f,index=False,compression='zstd')
    return f.getvalue()

def assemble():
    s=schedule()
    a,l=sources(s)
    d=panel(s,l)
    coverage=d.groupby(['date','finra_date']).agg(
        eligible=('ticker','size'),observed=('finra_ratio','count'),consolidated=('finra_cnms_ratio','count'))
    summary=dict(eligible=len(d),dates=d.date.nunique(),files=len(a),observed=int(d.finra_ratio.count()),
        consolidated=int(d.finra_cnms_ratio.count()),status=d.finra_status.value_counts().to_dict())
    outputs={'archives.csv':a.to_csv(index=False).encode(),'observations.parquet':parquet(l),
             'panel.parquet':parquet(d),'coverage.csv':coverage.to_csv().encode()}
    inputs={str(p.relative_to(ROOT)):digest(p.read_bytes()) for p in [PAN,PX,HERE/'fetch.py',HERE/'parse.py',HERE/'build.py']}
    head=dict(summary=summary,inputs=inputs,outputs={name:digest(raw) for name,raw in outputs.items()})
    return outputs,head

def main():
    outputs,head=assemble()
    for name,raw in outputs.items():write(HERE/name,raw)
    write(MANIFEST,encode(head))
    print(json.dumps(head['summary'],indent=2))

if __name__=='__main__':main()
