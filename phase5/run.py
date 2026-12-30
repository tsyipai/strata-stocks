"""Hash-locked, resumable experiment registry. Run python -B -m phase5.run --through 250."""
import argparse
from datetime import datetime,timezone
from hashlib import sha256
import itertools
import json
import os
from pathlib import Path
import tempfile
import numpy as np
from campaign.bridge import verify
from phase2.randoms import sha
from phase2.accounts import evaluate as account
from .engine import BASE,preflight,rules,controls,market as make_market
from .plan import PROTOCOL
from forward27.run import audit as forward_check
from next27.run import audit as additional_check


def evaluate(market,schedule,spec):
    out=account(market,schedule,spec)
    for r,o in zip(out['reviews'],schedule,strict=True):
        r['cuts']=o.cuts
        r['back']=o.back
        r['scale']=o.scale
    return out


ROOT=BASE.parent
PLAN=BASE/'plan.json'
DEFAULT=BASE/'runs'
SOURCES=['ml.py','plan.py','engine.py','run.py','PROTOCOL.md','../phase3/defensive.py','../phase3/etf/observations.csv.gz',
    '../phase3/etf/manifest.json','../phase3/plan.json','../phase3/engine.py','../phase3/ml.py','../phase2/ml.py','../phase3/check.py','models/manifest.json','models/scores.parquet','../phase2/inputs.py',
    '../phase2/inputs.parquet','../phase2/plan.json','../phase2/plan.py','../phase2/engine.py',
    '../phase2/quality/overlay.py','../phase2/quality/daily.csv','../phase2/accounts.py',
    '../frequency/market.py','../frequency/protocol.json','../lab/identity.py','../lab/price_review.py',
    '../lab/target_data.py','../lab/data/quotes.parquet','../lab/data/price_edits.parquet',
    '../study/references.csv','../forward27/ledger/mandate.json']


def read(file):
    return json.loads(file.read_text())


def encode(obj):
    return json.dumps(obj,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()


def save(file,obj,pretty=False):
    data=(json.dumps(obj,sort_keys=True,ensure_ascii=False,allow_nan=False,indent=2).encode() if pretty else encode(obj))+b'\n'
    with tempfile.NamedTemporaryFile(dir=file.parent,delete=False) as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    try:
        try:os.link(f.name,file)
        except FileExistsError:
            if data!=file.read_bytes():raise ValueError(f'Immutable record mismatch {file}')
    finally:os.unlink(f.name)


SOURCES.extend(['../lab/valuation.py','../lab/ledger.py','analysis.py',
    '../lab/data/members.csv','../lab/data/identity_ranges.csv','../lab/data/intervals.csv',
    '../phase4/engine.py','../phase4/plan.py','../phase4/quality/overlay.py','../phase4/quality/daily.csv',
    '../phase4/plan.json','../phase4/ml.py','../next27/ledger/mandate.json','../phase3/stress.py',
    'insiders/build.py','insiders/fetch.py','insiders/manifest.json','insiders/transactions.parquet',
    'insiders/panel.parquet','insiders/quarters.csv'])
SOURCES.extend('models/'+k for k in ['design.json','training.csv','predictions.parquet',
                 'calibration.csv','diagnostics.csv','reliability.csv'])
SOURCES=sorted(set(SOURCES+['../lab/data/identity_events.csv.gz','../lab/data/fund_ids.csv','../lab/data/identity.csv.gz','../lab/data/acquisitions.csv','../lab/data/exit_terms.csv']))

def plan(seal,prints):
    assert sha(BASE/'PROTOCOL.md')==PROTOCOL
    assert all((BASE/p).is_file() for p in SOURCES)
    return dict(name='Strata Phase 5',baseline=seal,trials=rules,controls=controls,
        orderHashes=prints,sources={s:sha(BASE/s) for s in SOURCES},capital=10000,
        sessions=['2010-12-31','2025-12-31'],ceiling=20,execution='next closing auction',
        bps=[10,50,0],stress='total loss on unresolved marks at 10 bps',
        test='One-sided annual paired sign flips against SPY and named control. Holm per family of 250.',
        aspirations=dict(cagr=.18,sharpe=1,drawdown=-.25,winRate=.65,beatSpyAt50bp=True),protocol=PROTOCOL,
        review='Every 10 completed, unique accounts. Never replace a trial on performance.')


def describe(s,ref):
    delta=s['cagr']-ref['cagr']
    draw=s['drawdown']-ref['drawdown']
    stress=(1+s['stress'])**(1/15)-(1+ref['stress'])**(1/15)
    return (f"Annualized return changed by {delta*100:+.2f} points versus the control. "
            f"The maximum drawdown was {abs(draw)*100:.2f} points {'shallower' if draw>=0 else 'deeper'}. "
            f"At 50 bp per side the annualized gap was {stress*100:+.2f} points.")


def primary(t):
    return t['output']['summary']


def review(batch,baseline,hashes):
    best=max(batch,key=lambda t:primary(t)['cagr'])
    safe=max(batch,key=lambda t:primary(t)['drawdown'])
    control=lambda t:primary(baseline[t['control']])
    improved=sum(primary(t)['cagr']>control(t)['cagr'] for t in batch)
    robust=sum(primary(t)['stress']>control(t)['stress'] for t in batch)
    both=sum(primary(t)['cagr']>control(t)['cagr'] and primary(t)['drawdown']>control(t)['drawdown'] for t in batch)
    gaps=sum(primary(t)['unresolved'] for t in batch)
    note=(f"{improved} improved annualized returns versus their own controls and {both} improved both returns and drawdown. "
          f"{robust} beat their controls at higher costs. "
          f"#{best['id']} led at {primary(best)['cagr']:.2%} annualized. "
          f"#{safe['id']} had the shallowest decline at {primary(safe)['drawdown']:.2%}. "
          f"{gaps} position intervals had unresolved marks.")
    n=batch[-1]['id']
    nextstep='Run paired tests and independent audit.' if n==250 else f"Proceed to {rules[n]['group'].lower()} with unchanged rules."
    return dict(through=n,note=note,next=nextstep,hashes=hashes)


def paired(items,baseline):
    signs=np.asarray(list(itertools.product((-1.,1.),repeat=15)))
    def test(diff):
        return float(np.mean(signs@diff>=np.sum(diff)-1e-12))
    rows=[]
    for t in items:
        annual=t['output']['annual']
        ref=baseline[t['control']]['output']['annual']
        excess=[a['net']-a['spy'] for a in annual]
        delta=[a['net']-b['net'] for a,b in zip(annual,ref,strict=True)]
        rows.append(dict(id=t['id'],p=test(excess),controlP=test(delta)))
    assert len(rows)==250
    for raw,adj in [('p','holm'),('controlP','controlHolm')]:
        worst=0.
        for i,t in enumerate(sorted(rows,key=lambda r:r[raw])):
            worst=max(worst,min(1.,(len(rows)-i)*t[raw]))
            t[adj]=worst
    return rows


def run(folder,through,replay):
    if not __debug__:raise RuntimeError('Checks require assertions enabled')
    folder.mkdir(parents=True,exist_ok=True)
    seal=verify()
    forward_check()
    additional_check()
    market=make_market()
    schedules,prints=preflight(market)
    locked=plan(seal,prints)
    save(PLAN,locked,True)
    stamp=sha(PLAN)
    print('Locked',stamp,'distinct paths',len(prints),flush=True)
    cache={}
    items=[]
    journal=[]
    if through==0:return
    for key in controls:
        path=folder/f'control-{key}.json'
        obj=read(path) if path.exists() and not replay else dict(spec=controls[key],
            output=evaluate(market,schedules[key],controls[key]),lock=stamp)
        assert obj['lock']==stamp and obj['spec']==controls[key]
        save(path,obj)
        cache[key]=obj
    for t in rules[:through]:
        n=t['id']
        path=folder/f'trial-{n:03}.json'
        if not path.exists() or replay:
            out=evaluate(market,schedules[str(n)],t['spec'])
            s=out['summary']
            ref=primary(cache[t['control']])
            obj=dict(**t,output=out,lock=stamp,conclusion=describe(s,ref))
            save(path,obj)
        else:
            obj=read(path)
            assert obj['lock']==stamp and all(obj[k]==v for k,v in t.items())
        items.append(obj)
        journal.append(dict(id=n,title=t['title'],sha256=sha(path),conclusion=obj['conclusion']))


        if n%10==0:
            hashes=[r['sha256'] for r in journal[-10:]]
            checkpoint=review(items[-10:],cache,hashes)
            save(folder/f'review-{n:03}.json',checkpoint,True)
            print(n,checkpoint['note'],checkpoint['next'],flush=True)
    if through==250:
        save(folder/'family.json',paired(items,cache),True)
        save(folder/'journal.json',journal,True)
        outputs={p.name:sha(p) for p in sorted(folder.glob('*.json')) if p.name!='manifest.json'}
        save(folder/'manifest.json',dict(lock=stamp,files=outputs),True)
    assert sha(PLAN)==stamp and plan(verify(),prints)==locked
    forward_check()
    additional_check()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--through',type=int,default=250,choices=range(0,251,10))
    parser.add_argument('--folder',type=Path,default=DEFAULT)
    parser.add_argument('--replay',action='store_true',help='Reprice all saved records and compare bytes.')
    opts=parser.parse_args()
    try:run(opts.folder,opts.through,opts.replay)
    except Exception as e:
        now=datetime.now(timezone.utc).isoformat()
        if opts.folder.exists():
            save(opts.folder/('failure-'+now.replace(':','-')+'.log'),dict(utc=now,error=repr(e),through=opts.through))
        raise

if __name__=='__main__':main()

