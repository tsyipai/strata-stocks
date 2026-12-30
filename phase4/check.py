"""Independent read-only audit. Run python -B -m phase4.check from folio/.

This module does not call the production account, order or risk calculators.
Shared inputs include the archived score panel and documented valuation repairs.
"""
import argparse
from collections import Counter
from functools import lru_cache
from hashlib import sha256
import json
from math import fsum
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import rankdata

from phase2.check import (CAPITAL, INPUT, KEY, LAST, SEAL, YEARS, Tape, check_inputs,
                          digest, near, require, same, sign_p, verify_picks)
from phase3.check import RATES, PAPER_BG, account_step, measure, seals

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
MODELS = HERE / 'models'
N = 200
FUND_SET = {'GLD', 'BIL', 'SHY', 'IEF', 'TLT'}
MODEL_IDS = [f'm{i:02}' for i in range(1, 31)]


def read(path):
    return json.loads(path.read_bytes())


def fund_paths(path):
    """Reconstruct distribution-adjusted ETF series without using the fund loader."""
    data = pd.read_csv(path, dtype=str)
    columns = ['close', 'distribution', 'adjusted']
    wide = data.astype(dict.fromkeys(columns, float)).pivot(index='date', columns='ticker', values=columns)
    require(set(wide['close']) == FUND_SET, 'Wrong reserve funds')
    require(np.isfinite(wide.to_numpy()).all() and (wide['close'] > 0).all().all(), 'Fund quotes')
    returns = wide['close'] / (wide['close'].shift() - wide['distribution'])
    require((returns.iloc[1:] > 0).all().all(), 'Fund distribution')
    vendor = wide['adjusted'].pct_change(fill_method=None)+1
    require((returns - vendor).abs().iloc[1:].max().max() < 3e-6, 'Fund adjustment drift')
    return returns.fillna(1.).cumprod()


class Prices(Tape):
    """Read marks without the decision engine or production valuation function."""
    def __init__(self, data, counts):
        from frequency.market import Market
        from phase2.quality.overlay import apply as apply_old
        from phase4.quality.overlay import apply
        base = Market()
        original = base.px.copy()
        apply_old(base)
        before = base.marks.copy()
        apply(base)
        require(original.equals(base.px), 'Repair altered selection prices')
        require(original.index.equals(base.marks.index) and original.columns.equals(base.marks.columns),
                'Repair altered calendar or symbols')
        changed = ~(before.eq(base.marks) | (base.marks.isna() & before.isna()))
        counts['changed_marks'] = int(changed.to_numpy().sum())
        self.dates = list(original.index)
        self.rows = {date:i for i,date in enumerate(self.dates)}
        self.ends = {d[:7]:d for d in self.dates}
        self.events, self.links = base.deals, base.keys
        symbols = list(original.columns)
        funds = fund_paths(ROOT/'phase3/etf/observations.csv.gz')
        require(funds.index.equals(original.loc['2010':LAST].index), 'Wrong fund sessions')
        require(not (FUND_SET & set(data.ticker)), 'Fund appears as stock')
        # GLD and TLT were also macro columns. Prefer the reconstructed paths.
        extra = funds.reindex(self.dates).to_numpy()
        self.columns = {name:i for i,name in enumerate(symbols + list(funds))}
        entries = base.valuation_entries
        diff = ~(entries.eq(original) | (entries.isna() & original.isna()))
        for row,col in np.argwhere(diff.to_numpy()):
            require(original.index[row] in ('2020-03-27','2020-03-30','2020-03-31')
                    and original.columns[col]=='ARNC','Unexpected change to a fill price')
        self.raw = np.column_stack((entries.to_numpy(), extra))
        self.valuation = np.column_stack((base.marks.to_numpy(), extra))
        self.eligible = {(r.date, r.ticker):(r.security, r.issuer, r.sector)
                         for r in data[KEY+['security','issuer','sector']].itertuples()}
        for ticker in funds:
            self.eligible.update({(d,ticker):('ETF:'+ticker,)*3 for d in data.date.unique()})


def clock(frame, horizons):
    """Each label must be finalized and available, even for joint outcomes."""
    cols = ['date','entry']+[f'y_{name}{h}' for h in horizons for name in ('end','known')]
    return np.maximum.reduce([frame[k].to_numpy(dtype='datetime64[D]') for k in cols])


def cohort(times, final, cutoff):
    usable = final < np.datetime64(cutoff)
    days = np.unique(times[usable])[-108:]
    require(len(days) >= 6, 'Insufficient training calendar')
    return usable & (times >= days[0]), days


def realized(i, d):
    """Independently compute realized forecast targets on each eligible cross-section."""
    dates = d.date
    peers = [dates,d.sector]
    ret = {h:d[f'y_ret{h}'] for h in (1,3,6)}
    spy = {h:d[f'y_spy{h}'] for h in ret}
    excess = {h:ret[h]-spy[h] for h in ret}
    def neutral(h):
        return ret[h] - ret[h].groupby(peers).transform('median')
    def stock(h):
        return np.log(np.maximum(1e-3, 1+ret[h]))
    def market(h):
        return np.log(1+spy[h])
    def leg(h,k):
        return (stock(k)-stock(h)).clip(-1,1)
    def beta(h):
        return ret[h]-spy[h]*d.beta.clip(-1,3)
    a,b,c = ret.values()
    if i<=6:
        return excess[3].clip(-.5,.5)
    if i==7:
        return (b.groupby(peers).rank(pct=True)>.7) & (c.groupby(peers).rank(pct=True)>.7)
    if i==8:
        return beta(6).clip(-.5,.5)
    if i==9:
        return stock(6).clip(-1,1)+np.minimum(np.minimum(a,b),c).clip(-.5,0)
    if i==10:
        x,y,z = (stock(h)-market(h) for h in ret)
        return ((y-x)>2*x) & (3*(y-x)<2*(z-y))
    if i==11:
        return (c>.002)&(neutral(6)>.05)
    if i==12:
        return np.minimum(np.minimum(excess[3],excess[6]),.3)
    if i==13:
        return np.minimum(a,b)
    if i==14:
        return neutral(1)>-.08
    if i==15:
        return (excess[1]>=0)|(leg(1,3)>=(market(3)-market(1)))
    if i==16:
        return np.minimum.reduce([np.zeros(len(d)), np.where(a>0,leg(1,3),0),
                                  np.where(a>0,leg(1,6),0),np.where(b>0,leg(3,6),0)])
    if i==17:
        return (excess[1]<=.02)|(leg(1,3)>=-.05)
    if i==18:
        return (a+.002).clip(-.5,0)**3
    if i==19:
        return a>.02
    if i==20:
        return (excess[1]>0)&(excess[3]>.02)
    if i==21:
        return ((neutral(1)+neutral(3))/2).clip(-.5,.5)
    if i==22:
        return leg(1,3).clip(0,.5)
    if i==23:
        return (a>.002)&(b>.002)
    if i==24:
        return (a>.002)&(leg(1,3)>0)&(leg(3,6)>0)
    if i==25:
        denominator = d.downvol.clip(lower=.07)
        return sum((ret[h]/denominator*np.sqrt(12/h)).clip(-4,0) for h in ret)/3
    if i==26:
        return np.minimum.reduce([r.groupby(dates).rank(pct=True) for r in ret.values()])
    if i==27:
        return np.minimum(neutral(3),neutral(6))
    if i==28:
        return ((beta(1)+beta(3))/.8/np.maximum(.1,d.vol126)).clip(-3,3)
    if i==29:
        return np.minimum.reduce([neutral(h) for h in ret])>.002
    if i==30:
        return sum(r.clip(0,.3)+2*r.clip(-.5,0) for r in ret.values())/3
    raise ValueError(f'Unknown model {i}')


def check_ml(data, counts):
    info = read(MODELS/'manifest.json')
    require([d['model'] for d in info['models']] == MODEL_IDS, 'Unexpected model IDs')
    for key, value in info['source'].items():
        require(digest(ROOT/key) == value, f'Changed training source {key}')
    for key, value in info['artifacts'].items():
        require(digest(MODELS/key) == value, f'Changed prediction artifact {key}')
    sample = data.date >= '2010-12'
    keys = data.loc[sample, KEY].reset_index(drop=True)
    require(len(keys) == 88090, 'Forecast sample')
    raw = pd.read_parquet(MODELS/'predictions.parquet')
    ranked = pd.read_parquet(MODELS/'scores.parquet')
    for df in (raw, ranked):
        require(df[KEY].equals(keys) and list(df) == KEY+MODEL_IDS, 'Wrong forecast ordering')
        require(np.isfinite(df[MODEL_IDS].to_numpy()).all(), 'Invalid predictions')
    for day, group in raw.groupby('date'):
        expected = rankdata(group[MODEL_IDS].to_numpy(), axis=0)/len(group)
        same(expected, ranked.loc[group.index, MODEL_IDS], f'{day} forecast ranks')
    counts['scores'] = len(keys)*len(MODEL_IDS)
    training = pd.read_csv(MODELS/'training.csv').set_index(['model','year'])
    require(len(training) == 450 and training.index.is_unique, 'Annual fits')
    diagnostics = pd.read_csv(MODELS/'diagnostics.csv').set_index('model')
    gates = pd.read_csv(MODELS/'gates.csv').set_index(['model','cutoff']).sort_index()
    require(len(gates) == 1080 and diagnostics.index.is_unique and len(diagnostics) == 30, 'Diagnostics')
    test_year = keys.date.str[:4].astype(int) + keys.date.str[5:7].eq('12').astype(int)
    times = data.date.to_numpy(dtype='datetime64[D]')
    cols = ['sector','downvol','vol126','beta']
    labels = data[cols+[key for key in data if key.startswith('y_') or key in ('date','entry')]]
    for hs in sorted({tuple(o['horizons']) for o in info['models']}):
        models = [o for o in info['models'] if tuple(o['horizons'])==hs]
        final = clock(labels, hs)
        for year in YEARS:
            served = test_year == year
            cutoff = keys.loc[served,'date'].min()
            valid, days = cohort(times, final, cutoff)
            used = labels[valid]
            check = dict(cutoff=cutoff, earliest=str(days[0]), latest=str(days[-1]),
                         eligible_rows=len(used), trained_rows=len(used), months=len(days),
                         observations=int(served.sum()), status='fitted',
                         available=max(used[f'y_known{h}'].max() for h in hs),
                         latest_end=max(used[f'y_end{h}'].max() for h in hs))
            for o in models:
                model = o['model']
                fit = training.loc[model, year]
                for col, expected in check.items():
                    require(expected == fit[col], f'{model} {year} fit mismatch {col}')
                y = np.asarray(realized(int(model[1:]),used), float)
                baseline = np.quantile(y,o['quantile']) if o['quantile'] else y.mean()
                near(baseline,fit.baseline,f'{model} {year} training baseline')
                if o['gate']:
                    rows = gates.loc[(model,cutoff),:]
                    complete = np.unique(times)
                    last = complete[np.searchsorted(complete,days[-1])+3]
                    require(last < np.datetime64(cutoff) and rows.latest_gate_label.eq(str(last)).all()
                            and rows.training_months.eq(len(days)).all() and rows.predicted.between(0,1).all()
                            and sorted(rows.date)==sorted(keys[served].date.unique()),
                            f'{model} {year} market-state timing')
                    counts['market_gate_folds'] += 1
                counts['fitted_folds'] += 1
        valid = final[sample] <= np.datetime64(LAST)
        observed = labels[sample][valid]
        years = test_year[valid]
        for o in models:
            m = o['model']
            y = np.asarray(realized(int(m[1:]), observed), float)
            baseline = years.map(training.loc[m].baseline).to_numpy()
            pred = raw.loc[valid,m].to_numpy()
            if o['method'] in ('classifier','logistic'):
                require(np.all((0<=pred)&(pred<=1)), f'Invalid probability {m}')
            residual = y - np.vstack([pred,baseline])
            q = o['quantile']
            losses = residual*(q-(residual<0).astype(float)) if q else residual**2
            for start, prefix in ((2011,''),(2021,'recent_')):
                errors = losses[:,years >= start].mean(axis=1)
                n = int((years>=start).sum())
                metrics = dict(paired=n, error=errors[0],baseline_error=errors[1],
                               skill=1-errors[0]/errors[1], unavailable=int((test_year>=start).sum())-n)
                for field, value in metrics.items():
                    near(value, diagnostics.loc[m,prefix+field], f'{m} {prefix}{field}')
            counts['forecast_pairs'] += len(y)
    return ranked


def check_event_signals(source, scores):
    # The archive lacks stories for many ticker-months. A missing observation
    # must make the news component vanish, including the mixed signals.
    s = source
    dates = pd.to_datetime(s.date)
    timed = dates.groupby(s.security).diff().dt.days.between(20,40)
    change = s.n_tone.groupby(s.security).diff().where(timed)
    tone = s.x_n_tone
    covered = s.n_log_clusters.clip(0,5).fillna(0)
    earnings = s.x_f_earnings_yoy
    surprise = s.x_f_earnings_accel
    growth = s.x_f_sales_yoy
    revenue = s.x_f_sales_accel
    cash = s.x_f_cashflow_assets
    returns = s.x_ret21
    stories = [
        (tone-.5)*covered/(covered+1),
        s.n_tone.groupby([s.sector,s.date]).rank(pct=True)-.5,
        (tone+returns-1)/2,
        change.groupby(s.date).rank(pct=True)-.5,
        (tone-.5).where((dates-pd.to_datetime(s.news_date)).dt.days<=14),
        (tone+earnings-1)/2,
        (earnings+covered/5-1)/2,
        (tone-.5).where(covered>=1),
        (tone-returns)/2,
        (tone+cash-1)/2]
    filings = [
        (earnings-.5).where(s.f_filing_age<=45),
        (surprise+s.x_f_operating_margin-1)/2,
        (revenue+cash-1)/2,
        surprise-.5,
        (earnings-s.x_f_accruals)/2,
        (earnings-growth)/2,
        (growth+s.x_f_cash_assets-1)/2,
        (earnings+returns-1)/2,
        (s.x_f_roa-s.x_f_asset_growth)/2,
        (revenue-s.x_f_leverage)/2]
    for i, signal in enumerate(stories+filings,1):
        if i<=10:
            signal = signal.mask(s.n_tone.isna())
        same(s.x_mom+.45*signal.fillna(0), scores[f'event{i:02}'],f'Event signal {i}')


class Selection:
    """Re-rank the score panel. Apply caps with ties broken by ticker."""
    def __init__(self, data, ranks):
        from phase4.engine import frame
        z = frame().sort_values(KEY).reset_index(drop=True)
        source = data.loc[data.date >= '2010-12'].reset_index(drop=True)
        require(not any(k.startswith('y_') for k in z), 'Outcome in trading inputs')
        require(source[KEY].equals(z[KEY]), 'Wrong trading universe')
        require(z[KEY].equals(ranks[KEY]), 'Trading signal keys')
        same(ranks[MODEL_IDS], z[MODEL_IDS], 'Forecasts in trading inputs')
        same(source.x_mom, z.momentum, 'Momentum ranks')
        screens = {
            'complete': np.ones(len(source),bool),
            'recent': pd.to_datetime(source.filing_date) >= pd.to_datetime(source.date) - pd.Timedelta(days=75),
            'seasoned': pd.to_datetime(source.start_date) <= pd.to_datetime(source.date) - pd.Timedelta(days=365),
            'dated': (pd.to_datetime(source.date)-pd.to_datetime(source.float_date)).dt.days.between(2,400),
            'breadth': source[['f_earnings_yoy','f_sales_yoy','f_roa','f_operating_margin',
                               'f_cashflow_assets']].notna().sum(axis=1) >= 5}
        for group, field in dict(profit='f_earnings_yoy', quality='f_roa', value='v_cashflow_float',
                                 margin='f_operating_margin', sales='f_sales_yoy').items():
            base = (3*source.x_mom+2*source['x_'+field])/5
            same(base,z['raw_'+group],'Factor baseline')
            for code, condition in screens.items():
                name = f'dq_{group}_{code}'
                same(np.where(condition & np.isfinite(source[field]),base,-100),z[name],name)
        for key in MODEL_IDS[6:12]:
            same((source.x_mom+ranks[key])/2,z['entry_'+key],'Forecast selection')
        check_event_signals(source, z)
        self.data = z
        cols = ['ret5','ret21','ma50','ma200','ind21','rel63','pull','vol21','vol63','vol126',
                'x_mvol','beta','worst','sector','security','x_cpi']
        self.raw = list(z[cols+MODEL_IDS].itertuples(index=False))
        self.by_day = {(r.date,r.security):r.Index for r in z[['date','security']].itertuples()}
        self.groups = z.groupby('date').indices
        self.meta = list(zip(source.ticker,source.security,source.issuer,source.sector))
        self.filings = [(f if isinstance(f,str) else None,a if isinstance(a,str) else None)
                        for f,a in zip(source.filing_date, source.accession)]

    @lru_cache(None)
    def eligible(self, formula, size, limit):
        ranks = self.data[formula].to_numpy()
        require(np.isfinite(ranks).all(), f'Invalid signal {formula}')
        baskets = {}
        for month,(signal, group) in enumerate(self.groups.items()):
            allowed = None if month%12==0 else initial
            order = np.argsort(-ranks[group], kind='stable')
            sectors, issuers, included = Counter(), set(), {}
            for i in group[order]:
                if ranks[i] <= -100:
                    break
                symbol, stock, firm, sector = self.meta[i]
                if allowed is not None and stock not in allowed:
                    continue
                if firm in issuers or sectors[sector] == limit:
                    continue
                included[symbol] = (i, ranks[i])
                issuers.add(firm)
                sectors[sector] += 1
                if len(included) == size:
                    break
            if allowed is None:
                initial = {self.meta[i][1] for i,score in included.values()}
            baskets[signal] = included
        return baskets

    def validate(self, spec, row, counts):
        signal = row['signal']
        eligible = self.eligible(spec['signal'],spec['slots'],spec['limit'])[signal]
        stocks = {p['ticker']:p for p in row['picks'] if p['ticker'] not in FUND_SET}
        require(stocks.keys() <= eligible.keys(), f'{signal} stock outside original basket')
        for name, position in stocks.items():
            index, score = eligible[name]
            near(score, position['score'], f'{signal} {name} score')
            require((position['filing'],position['accession']) == self.filings[index],
                    f'{signal} {name} filing')
        counts['stock_scores'] += len(stocks)
        counts['reranked_reviews'] += 1


def slot_weights(code, ranks, rows, size):
    """Weight the whole permitted set before applying per-name exit decisions."""
    if not rows:
        return []
    n = len(rows)
    x = [ranks[r.security] for r in rows]
    def norm(v):
        total = fsum(v)
        return [value/total for value in v]
    if code == 'equal':
        return [1/size]*n
    if code == 'rank':
        weights = norm(x)
    elif code == 'blend':
        weights = [(.5/n + .5*v) for v in norm(x)]
    elif code == 'tail':
        weights = norm([1/max(.1,-r.worst) for r in rows])
    elif code in ('sectorvol','breadth'):
        strength = x if code=='breadth' else [1/max(.1,r.vol126) for r in rows]
        sums = Counter()
        for r,amount in zip(rows,strength):
            sums[r.sector] += amount
        equal_sectors = [v/sums[r.sector]/len(sums) for r,v in zip(rows,strength)]
        weights = equal_sectors if code=='sectorvol' else [
            .5*(a+b) for a,b in zip(norm(x),equal_sectors)]
    elif code == 'residual':
        weights = norm([max(.01,r.vol63**2-r.beta**2*r.x_mvol**2)**(-.5) for r in rows])
    elif code == 'bound':
        # Water-fill using successive caps on the largest uncapped weight.
        cap = 1.25/n
        weights = norm(x)
        locked = set()
        while True:
            other = set(range(n))-locked
            addition = (1-len(locked)*cap-fsum(weights[i] for i in other))/len(other)
            k = max(other,key=weights.__getitem__)
            if weights[k]+addition <= cap:
                weights = [cap if i in locked else v+addition for i,v in enumerate(weights)]
                break
            locked.add(k)
    else:
        require(code in MODEL_IDS, 'Unregistered weighting scheme')
        exponent = 1 if code in MODEL_IDS[:6] else 2
        weights = norm([.25 + getattr(r,code)**exponent for r in rows])
    return [v*n/size for v in weights]


def suspend(reason, r):
    if reason in MODEL_IDS:
        return getattr(r,reason)<.20
    return {'trend': r.ma200<-.04, 'lag': r.rel63<-.09, 'break': r.pull<=-.13,
            'shock': r.ret21<-.06 and r.vol21>1.2*r.vol126, 'peer': r.ret21<0 and r.ind21<-.05}[reason]


def reopen(rule, reason, r, elapsed, prior, spy):
    if rule == 'median':
        return getattr(r,reason)>.50
    if rule in MODEL_IDS:
        return getattr(r,rule)>2/3
    return {'none':False, 'fast':r.ma50>0, 'dual':prior is not None and prior.ret21>0 and r.ret21>0,
            'relative':r.ind21>0 and r.ret21>spy, 'quiet':r.ret21>0 and r.vol21<r.vol126,
            'wait':elapsed>=2 and r.ret5>0, 'high':r.pull>=-.03}[rule]


class Policy:
    def __init__(self, selected, spec, tape):
        self.selected, self.spec, self.tape = selected, spec, tape
        self.initial = {}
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
        self.last_signal = signal
        require(back==row['back'] and cuts==row['cuts'], f'{signal} sales and re-entries')
        live = {p['ticker']:p['target'] for p in row['picks'] if p['ticker'] not in FUND_SET}
        require(live.keys()==out.keys(), f'{signal} incorrect active slots')
        for k,v in out.items():
            near(v,live[k],f'{signal} {k} weight')
        counts['checked_reentries'] += len(back)
        counts['checked_pauses'] += len(cuts)
        counts['checked_stock_weights'] += len(live)


class MarketState:
    """Cross-check warnings and reserve choices using only pre-trade data."""
    def __init__(self,tape,selected):
        previous = None
        self.scales, self.pools = {}, {}
        history = {k:[] for k in ('growth','tails','trend','split','inflation')}
        for day,ix in selected.groups.items():
            source = selected.data.iloc[ix]
            r = source.iloc[0]
            j = tape.rows[day]
            p = tape.raw[j-21:j+1,tape.columns['SPY']]
            fall = np.min(np.diff(p)/p[:-1])
            split = previous is not None and r.x_breadth < previous-.08
            flags = dict(growth=[r.x_payroll<.012,r.x_production<.005,r.x_spread<0],
                tails=[fall<-.021,r.x_vix>.245,r.x_spydd<-.075],
                trend=[r.x_market<0,p[-1]<p[0],r.x_spy63<0],
                split=[r.x_breadth<.55,split,(source.ret63>0).sum()*2<len(source)],
                inflation=[r.x_cpi>.03,r.x_spread<.01,r.x_production<.02])
            previous = r.x_breadth
            scales = {'none':1.}
            for k,obs in flags.items():
                n = obs.count(True)
                history[k].append(n)
                three = history[k][-3:]
                scales.update({k+'_phase':(3-n)/3, k+'_switch':1. if n<2 else .35,
                               k+'_gradual':1.-sum(three)/(3*len(three)),
                               k+'_wait':1. if max(three[-2:])<2 else .5, k+'_hedge':1. if n==0 else .7})
            self.scales[day] = scales
            moves = {t:tape.raw[j,tape.columns[t]]/tape.raw[j-63,tape.columns[t]] for t in ('BIL','SHY','GLD')}
            best = max(moves,key=moves.get)
            self.pools[day] = {**{t:{t:1.} for t in FUND_SET},
                'cushion':{'BIL':.75,'GLD':.25}, 'hedge':{'SHY':.75,'GLD':.25},
                'pair':{'BIL':.5,'IEF':.5}, 'ladder':dict.fromkeys(('BIL','SHY','IEF'),1/3),
                'real':{'GLD' if r.x_cpi>.03 else 'BIL':1.},
                'safe':{best if moves[best]>1 else 'BIL':1.}}


def reserve(spec, row, counts, state):
    signal = row['signal']
    near(state.scales[signal][spec['regime']]*(1-spec['reserve']),row['scale'], f'{signal} exposure scale')
    funds = [p for p in row['picks'] if p['ticker'] in FUND_SET]
    if spec['defense'] == 'none':
        require(not funds, 'Unplanned reserve investment')
    else:
        near(1., fsum(p['target'] for p in row['picks']), 'Incomplete reserve allocation')
        expected = state.pools[signal][spec['defense']]
        total = fsum(p['target'] for p in funds)
        if funds:
            require(set(expected)=={p['ticker'] for p in funds}, f'{signal} reserve holdings')
            for p in funds:
                near(total*expected[p['ticker']],p['target'],f'{signal} reserve fraction')
    counts['etf_picks'] += len(funds)


def replay(tape, selected, spec, output, counts):
    schedule = tape.calendar(spec['freq'])
    reviews = output['reviews']
    require(spec['freq'] == 12 and spec['method']=='hold', 'Unexpected rebalancing')
    require(len(output['annual']) == len(YEARS), 'Annual coverage')
    require(1 <= spec['slots'] <= spec['size'] <= 20, 'Portfolio size')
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


def check_runs(tape, selection, through, counts):
    selection.state = MarketState(tape, selection)
    plan = read(HERE/"plan.json")
    lock = digest(HERE/"plan.json")
    require(plan["baseline"]["seal"] == SEAL and plan["capital"] == CAPITAL and
            plan["ceiling"] == 20 and plan["bps"] == [10,50,0], "Unexpected study terms")
    for name, h in plan["sources"].items():
        require(digest(HERE/name) == h, f"Study input drift {name}")
    require(digest(HERE/'PROTOCOL.md')=='e8a5f70d76d6d1f779e7cece85437cb11a249f1012c7079ba412accd16195498',
            'Evaluation contract changed')
    orders = plan["orderHashes"]
    require(len(orders) == len(set(orders.values())) == N+len(plan["controls"]),
            "Nonunique order path")
    previous = read(ROOT/"phase2/plan.json")["orderHashes"]
    earlier = set(previous.values()) | set(read(ROOT/'phase3/plan.json')['orderHashes'].values())
    overlap = [k for k,h in orders.items() if k.isdigit() and h in earlier]
    require(not overlap, f"Trial duplicates an earlier study {overlap}")
    counts.update(distinct_orders=len(orders), locked_sources=len(plan["sources"]))
    rules = {r["id"]:r for r in plan["trials"]}
    require(len(plan["trials"]) == N and list(rules) == list(range(1,N+1)), "Missing trial")
    require(list(Counter(r["group"] for r in rules.values()).values()) == [25,30,30,25,30,20,20,20],
            "Unexpected trial groups")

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

    controls, trials = {}, {}
    for name,spec in plan["controls"].items():
        control = read(RUNS/f"control-{name}.json")
        require(control["spec"] == spec, f"Changed control {name}")
        controls[name] = validate(control,name)
    counts["control_unresolved"] = counts["unresolved"]
    for i in range(1,through+1):
        entry = read(RUNS/f"trial-{i:03}.json")
        require(all(entry[k] == v for k,v in rules[i].items()), f"Changed definition {i}")
        trials[i] = validate(entry,str(i))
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
    seals()
    counts = Counter()
    frame = pd.read_parquet(INPUT).sort_values(KEY).reset_index(drop=True)
    check_inputs(frame, counts)
    ranks = check_ml(frame, counts)
    if through:
        check_runs(Prices(frame, counts), Selection(frame, ranks), through, counts)
    seals()
    print(json.dumps(dict(counts, original_seal=SEAL, mandate=PAPER_BG), sort_keys=True, indent=2))


if __name__ == "__main__":
    main()

