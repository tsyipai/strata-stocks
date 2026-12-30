"""Include only verified, timestamped supplementary sources in the paper dashboard."""
import json
from .daily import run,PUBLISHED
from .finra.live import replay,LATEST
from .official import utc
from observatory.parse import valid,instant

def verified(feed,due):
    alerts=[]
    out={}
    for key in ('overview','finra'):
        try:
            if key=='overview':
                summary=run('check')
                x=json.loads(PUBLISHED.read_bytes())
                valid(x['snapshot']==summary['snapshot'] and instant(x['asOf'])<=utc(),'Unverified market data')
                if x['session']!=due:alerts.append('Supplementary market data is dated '+x['session']+'.')
            else:
                x=replay()[-1]
                valid(x==json.loads(LATEST.read_bytes()) and instant(x['received'])<=utc(),'Unverified FINRA data')
                if x['date']!=due:alerts.append('The latest FINRA file is dated '+x['date']+'.')
            out[key]=x
            alerts.extend(x['warnings'])
        except Exception as ex:
            alerts.append(key.title()+' archive could not be verified. '+type(ex).__name__)
    matched=[]
    market={r['key']:r for r in out.get('overview',{}).get('observations',[])}
    for k,other in [('VIX','^VIX'),('EFFR','DFF'),('10Y','DGS10'),('2Y','DGS2')]:
        if k not in market:continue
        match=market[k]
        for item in feed['quotes']+feed['macro']:
            if item.get('ticker',item.get('series'))!=other or item['date']!=match['date']:continue
            delta=abs(match['value']-item.get('close',item.get('value')))
            matched.append(dict(key=k,other=other,date=item['date'],difference=delta))
            if delta>.010001:alerts.append(k+' disagrees with '+other+' on '+item['date']+'.')
    return dict(**out,reconciled=matched),alerts
