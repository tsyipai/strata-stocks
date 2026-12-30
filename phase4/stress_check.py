"""Read-only Phase 4 stress and leaderboard audit.

Run python -B -m phase4.stress_check in the project root. This module never
calls the account simulator, study analysis, or portfolio selection code.
The budget solver and quote reconstruction are from the separate audit path.
"""
import argparse
from collections import Counter, defaultdict
import json
from math import fsum, isfinite, prod
from pathlib import Path

import numpy as np
import pandas as pd

from phase2.check import (CAPITAL, INPUT, KEY, YEARS, budget, digest, near,
                          require, same, verify_picks)
from phase4.check import Prices

BASE = Path(__file__).resolve().parent
RUNS = BASE / 'runs'
EXCLUDED = {'SEC:0001045810': 'NVDA', 'SEC:0000002488': 'AMD'}
# Inputs refer to the same full benchmark. The redistributed cases are
# additional diagnostics, not part of the registered ranking criterion.
RANK_CASES = ('cagr', 'stressCagr', 'zeroCagr', 'omit', 'omitStress')
COLUMNS = (*RANK_CASES, 'redistributed', 'redistributedStress')
COSTS = dict(cagr=.001, stressCagr=.005, zeroCagr=.001, free=0.,
             omit=.001, omitStress=.005, redistributed=.001, redistributedStress=.005)
SAVED = {'cagr': 'net', 'stressCagr': 'stress', 'zeroCagr': 'zero', 'free': 'free'}
IDS = range(1,201)


def alternatives(all_weights, removed):
    """Cash omission and proportional replacement, preserving fund exposure."""
    survivors = {k:w for k,w in all_weights.items() if k not in removed}
    realloc = survivors.copy()
    released = fsum(w for k,w in all_weights.items() if k in removed)
    equities = {k:w for k,w in survivors.items() if not k.startswith('ETF:')}
    remaining = fsum(equities.values())
    if released and remaining:
        for k,w in equities.items():
            realloc[k] += released * (w / remaining)
    near(fsum(survivors.values())+released, fsum(all_weights.values()), 'Omitted stock weight')
    near(fsum(realloc.values()), fsum((all_weights if remaining else survivors).values()),
         'Redirected stock weight')
    return survivors, realloc


def close(opening, book, targets, payoffs, fee_rate, writeoff):
    """Revalue a funded portfolio from gross returns and cash settlement fractions.

    Cash components of a merger stay in the account. Only successor shares
    carry forward for turnover netting. Write-offs destroy the associated
    position after purchase, even when the last quote was carried forward.
    """
    funded, volume, fees = budget(opening, book, targets, fee_rate)
    cash = [funded * (1 - fsum(targets.values()))]
    shares = defaultdict(float)
    for key,w in targets.items():
        gross, successor, dollars, uncertain = payoffs[key]
        if writeoff and uncertain:
            continue
        principal = w * funded
        cash.append(principal * dollars)
        if successor:
            shares[successor] += principal * (1 + gross - dollars)
    ending = fsum([*cash, *shares.values()])
    require(ending > 0 and min(shares.values(), default=0) >= -1e-7, 'Invalid balance')
    return ending, shares, funded, volume, fees


def reconstruct(output, spec, tape, counts):
    assets = dict.fromkeys(COSTS, CAPITAL)
    books = {case:{} for case in COSTS}
    nav = [np.array([CAPITAL])]
    calendar = tape.calendar(12)
    require(len(calendar)==180 and spec['freq']==12, 'Monthly schedule required')
    for j,(row,expected) in enumerate(zip(output['reviews'], calendar, strict=True)):
        year, signal, start, end = expected
        require((row['year'],row['signal'],row['entry'],row['end'])==expected, 'Review date changed')
        if j%12==0:
            symbols, ids = set(),set()
        # Verify reported fills, gains, corporate actions, and annual name limits
        # before reusing the stored gross figures in the stress calculation.
        weights, paths = verify_picks(tape, row, spec, ids, symbols, counts)
        payoffs = {}
        removed = set()
        for p in row['picks']:
            k = p['security']
            require((p['issuer'] in EXCLUDED)==(p['ticker'] in EXCLUDED.values()),
                    'Unexpected identity for a stressed holding')
            if p['issuer'] in EXCLUDED:
                require(EXCLUDED[p['issuer']]==p['ticker'], 'Wrong issuer')
                removed.add(k)
            if p['weight']:
                settlement = paths[k][2]
                payoffs[k] = (p['gross'],p['successor'],settlement,p['unresolved'])
                counts['mixed_settlements'] += int(bool(p['successor']) and settlement>0)
        # Redistribution is a decision about target weights. An unavailable
        # entry leaves its share in cash instead of rewarding later survivors.
        planned = {p['security']:p['target'] for p in row['picks']}
        cash, spread = alternatives(planned, removed)
        cash = {k:w for k,w in cash.items() if k in weights}
        spread = {k:w for k,w in spread.items() if k in weights}
        counts['reviews'] += 1
        counts['reviews_omitted'] += int(weights != cash)
        counts['reviews_reallocated'] += int(cash != spread)
        cases = dict.fromkeys(SAVED, weights)
        cases.update(omit=cash, omitStress=cash, redistributed=spread, redistributedStress=spread)
        for case, targets in cases.items():
            opening = assets[case]
            ending, carry, funded, volume, fees = close(opening, books[case], targets, payoffs,
                                                      COSTS[case], case=='zeroCagr')
            books[case] = carry
            assets[case] = ending
            if case in SAVED:
                near(ending/opening-1, row[SAVED[case]], f'{start} {case} return')
            if case=='cagr':
                near(ending, row['closing'], f'{start} net value')
                near(volume/opening, row['turnover'], f'{start} funding')
                near(fees, row['fees'], f'{start} fees')
                daily = np.full(tape.rows[end]-tape.rows[start], funded*(1-fsum(targets.values())))
                for k,w in weights.items():
                    daily += funded * w * paths[k][0]
                near(ending, daily[-1], f'{start} endpoint')
                nav.append(daily)
    value = np.concatenate(nav)
    same(value, output['nav'], 'Daily base-case marks')
    drawdown = float((value/np.maximum.accumulate(value)).min()-1)
    near(drawdown, output['summary']['drawdown'], 'Base drawdown')
    returns = {k:(v/CAPITAL)**(1/len(YEARS))-1 for k,v in assets.items()}
    return returns,drawdown


def order(board):
    """Highest worst-case excess first, then shallower drawdown, then smaller ID."""
    return sorted(board, key=lambda n:(-board[n][0],-board[n][1],n))


def rank_check(board, summary):
    ranking = order(board)
    for rank,n in enumerate(ranking,1):
        require(summary.at[n,'rank']==rank, f'Wrong rank for trial {n}, expected {rank}')
    return ranking


def read_summary(path):
    summary = pd.read_csv(path).set_index('id')
    require(summary.index.is_unique and set(summary.index)==set(IDS),'Duplicate or missing trial')
    require({'rank','worstGap',*COLUMNS} <= set(summary), 'Missing stress or ranking fields')
    require(set(summary['rank'])==set(IDS), 'Duplicate or missing rank')
    return summary


def run(path=BASE/'summary.csv'):
    stamp = digest(BASE/'plan.json')
    plan = json.loads((BASE/'plan.json').read_bytes())
    ledger = json.loads((RUNS/'manifest.json').read_bytes())
    require(ledger['lock']==stamp and digest(BASE/'PROTOCOL.md')==plan['protocol'], 'Changed plan')
    require(plan['capital']==CAPITAL and plan['bps']==[10,50,0] and plan['ceiling']==20,
            'Unexpected funding or costs')
    require([r['id'] for r in plan['trials']]==list(IDS),'Wrong registered trials')
    file_hash = digest(path)
    summary = read_summary(path)
    counts = Counter()
    data = pd.read_parquet(INPUT,columns=KEY+['issuer','security','sector'])
    tape = Prices(data, counts)
    benchmark = float(prod(1+tape.passive('SPY',y) for y in YEARS)**(1/len(YEARS))-1)
    board = {}
    max_gap = 0.
    for trial in plan['trials']:
        n = trial['id']
        source = RUNS/f'trial-{n:03}.json'
        require(digest(source)==ledger['files'][source.name], f'Changed results {n}')
        item = json.loads(source.read_bytes())
        require(item['lock']==stamp and all(item[k]==v for k,v in trial.items()), f'Changed rule {n}')
        try:
            rates,dd = reconstruct(item['output'],item['spec'],tape,counts)
            gap = min(rates[key] for key in RANK_CASES)-benchmark
            board[n] = (gap,dd)
            checks = {key:rates[key] for key in COLUMNS}
            checks['worstGap'] = gap
            for key,value in [('freeCagr',rates['free']), ('drawdown',dd), ('spyCagr',benchmark)]:
                if key in summary:
                    checks[key] = value
            for key,rate in [('total',rates['cagr']),('stress',rates['stressCagr']),
                             ('zero',rates['zeroCagr']),('free',rates['free']),('spy',benchmark)]:
                if key in summary:
                    near((1+rate)**len(YEARS)-1, summary.at[n,key], key+' cumulative return')
            for key,value in checks.items():
                delta = abs(value-summary.at[n,key])
                require(isfinite(delta) and delta<1e-10, f'{key} differs by {delta}')
                max_gap = max(max_gap,float(delta))
        except Exception as exc:
            raise ValueError(f'Trial {n}: {exc}') from exc
    ranking = rank_check(board,summary)
    forward = json.loads((BASE/'nomination.json').read_bytes())
    selected = plan['trials'][ranking[0]-1]
    require(forward['trial']==ranking[0] and forward['lock']==stamp and
            forward['title']==selected['title'] and forward['spec']==selected['spec'],
            'Prospective research nomination differs from independent ranking')
    require(digest(path)==file_hash and digest(BASE/'plan.json')==stamp,'Files changed during check')
    return dict(trials=len(board), checked_cagrs=len(board)*len(COLUMNS),
                ranks=len(ranking), first=ranking[0], worst_gap_first=board[ranking[0]][0],
                spy_cagr=benchmark, max_abs_error=max_gap, reviews=counts['reviews'],
                omission_reviews=counts['reviews_omitted'], redistribution_reviews=counts['reviews_reallocated'],
                mixed_settlements=counts['mixed_settlements'], unresolved=counts['unresolved'],
                unfilled=counts['unfilled'], max_names=counts['max_distinct'],
                summary_sha256=file_hash, lock=stamp)


def self_test():
    # Partial investment, duplicate recipients, no possible stock replacement,
    # stock plus cash, pure cash, complete write-off and a three-way ranking tie.
    w={'A':.20,'B':.10,'C':.30,'ETF:BIL':.25}
    retained,spread=alternatives(w,{'A'})
    require(retained=={'B':.10,'C':.30,'ETF:BIL':.25}, 'Cash omission')
    near(spread['B'],.15,'Small survivor')
    near(spread['C'],.45,'Large survivor')
    near(spread['ETF:BIL'],.25,'ETF unaffected')
    require(alternatives(w,{'A','B','C'})[1]=={'ETF:BIL':.25},'No survivor')
    pay={'A':(.1,'Y',.4,False),'B':(.2,'Y',0.,False),
         'C':(.2,None,1.2,True),'ETF:BIL':(0.,'ETF:BIL',0.,False)}
    wealth,book,*_=close(100.,{},w,pay,0.,False)
    near(wealth,110.,'Settlement proceeds')
    near(book['Y'],26.,'Successor netting')
    near(close(100.,{},w,pay,0.,True)[0],74.,'Cash write-off')
    near(close(100.,{'C':100.},{},{},.005,False)[0],99.5,'Sell all')
    b={1:(0.,-.4),2:(0.,-.3),3:(0.,-.3),4:(.1,-.5)}
    require(order(b)==[4,2,3,1], 'Ranking tie break')
    inverted=pd.DataFrame({'rank':[4,3,2,1]},index=[1,2,3,4])
    try:rank_check(b,inverted)
    except ValueError:return
    raise ValueError('Altered ranking accepted')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--summary',type=Path,default=BASE/'summary.csv')
    parser.add_argument('--self-test',action='store_true',help='Run synthetic checks only')
    args=parser.parse_args()
    self_test()
    if args.self_test:
        print('Synthetic settlement, write-off, omission, redistribution and rank checks passed.')
    else:
        print(json.dumps(run(args.summary),indent=2,sort_keys=True))
