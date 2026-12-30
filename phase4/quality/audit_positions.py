"""Count existing Phase 4 positions touching new evidence. No account repricing."""
import json
from collections import Counter
from pathlib import Path
from .overlay import HERE,DEALS,require

def exposures():
    paths=sorted((HERE.parent/'runs').glob('trial-*.json'))
    require(len(paths)==200,'Need registry with 200 trials')
    changes={t:d for t,_,_,d,*_ in DEALS}
    changes.update(LEG='2020-04-02',TIF='2020-04-02',ARNC='2020-03-27')
    details=Counter()
    pending=Counter()
    duplicates=Counter()
    for path in paths:
        reviews=json.loads(path.read_bytes())['output']['reviews']
        for i,row in enumerate(reviews):
            for p in row['picks']:
                t=p['ticker']
                if p['unresolved']:pending[t]+=1
                if t in changes and row['end']>=changes[t] and row['entry']<changes[t][:4]+'-12-31' and row['end'][:4]==changes[t][:4]:
                    details[t,row['entry'],row['end']]+=1
                    if t=='ARNC' and row['end']>='2020-04-01':
                        if i+1<len(reviews) and 'HWM' in {q['ticker'] for q in reviews[i+1]['picks']}:
                            duplicates['HWM repurchased after bundle liquidation']+=1
    return dict(paths=len(paths),intervals=[dict(ticker=k[0],entry=k[1],end=k[2],count=v) for k,v in sorted(details.items())],
                exposures=sum(details.values()), unresolved=dict(pending), bundle_repurchase=sum(duplicates.values()))

if __name__=='__main__':
    data=json.dumps(exposures(),indent=2)+'\n'
    path=HERE/'audit_positions.json'
    if path.exists():require(path.read_text()==data,'Stored exposure audit changed')
    else:path.write_text(data)
    print(data)
