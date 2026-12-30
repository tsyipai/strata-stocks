"""Isolated prospective B–G ledger. Commands accept no alternate date, file, account or order."""
from pathlib import Path
from datetime import datetime,timedelta,timezone
import tempfile,os,json,argparse,fcntl
from lab import target_paper as original
from lab.target_paper import save,read,digest
from . import book,signals,prices
from .book import START,END,NY,require,verify_targets,open_window

BASE=Path(__file__).resolve().parent
ROOT=BASE.parent
DEST=BASE/'ledger'
SEAL='492028de37c7ed401199e13256672f23d140ee06853f924d8087b864e4c71564'
PIN=DEST/'mandate.json'
def now():return datetime.now(timezone.utc)


def original_check():
    require(original.manifest()['sha256']==SEAL,'Original seal mismatch')
    original.check()


def dates():
    return book.calendar(prices.sessions('2026-12-01',END))


def terms():
    sources=['forward27/'+name for name in
             ['run.py','book.py','signals.py','prices.py','fit/ml14.json']]
    sources+=['phase2/inputs.py','phase2/inputs.parquet','phase2/ml.py','phase2/plan.json']
    return dict(frozenA=SEAL,capital=10000,entry=START,last=END,limit=20,tradingBps=10,
        stockRules={'B':63,'C':56,'D':28,'E':49},benchmarks=book.BENCH,
        context='2026-12-27',fitThrough='2025-12-31',schedule=dates(),runtime=original.runtime(),
        files={s:digest(ROOT/s) for s in sources})


def seal():
    original_check()
    data=terms()
    require(not list(DEST.glob('*/20*.json')) and not PIN.exists(),'Already initialized')
    timestamp=now()
    require(timestamp<original.FREEZE_BY,'Signal close has passed')
    return save(PIN,dict(terms=data,sealed=timestamp.isoformat()))


def inputs(folder):
    return {str(p.relative_to(DEST)):digest(p) for p in sorted(folder.rglob('*')) if p.is_file()}


def audit():
    original_check()
    seal=read(PIN)
    instant=now()
    require(datetime.fromisoformat(seal['sealed'])<original.FREEZE_BY and
            datetime.fromisoformat(seal['sealed'])<=instant and seal['terms']==terms(),'Mandate drift')
    schedule=dates()
    output={}
    for series in ['signals','marks']:
        previous=seal['sha256']
        prior=datetime.fromisoformat(seal['sealed'])
        items=[]
        used={}
        for file in sorted((DEST/series).glob('*.json')):
            r=read(file)
            stamp=datetime.fromisoformat(r['recorded'])
            require(r['previous']==previous and prior<=stamp<=instant and file.stem==r['date'],
                    'Broken '+series+' chain')
            require(r['evidence'],'Empty evidence')
            for name,h in r['evidence'].items():
                path=(DEST/name).resolve()
                require(path.is_relative_to((DEST/'evidence').resolve()) and digest(path)==h,'Quote evidence drift')
            if series=='signals':
                d=schedule[r['date']]
                require(d['entry']==r['entry'] and open_window(stamp,r['date'],r['entry']),'Late decision')
                require(items or d['month']==0,'Missing initial decision')
                verify_targets(r['targets'],d['month'],used)
            else:
                require(r['date']<=min(END,prices.last_session(stamp)),'Premature mark')
                require(r['decisions']=={x['date']:x['sha256'] for x in output['signals'] if x['entry']<=r['date']},
                        'Missing or extra historical decision')
            items.append(r)
            previous,prior=r['sha256'],stamp
        output[series]=items
    history=[row for r in output['marks'] for row in r['days']]
    if history:
        require([r['date'] for r in history]==prices.sessions(START,output['marks'][-1]['date']),'Broken mark dates')
    output.update(mandate=seal,history=history)
    return output


def folder():
    home=DEST/'evidence'
    home.mkdir(exist_ok=True)
    return Path(tempfile.mkdtemp(dir=home))


def append(data,series,day,source,**extra):
    old=data[series]
    parent=(old[-1] if old else data['mandate'])['sha256']
    files=inputs(source)
    require(files and read(PIN)['terms']==terms(),'Changed sources')
    stamp=now()
    if series=='signals':require(open_window(stamp,day,extra['entry']),'Recording window closed')
    return save(DEST/series/(day+'.json'),dict(date=day,previous=parent,recorded=stamp.isoformat(),
                                              evidence=files,**extra))


def select(data):
    schedule=dates()
    cards=data['signals']
    for signal,d in schedule.items():
        if not open_window(now(),signal,d['entry']):continue
        if cards and cards[-1]['date']>=signal:return
        if d['month'] and not cards:return
        source=folder()
        start=(datetime.fromisoformat(signal)-timedelta(days=405)).date().isoformat()
        symbols=list(signals.universe())+['SPY','QQQ','^VIX','^TNX','^IRX']
        px=prices.fetch(symbols,start,signal,source,allow_missing=True)
        decision=signals.decide(px,signal,d['month'],cards[-1]['state'] if cards else None)
        seen={}
        for r in cards:verify_targets(r['targets'],schedule[r['date']]['month'],seen)
        verify_targets(decision['targets'],d['month'],seen)
        return append(data,'signals',signal,source,entry=d['entry'],**decision)


def mark(data):
    day=min(END,prices.last_session(now()))
    past=data['history']
    if day<START or (past and day<=past[-1]['date']):return
    needed=[d for d in prices.sessions(START,day) if not past or d>past[-1]['date']]
    if not needed:return
    symbols={'SPY','QQQ'}
    start=needed[0]
    if past:
        for account in past[-1]['accounts'].values():
            for t,p in account['holdings'].items():
                symbols.add(t)
                start=min(start,p['observed'])
    targets={}
    links={}
    for r in data['signals']:
        if r['entry']<=day:links[r['date']]=r['sha256']
        if r['entry'] not in needed:continue
        targets[r['entry']]=r['targets']
        for picks in r['targets'].values():symbols.update(p['ticker'] for p in picks)
    source=folder()
    px=prices.fetch(sorted(symbols),start,day,source,allow_missing=True)
    require(px[['SPY','QQQ']].gt(0).all().all(),'Incomplete benchmark')
    if len(symbols)>2:
        require(px.iloc[-1].notna().sum()>=len(symbols)*.8,'Broad quote outage')
    result=book.advance(past,targets,px,needed)
    return append(data,'marks',day,source,days=result,decisions=links)


def atomic(path,text):
    with tempfile.NamedTemporaryFile(dir=path.parent,mode='w',delete=False) as file:
        file.write(text)
        file.flush()
        os.fsync(file.fileno())
    os.replace(file.name,path)


def view(data,extra=()):
    instant=now()
    schedule=dates()
    start_closed=instant>=datetime(2026,12,31,9,30,tzinfo=NY)
    accounts=[]
    history=data['history']
    warnings=list(extra)
    cards=data['signals']
    due=min(END,prices.last_session(instant))
    if (not history and due>=START) or (history and due>history[-1]['date']):
        warnings.append('Closing prices are overdue. Displaying the last verified snapshot.')
    for signal,d in schedule.items():
        if cards and not any(r['date']==signal for r in cards) and instant>=datetime.fromisoformat(
                d['entry']+'T09:30').replace(tzinfo=NY):
            warnings.append('No decision recorded for '+signal+'. Existing positions carried.')
    for code,name in book.NAMES.items():
        recent=[r for r in cards if code in r['targets']]
        signal=recent[-1]['date'] if recent else None
        positions=recent[-1]['targets'][code] if recent else []
        holdings=[dict(p,value=None) for p in positions]
        readings=[]
        alerts=[]
        cash=fees=None
        if code=='A':
            signal=None
            holdings=[]
            card=original.DEST/'2027.json'
            if card.exists():
                signal='2026-12-30'
                holdings=[dict(p,value=None) for p in read(card)['picks']]
                for path in sorted((original.DEST/'marks').glob('*.json')):
                    m=read(path)
                    readings.append(dict(date=m['asof'],value=m['values']['paper']))
                alerts=['Only the original scheduled snapshots appear here. Positions show initial target weights.']
        else:
            readings=[dict(date=r['date'],value=r['accounts'][code]['value']) for r in history if code in r['accounts']]
            if readings:
                active=history[-1]['accounts'][code]
                cash,fees=active['cash'],active['fees']
                alerts=list(active['warnings'])
                holdings=[dict(p,weight=p['value']/active['value']) for p in active['holdings'].values()]
                if recent and recent[-1]['entry']>readings[-1]['date']:
                    alerts.append('Orders recorded for '+recent[-1]['entry']+'. Current holdings shown until execution.')
                issues=sum(bool(r['accounts'][code]['warnings']) for r in history if code in r['accounts'])
                if issues:alerts.append(f'{issues} closing snapshots have valuation or execution warnings.')
        last=readings[-1]['date'] if readings else None
        status=('complete' if last==END else 'live' if last else 'selected' if signal else
                'missed' if start_closed and code not in book.BENCH else 'pending')
        next_date=None
        if status not in ('complete','missed'):
            if not last:next_date=START if signal or code in book.BENCH else '2026-12-30'
            elif code=='A':next_date=END
            else:next_date=next((d for d in prices.sessions(START,END) if d>last),None)
        accounts.append(dict(id=code,name=name,history=readings,status=status,nextDate=next_date,
            signal=signal,holdings=holdings,cash=cash,fees=fees,verified=True,warnings=alerts))
    return dict(asOf=instant.isoformat(),accounts=accounts,warnings=warnings,mandate=data['mandate']['sha256'])


def publish(data,issues=()):
    payload=view(data,issues)
    atomic(ROOT/'web/forward27.json',json.dumps(payload,allow_nan=False,indent=2))
    from .export import export
    export(payload)


def main():
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument('action',choices=['seal','check','sync','publish'])
    cmd=arg.parse_args().action
    if cmd=='seal':seal()
    data=audit()
    errors=[]
    if cmd=='sync':
        with (DEST/'sync.lock').open('a') as handle:
            fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB)
            data=audit()
            for func in (select,mark):
                try:func(data)
                except Exception as exc:
                    errors.append(f'{func.__name__} failed. {type(exc).__name__} {str(exc)[:180]}')
                data=audit()
            publish(data,errors)
    elif cmd=='publish':publish(data)
    print(json.dumps(dict(mandate=data['mandate']['sha256'],original=SEAL,
        decisions=len(data['signals']),marks=len(data['history']),
        last=data['history'][-1]['date'] if data['history'] else None,errors=errors)))
    if errors:raise SystemExit(1)


if __name__=='__main__':main()

