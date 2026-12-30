"""Run the fixed strategy-by-schedule study offline without paper writes."""
from collections import defaultdict
import csv
import json
from math import prod
from statistics import mean
from itertools import product
import os
from pathlib import Path
import tempfile
from hashlib import sha256
import numpy as np
from campaign.bridge import verify
from .selection import HERE,P,history,schedules
from .market import Market,run_path


def risk(nav):
    ret=np.diff(nav)/nav[:-1]
    vol=float(ret.std(ddof=1)*np.sqrt(252))
    return dict(total=float(nav[-1]/nav[0]-1),drawdown=float(np.min(nav/np.maximum.accumulate(nav)-1)),
                volatility=vol,sharpe=float(ret.mean()*252/vol) if vol else 0.)


def performance(nav,log):
    by_year=defaultdict(list)
    for r in log:by_year[r['year']].append(r)
    def compound(items,k):
        return prod(1+r[k] for r in items)-1
    years=[dict(year=y,used=rows[-1]['used'],fees=sum(r['fees'] for r in rows),
                turnover=sum(r['turnover'] for r in rows),**{k:compound(rows,k) for k in ['net','stress','zero','free']})
           for y,rows in by_year.items()]
    details=dict(**risk(nav),years=years,closing=float(nav[-1]),annualized=float((nav[-1]/nav[0])**(1/len(years))-1),
        fees=sum(r['fees'] for r in log),avg_used=mean(y['used'] for y in years),
        turnover=mean(y['turnover'] for y in years),avg_cash=mean(r['cash']/r['opening'] for r in log),
        unresolved=sum(r['unresolved'] for r in log),**{k:compound(log,k) for k in ['stress','zero','free']})
    assert abs(details['total']-compound(years,'net'))<1e-9
    return details


def compare(summary):
    full=[r for r in summary if r['window']=='2011-25']
    reference={r['rule']:r for r in full if r['freq']==1}
    rows=[]
    signs=np.array(list(product([-1,1],repeat=15)),dtype=float)
    for r in full:
        if r['freq']==1:continue
        annual=reference[r['rule']]
        diff=np.array([a['net']-b['net'] for a,b in zip(r['years'],annual['years'],strict=True)])
        p=float(np.mean(signs@diff>=diff.sum()-1e-12))
        rows.append(dict(rule=r['rule'],mode=r['mode'],freq=r['freq'],net_difference=r['total']-annual['total'],
                         mean_gap=float(diff.mean()),year_wins=int((diff>1e-12).sum()),p=p,
                         annualized_gap=r['annualized']-annual['annualized']))
    assert len(rows)==63
    highest=0.
    for j,r in enumerate(sorted(rows,key=lambda r:r['p'])):
        highest=max(highest,min(1.,r['p']*(len(rows)-j)))
        r['holm']=highest
    return rows


def write(directory,name,rows):
    with (directory/(name+'.csv')).open('w',newline='') as f:
        output=csv.DictWriter(f,fieldnames=list(rows[0]))
        output.writeheader()
        output.writerows(rows)


def provenance():
    state=verify()
    assert state['seal']==P['seal']
    sources=[HERE/'protocol.json',HERE/'run.py',HERE/'selection.py',HERE/'market.py',
        HERE.parent/'evidence/fundamentals_confirmed.csv.gz',HERE.parent/'evidence/repairs.py']
    state['frequency']={str(p.relative_to(HERE.parent)):sha256(p.read_bytes()).hexdigest() for p in sources}
    return state


def run():
    original=provenance()
    market=Market()
    dates=history(market.px)
    log,positions,summary,benchmarks,annual=[],[],[],[],[]
    for window,(first,last) in P['windows'].items():
        entry=dates[(first-2011)*12].entry
        end=dates[(last-2010)*12].entry if last<2025 else P['last_mark']
        for rule in ['SPY','QQQ']:
            px=market.px.loc[entry:end,rule]
            nav=px.to_numpy()/px.iat[0]*P['capital']
            years=[]
            prev=px.iat[0]
            for year in range(first,last+1):
                final=px[px.index.str.startswith(str(year)+'-')].iat[-1]
                years.append(dict(year=year,net=float(final/prev-1)))
                prev=final
            benchmarks.append(dict(window=window,rule=rule,years=years,**risk(nav)))
    for rule,mode,freq,orders in schedules(dates):
        if freq==1:print('Replaying',rule,flush=True)
        for window,(first,last) in P['windows'].items():
            base=dict(window=window,rule=rule,mode=mode,freq=freq)
            selected=[o for o in orders if first<=o.year<=last]
            reviews,items,nav=run_path(market,selected,rule)
            assert len(reviews)==freq*(last-first+1)
            info=performance(nav,reviews)
            assert max(r['used'] for r in reviews)<=20
            annual.extend({**base,**item} for item in info['years'])
            summary.append(dict(**base,**info,reviews=reviews))
            log.extend({**base,**item} for item in reviews)
            positions.extend({**base,**item} for item in items)
    assert len(summary)==288 and original==provenance()
    result=HERE/'results'
    result.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        work=Path(tmp)
        write(work,'ledger',log)
        write(work,'positions',positions)
        write(work,'annual',annual)
        write(work,'coverage',[d.coverage for d in dates])
        write(work,'summary',[{k:v for k,v in r.items() if k not in ['years','reviews']} for r in summary])
        write(work,'paired',compare(summary))
        write(work,'benchmarks',[{k:v for k,v in r.items() if k!='years'} for r in benchmarks])
        write(work,'benchmark_years',[dict(rule=b['rule'],window=b['window'],**y) for b in benchmarks for y in b['years']])
        (work/'manifest.json').write_text(json.dumps(dict(inputs=original,files={
            f.name:sha256(f.read_bytes()).hexdigest() for f in sorted(work.glob('*.csv'))}),indent=2)+'\n')
        for item in sorted(work.iterdir(),key=lambda p:p.name=='manifest.json'):
            os.replace(item,result/item.name)
    print(len(summary),'accounts',len(log),'reviews',len(positions),'position records')


if __name__=='__main__':
    run()
