"""Post-study omission diagnostics. Replay saved targets, never rerank or reallocate.

python -B -m phase3.stress
"""
from collections import defaultdict
from hashlib import sha256
from math import fsum,isclose
from pathlib import Path
from types import SimpleNamespace as Row
import json,os,tempfile
import pandas as pd

from phase2.accounts import evaluate
from .engine import Tape

BASE=Path(__file__).resolve().parent
RUNS=BASE/'runs'
OUT=BASE/'stress'
YEARS=range(2011,2026)
NVDA='SEC:0001045810'
AMD='SEC:0000002488'
FIXED={'base':set(),'without_nvda':{NVDA},'without_nvda_amd':{NVDA,AMD}}


def check(ok,why):
    if not ok:raise ValueError(why)


def read(p):
    return json.loads(p.read_text())


def sha(p):
    return sha256(p.read_bytes()).hexdigest()


def reconstruct(item):
    result=[]
    sig=item['spec']['signal']
    for r in item['output']['reviews']:
        common={k:r[k] for k in ('year','signal','entry','end','used','reserved','budget','exits')}
        targets=[]
        for p in r['picks']:
            if p['ticker'] in ['NVDA','AMD']:
                check(p['issuer']==(NVDA if p['ticker']=='NVDA' else AMD),'Unexpected issuer')
            security=Row(**{k:p[k] for k in ('ticker','issuer','security','sector')},
                         accession=p.get('accession'),filing_date=p.get('filing'),**{sig:p.get('score',0.)})
            targets.append((security,p['target']))
        result.append(Row(**common,targets=targets))
    return result


def contributions(out,account):
    """Dollar gains divided by opening equity. Costs are separate account-level items."""
    by_year=defaultdict(list)
    for r in out['reviews']:by_year[r['year']].append(r)
    records=[]
    for y in YEARS:
        reviews=by_year[y]
        start=reviews[0]['opening']
        fees=fsum(r['fees'] for r in reviews)
        pnl=defaultdict(float)
        symbols=defaultdict(set)
        for r in reviews:
            for p in r['picks']:
                if not p['weight']:continue
                k=p['issuer']
                pnl[k]+=(r['opening']-r['fees'])*p['weight']*p['gross']
                symbols[k].add(p['ticker'])
        growth=reviews[-1]['closing']/start-1
        check(isclose((fsum(pnl.values())-fees)/start,growth,abs_tol=1e-10),'Contributions do not add up')
        check(len(pnl)>0,'No holdings to omit')
        top=min(pnl,key=lambda i:(-pnl[i],i))
        records.append(dict(account=account,year=y,issuer=top,symbols=' '.join(sorted(symbols[top])),
               contribution=pnl[top]/start,nvda=pnl[NVDA]/start,amd=pnl[AMD]/start,fees=fees/start,net=growth))
    return records


def verify(base,original):
    # Python equality demands exact value equality in each stored float.
    check(base['nav']==original['nav'],'Base daily balances differ')
    check(base['annual']==original['annual'],'Base annual returns differ')
    check(all(original['summary'][k]==v for k,v in base['summary'].items()),'Base summary differs')
    for replay,saved in zip(base['reviews'],original['reviews'],strict=True):
        fields=('net','stress','zero','free','opening','closing','fees','cash','turnover','exposure')
        check(all(replay[k]==saved[k] for k in fields),'Replayed account differs')
        for p,q in zip(replay['picks'],saved['picks'],strict=True):
            check(all(p[k]==q[k] for k in ('ticker','target','weight','gross','unresolved')),'Holding differs')


def omit(schedule,exclusions):
    # Deliberately retain all the other original weights, even when the
    # abandoned slot was in a defensive ETF. Sale proceeds earn zero.
    return [Row(**{**vars(o),'targets':[(r,w) for r,w in o.targets if r.issuer not in exclusions[o.year]]})
            for o in schedule]


def stats(output):
    m=output['summary']
    return dict(cagr=m['cagr'],drawdown=m['drawdown'],sharpe=m['sharpe'],wins=m['wins'],
            recent=m['recent'],stressCagr=(1+m['stress'])**(1/15)-1,
            zeroCagr=(1+m['zero'])**(1/15)-1,turnover=m['turnover'],fees=m['fees'],
            exposure=m['exposure'],unresolved=m['unresolved'],count=m['count'])


class Portfolio:
    def __init__(self,tape,item,account):
        self.key=account
        self.tape=tape
        self.spec=item['spec']
        self.schedule=reconstruct(item)
        self.masks={k:{y:v for y in YEARS} for k,v in FIXED.items()}
        self.original=evaluate(tape,self.schedule,self.spec)
        verify(self.original,item['output'])
        self.leaders=contributions(self.original,account)
        self.masks['without_annual_top']={r['year']:{r['issuer']} for r in self.leaders}
        self.cache={():stats(self.original)}
        self.present={(o.year,r.issuer) for o in self.schedule for r,w in o.targets}

    def replay(self,mask):
        identity=tuple(sorted((year,k) for year in YEARS for k in mask[year] if (year,k) in self.present))
        if identity not in self.cache:
            schedule=omit(self.schedule,mask)
            out=evaluate(self.tape,schedule,self.spec)
            check(out['summary']['count']<self.cache[()]['count'],'Omission did not remove any slots')
            check(out['summary']['spy']==self.original['summary']['spy'],'Market benchmark changed')
            check(out['summary']['qqq']==self.original['summary']['qqq'],'ETF benchmark changed')
            self.cache[identity]=stats(out)
        return self.cache[identity]


def pair(item,test,control):
    rows=[]
    base=test.original['summary']
    spy=(1+base['spy'])**(1/15)-1
    qqq=(1+base['qqq'])**(1/15)-1
    for name,mask in test.masks.items():
        current=test.replay(mask)
        reference=control.replay(mask)
        own=control.replay(control.masks[name])
        row=dict(id=item['id'],title=item['title'],group=item['group'],control=control.key,
             scenario=name,**current,deltaBase=current['cagr']-base['cagr'],
             controlCagr=reference['cagr'],controlOwnCagr=own['cagr'],
             deltaControl=current['cagr']-reference['cagr'],deltaControlOwn=current['cagr']-own['cagr'],
             spyCagr=spy,deltaSpy=current['cagr']-spy,qqqCagr=qqq,deltaQqq=current['cagr']-qqq,
             controlStressCagr=reference['stressCagr'],controlZeroCagr=reference['zeroCagr'],
             controlDrawdown=reference['drawdown'],removed=base['count']-current['count'],
             aspirational=current['cagr']>=.18 and current['drawdown']>-.25 and
               current['sharpe']>1 and current['wins']/15>.65)
        rows.append(row)
    return rows


def summarize(frame):
    rows=[]
    for scenario,g in frame.groupby('scenario',sort=False):
        best=g.loc[g.cagr.idxmax()]
        rows.append(dict(scenario=scenario,experiments=len(g),affected=int((g.removed>0).sum()),
            medianCagr=g.cagr.median(),medianDelta=g.deltaBase.median(),bestID=best.id,
            bestCagr=best.cagr,beatSpy=int((g.deltaSpy>0).sum()),beatQqq=int((g.deltaQqq>0).sum()),
            beatControl=int((g.deltaControl>0).sum()),beatControlOwn=int((g.deltaControlOwn>0).sum()),
            stressBeatSpy=int((g.stressCagr>g.spyCagr).sum()),zeroBeatSpy=int((g.zeroCagr>g.spyCagr).sum()),
            stressBeatControl=int((g.stressCagr>g.controlStressCagr).sum()),
            zeroBeatControl=int((g.zeroCagr>g.controlZeroCagr).sum()),allGoals=int(g.aspirational.sum())))
    return pd.DataFrame(rows)


def sources():
    plan=read(BASE/'plan.json')
    ledger=read(RUNS/'manifest.json')
    check(ledger['lock']==sha(BASE/'plan.json'),'Plan drift')
    for name,h in plan['sources'].items():
        check(sha(BASE/name)==h,'Changed source '+name)
    for name,h in ledger['files'].items():
        check(sha(RUNS/name)==h,'Changed result '+name)
    return dict(plan=ledger['lock'],ledger=sha(RUNS/'manifest.json'),script=sha(BASE/'stress.py'))


def run():
    if not __debug__:raise RuntimeError('Run without optimization')
    tape=Tape()
    lock=sources()
    reference={}
    rows=[]
    leaders=[]
    plan=read(BASE/'plan.json')
    check(len(plan['trials'])==150,'Unexpected plan')
    for name in plan['controls']:
        item=read(RUNS/f'control-{name}.json')
        check(item['lock']==lock['plan'] and item['spec']==plan['controls'][name],'Control changed')
        c=Portfolio(tape,item,name)
        reference[name]=c
        leaders.extend(c.leaders)
    verified=sum(len(c.original['nav']) for c in reference.values())
    for i,rule in enumerate(plan['trials'],1):
        item=read(RUNS/f'trial-{i:03}.json')
        check(item['lock']==lock['plan'] and all(item[k]==v for k,v in rule.items()),'Trial changed')
        portfolio=Portfolio(tape,item,f'trial-{i:03}')
        verified+=len(portfolio.original['nav'])
        leaders.extend(portfolio.leaders)
        rows.extend(pair(item,portfolio,reference[item['control']]))
        if i%25==0:print('Reconciled',i,'trials',flush=True)
    frame=pd.DataFrame(rows)
    check(len(frame)==600 and len(leaders)==(150+len(reference))*15,'Missing stress results')
    check(not frame.duplicated(['id','scenario']).any(),'Duplicate stress case')
    summary=summarize(frame)
    check(sources()==lock,'Input drift during replay')
    OUT.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=OUT) as td:
        work=Path(td)
        frame.to_csv(work/'results.csv',index=False)
        pd.DataFrame(leaders).to_csv(work/'leaders.csv',index=False)
        summary.to_csv(work/'summary.csv',index=False)
        manifest=dict(source=lock,trials=len(plan['trials']),controls=len(reference),
             verifiedDailyBalances=verified,files={p.name:sha(p) for p in sorted(work.iterdir())})
        (work/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
        for p in sorted(work.iterdir(),key=lambda p:p.name=='manifest.json'):
            out=OUT/p.name
            if out.exists():check(p.read_bytes()==out.read_bytes(),'Changed stress output')
            else:os.link(p,out)
    print(summary.to_string(index=False))


if __name__=='__main__':run()

