"""Check the descriptive leaderboard, paired columns and omission stress independently.

The verifier reconstructs eight outcomes per account, using the separate
budget solver, ETF paths and settlement accounting from earlier audits.
"""
import argparse
from collections import Counter
import json
from math import isfinite, prod
from pathlib import Path

import pandas as pd

from phase2.check import CAPITAL, INPUT, KEY, YEARS, digest, near, require
from phase4.check import Prices
from phase4.stress_check import COLUMNS, EXCLUDED, RANK_CASES, close, rank_check, reconstruct, self_test

BASE = Path(__file__).resolve().parent
RUNS = BASE / 'runs'
IDS = range(1,251)


def agreement(summary, item, family, controls):
    """Ensure the public summary agrees with the locked accounts and family tests."""
    n = item['id']
    row = summary.loc[n]
    y = item['output']['summary']
    c = controls[item['control']]
    for field in ['group','title','control','hypothesis']:
        require(row[field]==item[field], f'Trial {n} {field}')
    for field, value in item['spec'].items():
        require(row[field]==value, f'Trial {n} spec {field}')
    reviews = item['output']['reviews']
    weight = sum(p['weight'] for r in reviews for p in r['picks']
                 if not p['security'].startswith('ETF:')) / len(reviews)
    for field, value in dict(**y, **family[n], deltaCagr=y['cagr']-c['cagr'],
                             deltaDD=y['drawdown']-c['drawdown'], stockWeight=weight,
                             etfWeight=y['exposure']-weight,restores=sum(len(r['back']) for r in reviews)).items():
        if field!='id':
            near(value,row[field],f'Trial {n} {field}')
    goals = (y['cagr']>=.18 and y['sharpe']>1 and y['drawdown']>-.25
             and y['wins']/15>.65 and y['stress']>y['spy'])
    require(row['aspirations']==goals, f'Trial {n} aspirations')
    supported = goals and row.worstGap>0 and row.holm<=.05 and row.controlHolm<=.05 and not y['unresolved']
    if 'supported' in row:
        require(row['supported']==supported, 'Incorrect historical support flag')
    return int(supported)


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
    family = {x['id']:x for x in json.loads((RUNS/'family.json').read_bytes())}
    require(set(family)==set(IDS),'Incomplete family')
    controls = {k:json.loads((RUNS/f'control-{k}.json').read_bytes())['output']['summary']
                for k in plan['controls']}
    board = {}
    max_gap = 0.
    for trial in plan['trials']:
        n = trial['id']
        source = RUNS/f'trial-{n:03}.json'
        require(digest(source)==ledger['files'][source.name], f'Changed results {n}')
        item = json.loads(source.read_bytes())
        require(item['lock']==stamp and all(item[k]==v for k,v in trial.items()), f'Changed rule {n}')
        try:
            counts['supported'] += agreement(summary,item,family,controls)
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
    if (BASE/'nomination.json').exists():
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
                supported=counts['supported'], summary_sha256=file_hash, lock=stamp)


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
