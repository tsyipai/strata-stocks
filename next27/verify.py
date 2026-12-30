"""Offline second check of the sealed H–J ledger and the quote evidence supporting it."""
from collections import Counter
from datetime import datetime
from hashlib import sha256
from math import fsum,isclose,isfinite
import json
from zipfile import ZipFile
import numpy as np
import pandas as pd
from scipy.stats import rankdata
from forward27.book import require
from forward27 import prices
from lab.target_paper import digest
from phase2.check import budget
from . import run

PINNED='b8114c8bf7406de9f4ee845e2e1c45eacbba8ed44049cab2eef75792a3310124'


def close(a,b):
    require(isclose(a,b,abs_tol=1e-7,rel_tol=1e-11),f'Different valuations {a:g} and {b:g}')


def quotes(record,checked):
    root=run.DEST/'evidence'/record['source']/'quotes'
    meta=json.loads((root/'manifest.json').read_text())
    saved=pd.read_parquet(root/'close.parquet')
    with ZipFile(root/'raw.zip') as archive:
        members=[s+'.json' for s,m in meta['sources'].items() if m['sha256']]
        require(sorted(members)==sorted(archive.namelist()),'Unexpected raw evidence files')
        for symbol,m in meta['sources'].items():
            require(m['url']==prices._url(symbol),'Changed provider URL')
            if not m['sha256']:
                require(m['issue'] and saved[symbol].isna().all(),'Unexplained missing API response')
                checked['missing_source']+=1
                continue
            raw=archive.read(symbol+'.json')
            require(sha256(raw).hexdigest()==m['sha256'],'Broken quote source digest')
            try:
                values=prices._read(symbol,raw,list(saved.index),datetime.fromisoformat(m['received']))
            except (ValueError,KeyError,IndexError,TypeError,OverflowError):
                require(m['issue'] and saved[symbol].isna().all(),'Unexpected quote data after provider error')
                checked['invalid_source']+=1
            else:
                np.testing.assert_array_equal(saved[symbol].to_numpy(),values.to_numpy())
                checked['verified_source']+=1
    return saved


def compare_signal(px,companies,r,paused,checked):
    names=companies.index.tolist()
    arr=px[names].to_numpy(float)[-253:]
    good=np.isfinite(arr).all(axis=0)&(arr>0).all(axis=0)
    prices_=arr[:,good]
    data=companies.loc[good]
    symbols=list(data.index)
    require(len(symbols)==r['eligible'],'Wrong formation universe')
    recent=prices_[-1]/prices_[-22]-1
    momentum=rankdata(prices_[-22]/prices_[0]-1)/len(symbols)
    observed=data.n_tone.notna().to_numpy()
    require(observed.sum()==r['covered'],'Wrong news sample size')
    tilt=np.zeros(len(symbols))
    tilt[observed]=rankdata(data.n_tone[observed].to_numpy())/observed.sum()-.5
    short=(rankdata(recent)/len(symbols)-.5)*observed
    scores=dict(H=momentum+.45*((tilt+short)/2),I=momentum+.225*short,J=momentum)
    positions={t:i for i,t in enumerate(symbols)}
    if r['date']==run.FIRST:
        for code,score in scores.items():
            choices=[]
            issuers=set()
            sectors=Counter()
            for i in sorted(range(len(symbols)),key=lambda i:(-score[i],symbols[i])):
                stock=data.iloc[i]
                if stock.issuer in issuers or sectors[stock.sector]>=2:continue
                issuers.add(stock.issuer)
                sectors[stock.sector]+=1
                choices.append(symbols[i])
                if len(choices)==12:break
            require(choices==[x['ticker'] for x in r['initial'][code]],'Opening basket differs')
            for p in r['initial'][code]:
                close(score[positions[p['ticker']]],p['score'])
            checked['opening_baskets']+=1
    else:
        spy=px.SPY.iloc[-1]/px.SPY.iloc[-22]-1
        returns=prices_[1:]/prices_[:-1]-1
        sigma=lambda i,k:float(np.std(returns[-k:,i],ddof=1))
        for p in r['initial']['J']:
            t=p['ticker']
            if t not in positions:continue
            i=positions[t]
            shock=(recent[i]<-.06 and sigma(i,21)>1.2*sigma(i,126))
            peer=np.median(recent[data.sector.to_numpy()==p['sector']])
            if shock:paused.add(t)
            elif recent[i]>max(peer,spy):paused.discard(t)
            checked['recovery_checks']+=1
    require(set(r['paused'])==paused,'Wrong paused names')
    for code in 'HIJ':
        names={p['ticker'] for p in r['initial'][code]}&positions.keys()
        if code=='J':names-=paused
        require({p['ticker'] for p in r['targets'][code]}==names,'Changed slot membership')
        checked['basket_checks']+=1


def compare_price(days,px,targets,books,checked):
    for day in days:
        d=day['date']
        for key,rate in (('accounts',.001),('stress',.005)):
            for code in 'HIJ':
                dated=day[key][code]
                cash,wallet=books.get((key,code),(10000.,{}))
                marked={}
                stale=False
                for name,(amount,start) in wallet.items():
                    price,entry=px.at[d,name],px.at[start,name]
                    if not all(isfinite(p) and p>0 for p in (price,entry)):
                        stale=True
                        marked[name]=(amount,start)
                    else:
                        marked[name]=(amount*price/entry,d)
                    close(dated['pnl'][name],marked[name][0]-amount)
                gross={k:p[0] for k,p in marked.items()}
                fee=0.
                if d in targets and not stale:
                    weights={p['ticker']:1/12 for p in targets[d][code] if px.at[d,p['ticker']]>0}
                    capital,volume,fee=budget(cash+fsum(gross.values()),gross,weights,rate)
                    close(volume,fsum(abs(v) for v in dated['trades'].values()))
                    cash=capital*(1-fsum(weights.values()))
                    marked={k:(v*capital,d) for k,v in weights.items()}
                close(cash,dated['cash'])
                close(fee,dated['charged'])
                close(cash+fsum(m[0] for m in marked.values()),dated['value'])
                require(marked.keys()==dated['holdings'].keys(),'Wrong stock roster')
                for k,(v,obs) in marked.items():
                    close(v,dated['holdings'][k]['value'])
                    require(obs==dated['holdings'][k]['observed'],'Misdated price')
                books[key,code]=(cash,marked)
                checked['daily_balances']+=1


def verify():
    state=run.audit()
    require(state['mandate']['sha256']==PINNED,'Mandate differs from original record')
    run.verify_news()
    companies=run.strategy.context(run.FIRST).set_index('ticker')
    checked=Counter(verified_source=0,daily_balances=0,basket_checks=0)
    books={}
    paused=set()
    targets={}
    for card in state['signals']:
        compare_signal(quotes(card,checked),companies,card,paused,checked)
        targets[card['entry']]=card['targets']
    for mark in state['marks']:
        compare_price(mark['days'],quotes(mark,checked),targets,books,checked)
    return dict(mandate=PINNED,stock_universe=len(companies),tone_coverage=int(companies.n_tone.count()),
                signals=len(state['signals']),marks=len(state['history']),checks=checked)


if __name__=='__main__':print(json.dumps(verify(),indent=2))

