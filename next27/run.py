"""Prospective H, I and J only. No historical order, date override or brokerage commands."""
import argparse
from datetime import datetime,timedelta,timezone
import fcntl
import json
from pathlib import Path
import tempfile

import pandas as pd
from lab import target_paper as original
from lab.target_paper import read,save,digest
from forward27 import prices,run as previous
from forward27.book import NY,require,open_window
from . import account,strategy
from .strategy import FIRST,OPENING,END,NAMES,dates

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
DEST=HERE/'ledger'
PIN=DEST/'mandate.json'
SNAPSHOT=HERE/'snapshot.json'
A='492028de37c7ed401199e13256672f23d140ee06853f924d8087b864e4c71564'
BG='467264f6f92cd958eb6dc95dbd4e5ea6ecb56708064d140d3d945f552165e511'
DESIGN='aa1d8fef98bd8cd1b32ce75f911d0bcc87ed200e9850fe6c76eddd11ae2db810'
SNAP='2026-12-27'
CAPTURE='20261216'


def now():return datetime.now(timezone.utc)


def check_frozen():
    # No existing price ledger is required to start or operate this independent study.
    require(original.manifest()['sha256']==A,'Original account changed')
    original.sources()
    prior=read(previous.PIN)
    require(prior['sha256']==BG and prior['terms']==previous.terms(),'B–G mandate changed')
    require(digest(ROOT/'phase4/plan.json')==DESIGN,'Wrong historical reference')
    meta=json.loads((original.INPUT/'source.json').read_text())['news']
    require(meta['gkg_day']=='2026-12-16' and meta['screen_utc'][:10]=='2026-12-19' and
            digest(HERE/'source'/f'{CAPTURE}.zip')==meta['sha256'],'GDELT archive mismatch')


def verify_news():
    """Reconstruct the fixed opening sample with local, hash-checked public data."""
    from lab.forward_news import forward_news
    from lab.prepare_paper import roster
    cache=HERE/'source'
    header=json.loads((cache/f'{CAPTURE}.json').read_text())
    source=json.loads((original.INPUT/'source.json').read_text())['news']
    require(header['sha256']==digest(cache/f'{CAPTURE}.zip') and
            all(header[k]==source[k] for k in header),'Malformed December archive')
    rebuilt=forward_news(roster(),cache)
    require(rebuilt.attrs['archive']==source,'News header differs')
    frozen=pd.read_csv(original.INPUT/'news.csv')
    pd.testing.assert_frame_equal(frozen,rebuilt,check_dtype=False,check_exact=True)
    require(frozen.n_tone.count()==206 and len(frozen)==503,'Missing news evidence')


def terms():
    files=['next27/'+k for k in ('strategy.py','account.py','run.py','source/20261216.zip','source/20261216.json')]
    files+=['forward27/'+k for k in ('ledger/mandate.json','signals.py','book.py','prices.py','run.py')]
    files+=['lab/results/targets/paper/manifest.json','lab/identity.py','lab/target_paper.py',
            'phase4/plan.json','phase4/nomination.json','phase4/PROSPECTIVE.md','phase4/engine.py']
    files+=['lab/paper/inputs/'+k for k in ('roster.csv','news.csv','source.json')]
    return dict(priorA=A,priorBG=BG,capital=10000,feesBps=[10,50],entry=OPENING,last=END,maxNames=20,
        targetSlots=12,sectorLimit=2,issuerLimit=1,calendar=dates(),context=SNAP,prices='adjusted close',
        formation={'H':'Phase 4 #163','I':'#163 with tone centered at zero on the same covered names',
                   'J':'Phase 4 #76'},
        primary='H versus I after both sides of trading costs. First annual cohort only.',
        runtime=original.runtime(),sources={f:digest(ROOT/f) for f in files})


def seal():
    require(not PIN.exists() and not list(DEST.glob('*/*.json')),'Already initialized')
    original.seal_time(now())
    check_frozen()
    verify_news()
    body=terms()
    stamp=now()
    original.seal_time(stamp)
    return save(PIN,dict(terms=body,sealed=stamp.isoformat()))


def mark_request(history,cards,day):
    last=history[-1]['date'] if history else None
    days=[d for d in prices.sessions(OPENING,day) if not last or d>last]
    require(days and days[-1]==day,'No new completed session')
    start=days[0]
    names=set()
    if history:
        for book in history[-1]['accounts'].values():
            for p in book['holdings'].values():
                names.add(p['ticker'])
                start=min(start,p['observed'])
    targets={}
    for c in cards:
        if c['entry'] in days:
            targets[c['entry']]=c['targets']
            for a in c['targets'].values():names.update(p['ticker'] for p in a)
    return days,start,['SPY','QQQ']+sorted(names),targets


def signal_request(day):
    start=(datetime.fromisoformat(day)-timedelta(days=405)).date().isoformat()
    return start,['SPY']+list(strategy.universe())


def validate_quotes(px,names,start,day):
    require(list(px.columns)==names and list(px.index)==prices.sessions(start,day),
            'Quote set or session calendar changed')
    for k in ('SPY','QQQ'):
        if k in names:require(px[k].gt(0).all(),'Benchmark gap')
    count=len([k for k in names if k not in ('SPY','QQQ')])
    if count>=5:
        observed=px[names].drop(columns=['SPY','QQQ'],errors='ignore').iloc[-1].gt(0).sum()
        require(observed>=count*.8,'Broad price outage. Retry provider.')


def source_files(folder):
    return {str(p.relative_to(folder)):digest(p) for p in sorted(folder.rglob('*')) if p.is_file()}


def restore(record,start,names,stamp,signal):
    day=record['date']
    folder=(DEST/'evidence'/record['source']).resolve()
    require(folder.parent==(DEST/'evidence').resolve() and source_files(folder)==record['files'],
            'Archived quotes changed')
    root=folder/'quotes'
    manifest=json.loads((root/'manifest.json').read_text())
    started=datetime.fromisoformat(manifest['started'])
    end=datetime.fromisoformat(manifest['finished'])
    require(started<=end<=stamp and prices.last_session(started)>=day and
            manifest['start']==start and manifest['end']==day and manifest['names']==names,
            'Invalid quote timestamp or request')
    if signal:
        require(open_window(started,day,record['entry']),'Decision prices outside review window')
    for name in ('raw.zip','close.parquet'):
        require(manifest['files'][name]==record['files']['quotes/'+name],'Invalid archive digest')
    require(set(manifest['sources'])==set(names) and
            all(started<=datetime.fromisoformat(s['received'])<=end for s in manifest['sources'].values()),
            'Missing source or clock error')
    px=pd.read_parquet(root/'close.parquet')
    validate_quotes(px,names,start,day)
    return px


def fetch(start,names,day):
    home=DEST/'evidence'
    home.mkdir(exist_ok=True)
    folder=Path(tempfile.mkdtemp(dir=home))
    px=prices.fetch(names,start,day,folder,allow_missing=True)
    validate_quotes(px,names,start,day)
    return folder,px

def audit():
    check_frozen()
    sealed=read(PIN)
    start=datetime.fromisoformat(sealed['sealed'])
    original.seal_time(start)
    instant=now()
    require(start<=instant and terms()==sealed['terms'],'Changed or invalid seal')
    result=dict(mandate=sealed,signals=[],marks=[],history=[])
    cards=result['signals']
    history=result['history']
    for key in ('signals','marks'):
        records=result[key]
        previous_hash=sealed['sha256']
        prior=start
        for f in sorted((DEST/key).glob('*.json')):
            r=read(f)
            stamp=datetime.fromisoformat(r['recorded'])
            day=r['date']
            require(f.stem==day and previous_hash==r['previous'] and prior<=stamp<=instant,
                    'Broken ledger chain or clock drift')
            if key=='signals':
                require(day in dates() and dates()[day]['entry']==r['entry'] and open_window(stamp,day,r['entry']),
                        'Missed order window')
                a,names=signal_request(day)
                px=restore(r,a,names,stamp,True)
                replay=strategy.decide(px,day,cards[-1] if cards else None)
                require(all(r[k]==v for k,v in replay.items()),'Order reconstruction failed')
            else:
                require(OPENING<=day<=min(END,prices.last_session(stamp)) and cards,'Early or orphan closing mark')
                links={c['date']:c['sha256'] for c in cards if c['entry']<=day}
                require(links==r['decisions'] and all(datetime.fromisoformat(c['recorded'])<stamp for c in cards
                           if c['entry']<=day),'Incorrect decision history')
                days,a,names,orders=mark_request(history,cards,day)
                px=restore(r,a,names,stamp,False)
                replay=account.advance(history,orders,px,days)
                require(replay==r['days'],'Account reconstruction failed')
                history.extend(replay)
            records.append(r)
            prior,previous_hash=stamp,r['sha256']
    return result


def append(data,stream,day,folder,**details):
    prev=(data[stream][-1] if data[stream] else data['mandate'])['sha256']
    require(read(PIN)==data['mandate'] and terms()==data['mandate']['terms'],'Mandate drift')
    files=source_files(folder)
    record=dict(date=day,previous=prev,source=folder.name,files=files,**details)
    is_signal=stream=='signals'
    if is_signal:
        a,names=signal_request(day)
    else:
        _,a,names,_=mark_request(data['history'],data['signals'],day)
    restore(record,a,names,now(),is_signal)
    stamp=now()
    if is_signal:
        require(open_window(stamp,day,record['entry']),'Recording deadline reached')
    else:
        require(day<=prices.last_session(stamp),'Clock changed before recording')
    return save(DEST/stream/(day+'.json'),dict(record,recorded=stamp.isoformat()))


def select(data):
    cards=data['signals']
    for day,review in dates().items():
        if not open_window(now(),day,review['entry']):continue
        if cards and cards[-1]['date']>=day:return None
        if not cards and day!=FIRST:return None
        start,symbols=signal_request(day)
        folder,px=fetch(start,symbols,day)
        request=strategy.decide(px,day,cards[-1] if cards else None)
        return append(data,'signals',day,folder,**request)


def mark(data):
    day=prices.last_session(now())
    cards=data['signals']
    history=data['history']
    if day<OPENING or not cards or history and history[-1]['date']>=day:return None
    days,start,symbols,orders=mark_request(history,cards,day)
    folder,px=fetch(start,symbols,day)
    rows=account.advance(history,orders,px,days)
    links={r['date']:r['sha256'] for r in cards if r['entry']<=day}
    return append(data,'marks',day,folder,days=rows,decisions=links)


def view(data,issues=()):
    cards=data['signals']
    rows=data['history']
    last=rows[-1]['date'] if rows else None
    latest=cards[-1] if cards else None
    instant=now()
    warnings=list(issues)
    closed=[d for d,x in dates().items() if instant>=datetime.fromisoformat(x['entry']+'T09:30').replace(tzinfo=NY)]
    missing=[d for d in closed if not any(c['date']==d for c in cards)]
    if FIRST in missing:
        warnings.append('Opening decision missed. All three accounts remain unstarted this year.')
    elif missing:
        warnings.append('Missed reviews on '+', '.join(missing)+'. Prior holdings carried.')
    due=prices.last_session(instant)
    if cards and due>=OPENING and (not last or last<due):
        warnings.append('Latest completed closing marks are overdue.')
    status=('complete' if last==END else 'live' if last else 'selected' if latest else
            'missed' if FIRST in missing else 'pending')
    next_date=None
    if status in ('pending','selected'):next_date=OPENING if latest else FIRST
    if status=='live':next_date=next(d for d in prices.sessions(last,END) if d>last)
    accounts=[]
    for code,name in NAMES.items():
        history=[dict(date=r['date'],value=r['accounts'][code]['value'],stress=r['stress'][code]['value']) for r in rows]
        current=rows[-1]['accounts'][code] if rows else None
        if current:
            holdings=[dict(p,weight=p['value']/current['value']) for p in current['holdings'].values()]
        else:
            holdings=[dict(p,value=None) for p in latest['targets'][code]] if latest else []
        actions=[]
        alerts=list(current['warnings']) if current else []
        if latest:
            prior=next((r for r in reversed(rows) if r['date']<latest['entry']),None)
            basis=prior['accounts'][code]['holdings'] if prior else {}
            actions=strategy.actions(latest,code,basis)
            if not last or last<latest['entry']:
                alerts.append('Targets scheduled for '+latest['entry']+'. Execution is pending.')
        flagged=sum(bool(r['accounts'][code]['warnings']) for r in rows)
        if flagged:alerts.append(f'{flagged} closes had pricing or execution warnings. See the ledger.')
        accounts.append(dict(id=code,name=name,history=history,status=status,nextDate=next_date,
            signal=latest['date'] if latest else None,entry=latest['entry'] if latest else None,
            holdings=holdings,cash=current['cash'] if current else None,fees=current['fees'] if current else None,
            warnings=alerts,verified=True,actions=actions,
            stressValue=history[-1]['stress'] if history else None,
            zeroRecovery=current['zeroRecovery'] if current else None,
            **account.reports(rows,code)))
    return dict(asOf=instant.isoformat(),accounts=accounts,warnings=warnings,mandate=data['mandate']['sha256'])


def publish(data,issues=()):
    previous.atomic(SNAPSHOT,json.dumps(view(data,issues),indent=2,allow_nan=False)+'\n')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['seal','check','sync','publish'])
    cmd=parser.parse_args().action
    errors=[]
    if cmd=='seal':seal()
    if cmd in ('sync','publish'):
        with (DEST/'update.lock').open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_NB|fcntl.LOCK_EX)
            data=audit()
            if cmd=='sync':
                for fn in (select,mark):
                    try:
                        if fn(data):data=audit()
                    except Exception as e:
                        errors.append(f'{fn.__name__} failed. {type(e).__name__} {str(e)[:160]}')
                        data=audit()
            publish(data,errors)
    else:
        data=audit()
        if cmd=='seal':publish(data)
    print(json.dumps(dict(mandate=data['mandate']['sha256'],previous=[A,BG],
        decisions=len(data['signals']),marks=len(data['history']),
        last=data['history'][-1]['date'] if data['history'] else None,errors=errors,
        warnings=view(data,errors)['warnings'])))
    if errors:raise SystemExit(1)


if __name__=='__main__':main()

