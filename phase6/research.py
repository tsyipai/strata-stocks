"""Run all hypotheses chronologically. Write and verify immutable checkpoints."""
from hashlib import sha256
import argparse,json
from threadpoolctl import threadpool_limits
from .common import HERE,OUT,np,pd,digest,put,read,FAMILIES,CRISES,require
from .engine import simulate,stats,selection
from .signals import data,features,outcomes
from .learn import predict
from .rules import policies

DESIGN='af6ef84d2257c467239feac64d3e75f81e091bcde60703100df91b1cb7de9fc1'
SOURCES=['market/daily.csv','context/observations.csv','breadth/daily.csv','reference.csv','reference.json',
    'DESIGN.md','common.py','engine.py','signals.py','learn.py','rules.py','research.py','inference.py']

def fingerprint():
    h={p:digest(HERE/p) for p in SOURCES}
    require(h['DESIGN.md']==DESIGN,'Test design changed')
    require(h['reference.csv']==json.loads((HERE/'reference.json').read_bytes())['output'],'Reference change')
    return h

def prepare():
    start=fingerprint()
    tape,industry,macro=data()
    f=features(tape,industry,macro)
    y=outcomes(tape,f)
    with threadpool_limits(limits=1):
        probs,raw,folds=predict(f,y)
    grid,w=policies(f,probs)
    hashes={str(k):sha256(np.round(w[k].to_numpy(),9).astype('<f8').tobytes()).hexdigest() for k in w}
    require(len(set(hashes.values()))==302,'Duplicate histories')
    spec=dict(sha256=start,trials=grid,pathHashes=hashes)
    put(OUT/'registry.json',spec)
    for name,d in [('inputs',f),('labels',y),('probabilities',probs),('raw',raw),('weights',w)]:
        put(OUT/(name+'.csv'),d.rename_axis('month').reset_index())
    put(OUT/'folds.csv',folds)
    print('Registered',len(grid),'unique strategies',flush=True)
    return tape,f,y,probs,w,grid

def run_window(tape,w,yr0,yr1):
    t=tape.loc[str(yr0):str(yr1)]
    x=w[(w.index.year>=yr0)&(w.index.year<=yr1)]
    require(len(x)==12*(yr1-yr0+1),'Date range')
    book=simulate(t,x)
    return stats(book,x.columns),book

def select(tape,w,grid):
    dev,_=run_window(tape,w,1980,1999)
    put(OUT/'development.csv',dev)
    nominees={name:selection(dev,[r['id'] for r in grid if r['family']==name]) for name in FAMILIES}
    put(OUT/'nominees.json',nominees)
    validation,_=run_window(tape,w,2000,2010)
    put(OUT/'validation.csv',validation)
    lock=selection(validation,[r['id'] for r in nominees.values()])
    lock.update(registry=digest(OUT/'registry.json'),development=digest(OUT/'development.csv'),
                nominees=digest(OUT/'nominees.json'),validation=digest(OUT/'validation.csv'))
    put(OUT/'finalist.json',lock)
    print('Selection checkpoint',nominees,'finalist',lock['id'],flush=True)
    return lock['id']

def score(tape,w,y,first,selected,name):
    tape=tape.loc[str(first):'2025']
    w=w[w.index.year>=first]
    label=y.loc[w.index,'event'].to_numpy()
    report,sim=run_window(tape,w,first,2025)
    stress=stats(simulate(tape,w,rate=.005),w.columns)
    zero=stats(simulate(tape,w,cash=False),w.columns)
    report['cagr50bp']=stress.cagr
    report['dd50bp']=stress.drawdown
    report['cagrZeroCash']=zero.cagr
    b=report.iloc[0]
    report['cagrChange']=report.cagr-b.cagr
    report['ddRelief']=1-report.drawdown/b.drawdown
    report['sharpeChange']=report.sharpe-b.sharpe
    report['meetsTarget']=(report.ddRelief>=.2)&(report.cagrChange>=0)&(report.sharpeChange>0)
    warn=(sim.weights<=.75)
    report['alertMonths']=warn[np.isfinite(label)].sum(axis=0)
    report['falseAlerts']=warn[label==0].sum(axis=0)
    report['hits']=warn[label==1].sum(axis=0)
    report['misses']=(~warn[label==1]).sum(axis=0)
    rallies=sim.monthly[:,0]>=.05
    report['missedRallies']=warn[rallies].sum(axis=0)
    report['upsideGapSum']=((sim.monthly[rallies,0:1]-sim.monthly[rallies])*warn[rallies]).sum(axis=0)
    report['monthlyWinRate']=(sim.monthly>sim.monthly[:,0:1]).mean(axis=0)
    put(OUT/(name+'.csv'),report)
    ids=[0,-1,selected]
    curves=pd.DataFrame({str(k):sim.nav[:,w.columns.get_loc(k)] for k in ids},index=tape.index)
    put(OUT/(name+'-wealth.csv'),curves.rename_axis('date').reset_index())
    months=pd.DataFrame(sim.monthly,index=w.index,columns=w.columns)
    put(OUT/(name+'-returns.parquet'),months.rename_axis('month').set_axis(months.index.astype(str)).rename_axis('month').reset_index().rename(columns=str).to_parquet(index=False,compression='zstd'))
    return report,sim

def study(stop='complete'):
    tape,f,y,p,w,grid=prepare()
    if stop=='register':return
    selected=select(tape,w,grid)
    if stop=='select':return
    from .inference import economic,probability
    ref=read('reference.csv')
    require(ref.index.equals(tape.loc['2011':].index),'Secondary date mismatch')
    windows=[('us',tape,2011),('J',tape.loc['2011':].assign(market=ref.J),2011),
             ('spy',tape.loc['2011':].assign(market=ref.spy),2011),('history',tape,1980)]
    summary={}
    for name,t,first in windows:
        report,sim=score(t,w,y,first,selected,name)
        print(name,report.loc[report.id.isin([0,selected]),['id','cagr','drawdown','sharpe','cagr50bp','exposure']].round(5).to_dict('records'),flush=True)
        if first==2011:
            summary[name]=economic(report,sim,selected)
    stress=[]
    for title,(start,last) in CRISES.items():
        tab,book=run_window(tape,w,start,last)
        tab['period']=title
        tab['ddRelief']=1-tab.drawdown/tab.drawdown.iloc[0]
        tab['net']=tab.terminal/10000-1
        stress.append(tab)
    put(OUT/'crises.csv',pd.concat(stress,ignore_index=True))
    put(OUT/'inference.json',summary)
    put(OUT/'forecast.csv',probability(p,y))
    require(fingerprint()==json.loads((OUT/'registry.json').read_bytes())['sha256'],'Inputs changed during run')
    put(OUT/'checksums.json',{f.name:digest(f) for f in OUT.iterdir() if f.name!='checksums.json'})
    print('Complete',flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--through',choices=['register','select','complete'],default='complete')
    with threadpool_limits(limits=1):
        study(parser.parse_args().through)
