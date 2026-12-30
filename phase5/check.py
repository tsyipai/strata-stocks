"""Read-only verification of Phase 5 forecast clocks, orders, account paths and tests.

Run python -B -m phase5.check. No estimators are fitted here. The trading
signal panel and documented economic repairs are shared inputs. Holdings,
execution, costs, statistics and inference are recomputed by the audit path.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import rankdata
from threadpoolctl import threadpool_limits

from next27.run import audit as audit_paper
from next27.verify import PINNED
from phase2.check import (CAPITAL, INPUT, KEY, LAST, SEAL, YEARS, check_inputs,
                          digest, near, require, same, sign_p, verify_picks)
from phase3.check import RATES, PAPER_BG, account_step, measure, seals
from phase4.check import (FUND_SET, MarketState, Prices, Selection as Basket, clock, cohort,
                          read, reserve, slot_weights, suspend, reopen as legacy_reopen)

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
MODELS = HERE / 'models'
N = 250
MODEL_IDS = [f'm{i:02}' for i in range(1, 41)]
HORIZONS = ((3,6), (1,3,6), (3,), (1,3), (1,3), (1,3), (1,3), (1,3))


def verify_seals():
    seals()
    require(audit_paper()['mandate']['sha256'] == PINNED, 'H–J paper seal')


def final_dates(frame, hs):
    d = clock(frame, hs)
    for h in hs:
        impaired = frame.ticker.eq('ARNC') & (
            frame.entry.eq('2020-03-31') | frame[f'y_end{h}'].eq('2020-03-31'))
        absent = frame[[f'y_ret{h}',f'y_spy{h}']].isna().any(axis=1)
        d[(impaired | absent).to_numpy()] = np.datetime64('NaT','D')
    return d


def outcomes(task, t):
    one, quarter = t.y_ret1, t.y_ret3
    if task == 0:
        y = (quarter-t.y_spy3 > .002) & (t.y_ret6-t.y_spy6 > .002)
    elif task == 1:
        y = (one > 0) & (quarter > 0) & (t.y_ret6 > 0) & (t.y_ret6 > t.y_spy6)
    elif task == 2:
        g = quarter.groupby(t.date)
        y = g.rank() > .75*g.transform('size')
    elif task == 3:
        def winner(v):
            return v > v.groupby([t.date,t.sector]).transform('median')
        y = winner(one) & winner(quarter)
    elif task == 4:
        y = (one-t.y_spy1 >= -.08) & (quarter-t.y_spy3 >= -.08)
    elif task == 5:
        y = (one > -.07) & (quarter > -.12)
    elif task == 6:
        y = (one > .002) & (quarter > t.y_spy3)
    else:
        require(task==7,'Unknown objective')
        y = (one > .002) & ((1+quarter) > 1.01*(1+one))
    return np.asarray(y, float)


def optimal_blend(x, y, dates, weights):
    """Test first-order optimality on the simplex without using the fitting code."""
    require(min(weights)>=0, 'Negative blend')
    near(1.,sum(weights),'Blend total')
    if len(x)==0:
        same(weights, np.ones(3)/3, 'Cold start')
        return
    _, inverse, size = np.unique(dates,return_counts=True,return_inverse=True)
    residual = (x @ weights-y) / (size[inverse]*len(size))
    gradient = x.T @ residual + .00025*(weights-1/3)
    near(min(gradient), gradient @ weights, 'Nonoptimal ensemble')


def check_ml(data, counts):
    info = read(MODELS/'manifest.json')
    require([d['model'] for d in info['models']] == MODEL_IDS, 'Unexpected model IDs')
    for folder, entries in [(ROOT, info['source']), (MODELS, info['artifacts']),
                            (HERE/'insiders', read(HERE/'insiders/manifest.json')['files'])]:
        for key, value in entries.items():
            require(digest(folder/key) == value, f'Changed input or prediction file {key}')
    sample = data.date >= '2010-12'
    keys = data.loc[sample, KEY].reset_index(drop=True)
    require(len(keys) == 88090, 'Forecast sample')
    raw = pd.read_parquet(MODELS/'predictions.parquet')
    ranked = pd.read_parquet(MODELS/'scores.parquet')
    for df in (raw, ranked):
        require(df[KEY].equals(keys) and list(df) == KEY+MODEL_IDS, 'Wrong forecast ordering')
        a = df[MODEL_IDS].to_numpy()
        require(np.isfinite(a).all() and a.min()>=0 and a.max()<=1, 'Invalid predictions')
    for day, group in raw.groupby('date'):
        expected = rankdata(group[MODEL_IDS].to_numpy(), axis=0)/len(group)
        same(expected, ranked.loc[group.index, MODEL_IDS], f'{day} forecast ranks')
    counts['scores'] = len(keys)*len(MODEL_IDS)
    training = pd.read_csv(MODELS/'training.csv').set_index(['model','year']).sort_index()
    require(len(training) == 600 and training.index.is_unique, 'Annual fits')
    diagnostics = pd.read_csv(MODELS/'diagnostics.csv').set_index('model')
    require(len(diagnostics)==40 and diagnostics.index.is_unique, 'Diagnostics')
    test_year = keys.date.str[:4].astype(int) + keys.date.str[5:7].eq('12').astype(int)
    times = data.date.to_numpy(dtype='datetime64[D]')
    labels = data[['ticker','sector','date','entry']+[k for k in data if k.startswith('y_')]]
    for task,hs in enumerate(HORIZONS):
        final = final_dates(labels,hs)
        names = MODEL_IDS[5*task:5*task+5]
        votes = raw[names].to_numpy()
        base = votes[:,:3]
        same(base.mean(axis=1),votes[:,3],'Equal-weight ensemble')
        for year in YEARS:
            served = test_year == year
            cutoff = keys.loc[served,'date'].min()
            valid, days = cohort(times, final, cutoff)
            used = labels[valid]
            y = outcomes(task,used)
            check = dict(task=task,cutoff=cutoff,earliest=str(days[0]),latest=str(days[-1]),
                         eligible_rows=len(used),months=len(days),observations=int(served.sum()),
                         available=max(used[f'y_known{h}'].max() for h in hs),
                         latest_end=max(used[f'y_end{h}'].max() for h in hs))
            history = valid[sample]
            for i,model in enumerate(names):
                fit = training.loc[model,year]
                for col, expected in check.items():
                    require(expected == fit[col], f'{model} {year} fit mismatch {col}')
                near(y.mean(), fit.baseline, 'Training frequency')
                require(fit.stack_rows == (history.sum() if i==4 else 0), 'Ensemble history')
                counts['fitted_folds' if i<3 else 'ensemble_folds'] += 1
            blend = np.array([fit.w_base,fit.w_disclosure,fit.w_tree])
            optimal_blend(base[history],y[sample[valid]],times[sample][history],blend)
            same(base[served] @ blend, votes[served,4], f'{year} adaptive blend')
        valid = final[sample] <= np.datetime64(LAST)
        y = outcomes(task,labels[sample][valid])
        years = test_year[valid]
        for m in names:
            baseline = years.map(training.loc[m].baseline).to_numpy()
            losses = (y - np.vstack([raw.loc[valid,m].to_numpy(),baseline,base[valid,0]]))**2
            for start, prefix in ((2011,''),(2021,'recent_')):
                err,constant,linear = losses[:,years >= start].mean(axis=1)
                n = int((years>=start).sum())
                metrics = dict(paired=n, error=err,baseline_error=constant,price_error=linear,
                               skill=1-err/constant, incremental=1-err/linear,
                               unavailable=int((test_year>=start).sum())-n)
                for field, value in metrics.items():
                    near(value, diagnostics.loc[m,prefix+field], f'{m} {prefix}{field}')
            counts['forecast_pairs'] += len(y)
    return ranked


class Selection(Basket):
    def __init__(self,data,ranks):
        from phase5.engine import frame
        z = frame().sort_values(KEY).reset_index(drop=True)
        source = data.loc[data.date >= '2010-12'].reset_index(drop=True)
        require(not any(k.startswith('y_') for k in z), 'Outcome in trading inputs')
        require(source[KEY].equals(z[KEY]) and z[KEY].equals(ranks[KEY]), 'Trading universe')
        same(ranks[MODEL_IDS], z[MODEL_IDS], 'Forecasts in trading inputs')
        for col in ['security','issuer','sector','entry']:
            require((z[col]==source[col]).all(),f'Trading inputs changed {col}')
        same(source.x_mom,z.momentum,'Momentum baseline')
        for k in MODEL_IDS[:10]:
            same((source.x_mom+ranks[k])/2,z['entry_'+k],f'Entry score {k}')
        for k in z:
            if k.startswith('news_') and k[-1].isdigit():
                missing = source.n_tone.isna()
                same(source.loc[missing,'x_mom'],z.loc[missing,k],'Uncovered news must be neutral')
            if k.startswith('ins_'):
                _,base,field = k.split('_')
                tilt = (z.i_net30-z.i_net180)*.5 if field=='change' else z['i_'+field]
                same(.15*tilt,z[k]-z['fund_'+base],'Insider tilt')
        same(z.momentum+.5*(z.combined-z.momentum),z.shrink,'Scaled composite')
        same(z.momentum+2*z.combined,z.noNews+z.noFund+z.noFilings,'Ablation decomposition')
        self.data = z
        cols = ['ret5','ret21','ma50','ma200','ind21','rel63','pull','vol21','vol63','vol126',
                'x_mvol','beta','worst','sector','security','x_cpi']
        self.raw = list(z[cols+MODEL_IDS].itertuples(index=False))
        self.by_day = {(r.date,r.security):r.Index for r in z[['date','security']].itertuples()}
        self.groups = z.groupby('date').indices
        self.meta = list(zip(source.ticker,source.security,source.issuer,source.sector))
        self.filings = [(f if isinstance(f,str) else None,a if isinstance(a,str) else None)
                        for f,a in zip(source.filing_date, source.accession)]


def reopen(rule,reason,r,elapsed,prior,spy):
    if rule in MODEL_IDS:
        return getattr(r,rule)>2/3
    return legacy_reopen(rule,reason,r,elapsed,prior,spy)


class Policy:
    def __init__(self, selected, spec, tape):
        self.selected, self.spec, self.tape = selected, spec, tape
        self.initial = {}
        self.live = {}
        self.paused = {}

    def verify(self, row, i, counts):
        spec, z, tape = self.spec, self.selected, self.tape
        signal = row['signal']
        size = spec['slots']
        basket = z.eligible(spec['signal'],size,spec['limit'])[signal]
        rows = [z.raw[idx] for idx,_ in basket.values()]
        if i%12 == 0:
            self.initial = {r.security:size-j for j,r in enumerate(rows)}
            self.paused.clear()
        weights = slot_weights(spec['weight'],self.initial,rows,size)
        out, back, cuts = {}, [], []
        reason, rule = spec['exit'], spec['reentry']
        index = tape.rows[signal]
        spy = tape.raw[index,tape.columns['SPY']]/tape.raw[index-21,tape.columns['SPY']]-1
        for name,r,weight in zip(basket,rows,weights,strict=True):
            k = r.security
            if i%12 and reason != 'none':
                if suspend(reason,r):
                    if k not in self.paused:
                        self.paused[k] = i
                elif k in self.paused:
                    elapsed = i-self.paused[k]
                    prior = z.by_day.get((self.last_signal,k))
                    if reopen(rule,reason,r,elapsed,z.raw[prior] if prior is not None else None,spy):
                        back.append(dict(rule=rule, ticker=name, elapsed=elapsed))
                        del self.paused[k]
                if k in self.paused:
                    cuts.append(dict(ticker=name,reason=reason,scale=0))
                    continue
            if weight*row['scale']>1e-10:
                out[name] = weight*row['scale']
        picks = {p['security']:p['ticker'] for p in row['picks']}
        exits = {}
        for security, ticker in self.live.items():
            if security in picks:
                continue
            if i%12==0:
                why = 'Annual reselection'
            elif security in self.paused:
                why = 'Sell · '+reason
            elif not row['scale']:
                why = 'Market exposure cut'
            elif (signal,security) not in z.by_day:
                why = 'No longer eligible'
            else:
                why = 'Rank or portfolio limit'
            exits[ticker] = why
        require({x['ticker']:x['reason'] for x in row['exits']}==exits,f'{signal} exit explanations')
        require(row['reserved']==max(row['used'],len(self.initial)), f'{signal} reserve count')
        counts['checked_exits'] += len(exits)
        self.live = picks
        self.last_signal = signal
        require(back==row['back'] and cuts==row['cuts'], f'{signal} sales and re-entries')
        live = {p['ticker']:p['target'] for p in row['picks'] if p['ticker'] not in FUND_SET}
        require(live.keys()==out.keys(), f'{signal} incorrect active slots')
        for k,v in out.items():
            near(v,live[k],f'{signal} {k} weight')
        counts['checked_reentries'] += len(back)
        counts['checked_pauses'] += len(cuts)
        counts['checked_stock_weights'] += len(live)


def replay(tape, selected, spec, output, counts):
    schedule = tape.calendar(spec['freq'])
    reviews = output['reviews']
    require(spec['freq'] == 12 and spec['method']=='hold', 'Unexpected rebalancing')
    require(len(output['annual']) == len(YEARS), 'Annual coverage')
    require(10 <= spec['slots'] <= 18 and spec['size']==20 and spec['limit']==2, 'Portfolio size')
    wealth = dict.fromkeys(RATES, CAPITAL)
    book = {k:{} for k in wealth}
    daily = [np.array([CAPITAL])]
    prior, positions, annual = {}, [], []
    policy = Policy(selected, spec, tape)
    for i, (row, dates) in enumerate(zip(reviews, schedule, strict=True)):
        year, signal, entry, end = dates
        require(tuple(row[k] for k in ('year','signal','entry','end')) == dates, f'{i} review timing')
        if i%12 == 0:
            opening, ids, symbols = wealth.copy(), set(), set()
        picks = row['picks']
        reserve(spec, row, counts, selected.state)
        current = {p['security']:p['ticker'] for p in picks}
        require(Counter(e['ticker'] for e in row['exits']) ==
                Counter(prior[k] for k in prior.keys()-current.keys()), f'{entry} exits')
        prior = current
        targets, paths = verify_picks(tape, row, spec, ids, symbols, counts)
        require(row['used'] <= row['reserved'] <= row['budget'] == 20, f'{entry} reservation')
        require(sum(not k.startswith('ETF:') for k in ids) <= spec['slots'], f'{entry} stock churn')
        selected.validate(spec, row, counts)
        policy.verify(row, i, counts)
        positions.extend(picks)
        n = tape.rows[end] - tape.rows[entry]
        for key in RATES:
            wealth[key], book[key], values = account_step(
                wealth[key], book[key], targets, paths, key, n, row)
            if values is not None:
                daily.append(values)
        if i%12 == 11:
            record = output['annual'][year-2011]
            require(record['year'] == year, f'{year} annual date')
            for label in RATES:
                near(wealth[label]/opening[label]-1, record[label], f'{year} {label}')
            for benchmark in ('SPY', 'QQQ'):
                near(tape.passive(benchmark,year), record[benchmark.lower()], f'{year} {benchmark}')
            annual.append(wealth['net']/opening['net']-1)
    nav = np.concatenate(daily)
    require(len(nav) == tape.rows[LAST]-tape.rows[schedule[0][2]]+1 and np.all(nav>0), 'Incomplete equity')
    same(nav, output['nav'], 'Daily balances')
    counts['daily_balances'] += len(nav)
    counts['accounts'] += 1
    counts['reviews'] += len(reviews)
    counts['max_dollar_error'] = max(counts['max_dollar_error'], float(abs(nav-output['nav']).max()))
    annual = np.array(annual)
    measure(tape, positions, schedule, annual, nav, wealth, counts, output)
    return annual


RUNS = HERE/'runs'


def paired(trials, controls, tape, rules, counts):
    rows = read(RUNS/"family.json")
    table = {r["id"]:r for r in rows}
    require(set(trials) == set(table) and len(rows) == N, "Incomplete family")
    spy = np.array([tape.passive("SPY", y) for y in YEARS])
    for raw,adjust in (("p","holm"),("controlP","controlHolm")):
        values = []
        for i, annual in trials.items():
            comparator = spy if raw == "p" else controls[rules[i]["control"]]
            p = sign_p(annual-comparator)
            near(p,table[i][raw],f"Trial {i} {raw}")
            values.append((p,i))
        maximum = 0.
        for rank,(p,i) in enumerate(sorted(values)):
            maximum = max(maximum,min(1.,p*(N-rank)))
            near(maximum,table[i][adjust],f"Trial {i} {adjust}")
            counts["paired_tests"] += 1


GROUPS = {'Earnings and insiders':40, 'News':40, 'Machine learning':40,
          'Sales and re-entry':35, 'Diversification':30, 'Market regimes':25,
          'Economic environments':20, 'Robustness':20}
PROTOCOL = 'a7b50ab3debad4585ac1fe7e9d96fee84374feb1460fe02e79e807a526c78ac1'


def distinct(orders, names, earlier):
    require(set(orders)==set(names) and len(orders)==len(set(orders.values())), 'Nonunique order path')
    overlap = [k for k,h in orders.items() if k.isdigit() and h in earlier]
    require(not overlap, f'Trial duplicates an earlier study {overlap}')


def registered(plan, counts):
    require(plan['baseline']['seal']==SEAL and plan['capital']==CAPITAL and plan['ceiling']==20
            and plan['bps']==[10,50,0] and plan['sessions']==['2010-12-31','2025-12-31'],
            'Unexpected study terms')
    for name, h in plan['sources'].items():
        require(digest(HERE/name)==h, f'Study input drift {name}')
    require(digest(HERE/'PROTOCOL.md')==plan['protocol']==PROTOCOL, 'Evaluation contract changed')
    rules = {r['id']:r for r in plan['trials']}
    require(len(plan['trials'])==N and list(rules)==list(range(1,N+1)), 'Missing trial')
    require([r['group'] for r in rules.values()]==list(Counter(GROUPS).elements()), 'Trial groups')
    orders = plan['orderHashes']
    prior = {h for i in (2,3,4) for h in read(ROOT/f'phase{i}/plan.json')['orderHashes'].values()}
    distinct(orders,[*plan['controls'], *map(str,rules)],prior)
    for i,r in rules.items():
        ref = plan['controls'][r['control']]
        spec = r['spec']
        require((spec['defense']!='none')==(211<=i<=230),'Unplanned ETF trial')
        if 121<=i<=155:
            require(spec['reentry']!='none' and spec['exit']!='none' and
                    dict(spec,reentry='none')==ref and dict(ref,exit='none')==plan['controls']['combined'],
                    'Re-entry comparison changed')
        elif 211<=i<=230:
            require(dict(spec,defense='none')==ref,'Cash comparison changed')
    counts.update(distinct_orders=len(orders), prior_distinct_orders=len(prior),
                  locked_sources=len(plan['sources']))
    return rules


def stock_orders(output):
    return [sorted((p['security'],p['ticker'],p['target'],p['weight']) for p in r['picks']
                   if p['ticker'] not in FUND_SET) for r in output['reviews']]



def check_runs(tape,selection,through,counts):
    selection.state = MarketState(tape,selection)
    macros = selection.data.groupby('date').first()
    flags = dict(curve=macros.x_spread.lt(0),slump=macros.x_production.lt(0),
                 jobs=macros.x_unemployment.diff(3).ge(.3-1e-10),
                 squeeze=macros.x_cpi.gt(.03)&macros.x_payroll.lt(.012),
                 disinflation=macros.x_cpi.lt(.02))
    for name, column in flags.items():
        for day, alert in column.items():
            selection.state.scales[day][name] = .5 if alert else 1.
    plan = read(HERE/'plan.json')
    rules = registered(plan,counts)
    lock = digest(HERE/'plan.json')
    orders = plan['orderHashes']

    def validate(entry, name):
        require(entry["lock"] == lock, f"Wrong study lock {name}")
        out = entry["output"]
        path = [(r["entry"],sorted((p["security"],p["ticker"],round(p["target"],10)) for p in r["picks"]))
                for r in out["reviews"]]
        require(sha256(json.dumps(path).encode()).hexdigest() == orders[name], f"Order drift {name}")
        try:
            return replay(tape, selection, entry["spec"], out, counts)
        except Exception as error:
            raise ValueError(f"Account {name}: {error}") from error

    controls, trials, stock = {}, {}, {}
    for name,spec in plan["controls"].items():
        control = read(RUNS/f"control-{name}.json")
        require(control["spec"] == spec, f"Changed control {name}")
        controls[name] = validate(control,name)
        stock[name] = stock_orders(control['output'])
    counts["control_unresolved"] = counts["unresolved"]
    for i in range(1,through+1):
        entry = read(RUNS/f"trial-{i:03}.json")
        require(all(entry[k] == v for k,v in rules[i].items()), f"Changed definition {i}")
        trials[i] = validate(entry,str(i))
        if 211<=i<=230:
            require(stock_orders(entry['output'])==stock[entry['control']],f'Trial {i} matched stocks')
            counts['matched_etf_reviews'] += len(entry['output']['reviews'])
    counts["trial_unresolved"] = counts["unresolved"]-counts["control_unresolved"]
    counts.update(trials=len(trials),controls=len(controls))
    if through == N:
        paired(trials,controls,tape,rules,counts)
        manifest = read(RUNS/"manifest.json")
        files = {p.name:digest(p) for p in RUNS.glob("*.json") if p.name != "manifest.json"}
        require(manifest["lock"] == lock and manifest["files"] == files, "Run archive mismatch")
        counts["run_files"] = len(files)
        journal = read(RUNS/"journal.json")
        require([t["id"] for t in journal] == list(trials), "Misordered journal")
        for i in range(10,N+1,10):
            checkpoint = read(RUNS/f"review-{i:03}.json")
            hashes = [files[f"trial-{j:03}.json"] for j in range(i-9,i+1)]
            require(checkpoint["through"] == i and checkpoint["hashes"] == hashes and
                    [record["sha256"] for record in journal[i-10:i]] == hashes,
                    f"Checkpoint {i} mismatch")
            counts["review_checkpoints"] += 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--through", type=int, default=N, metavar="N",
                        help="Check trial IDs 1 through N. Zero checks only inputs and ML.")
    through = parser.parse_args().through
    require(0 <= through <= N, "Invalid trial number")
    verify_seals()
    counts = Counter()
    frame = pd.read_parquet(INPUT).sort_values(KEY).reset_index(drop=True)
    check_inputs(frame, counts)
    with threadpool_limits(limits=1):
        ranks = check_ml(frame, counts)
    if through:
        check_runs(Prices(frame, counts), Selection(frame, ranks), through, counts)
    verify_seals()
    print(json.dumps(dict(counts, original_seal=SEAL, mandate=PAPER_BG, additional_mandate=PINNED), sort_keys=True, indent=2))


if __name__ == "__main__":
    main()

