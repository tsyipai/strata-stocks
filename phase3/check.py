"""Reconstruct the registered experiments from locked orders and archived prices.

Run from folio with python -B -m phase3.check. No account writer is called.
This calculation uses the separate Phase 2 checker, including its piecewise-linear
fee solver. It does not use Phase 3's production ranking or return calculations.
"""
import argparse
from functools import lru_cache
from collections import Counter
from hashlib import sha256
import json
from math import fsum, sqrt
from pathlib import Path

import numpy as np
import pandas as pd

from phase2.check import (SEAL, CAPITAL, INPUT, YEARS, LAST, KEY, Tape, budget,
                          check_inputs, digest, near, require, same, sign_p,
                          verify_picks)
from forward27.run import audit as verify_paper

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RUNS = HERE / "runs"
MODELS = HERE / "models"
N = 150
PAPER_BG = "467264f6f92cd958eb6dc95dbd4e5ea6ecb56708064d140d3d945f552165e511"
RATES = {"net": .001, "stress": .005, "zero": .001, "free": 0.}


def read(path):
    return json.loads(path.read_text())


def seals():
    mandate = verify_paper()["mandate"]
    require(mandate["sha256"] == PAPER_BG and mandate["terms"]["frozenA"] == SEAL,
            "Paper account seal changed")


class ReRank:
    """Rebuild stock baskets directly from validated feature and monthly score tables."""
    def __init__(self, frame):
        scored = pd.read_parquet(MODELS/"scores.parquet")
        z = frame.loc[frame.date >= "2010-12"].reset_index(drop=True)
        require(z[KEY].equals(scored[KEY]), "Ranking universe")
        m = z.x_mom
        e = z.x_f_earnings_yoy
        g = z.x_f_sales_yoy
        f = z.x_v_cashflow_float
        a = 1-z.x_f_accruals
        r = z.x_f_roa
        low_asset = 1-z.x_f_asset_growth
        margin = z.x_f_operating_margin
        low_debt = 1-z.x_f_leverage
        cash = z.x_f_cash_assets
        confirm = dict(
            earn=e,margin=margin,roa=r,debt=low_debt,cash=cash,accrual=a,flow=z.x_f_cashflow_assets,
            asset=low_asset,cashvalue=f,earnvalue=z.x_v_earnings_float,salesvalue=z.x_v_sales_float,
            accelerate=z.x_f_sales_accel,income=z.x_f_earnings_accel,quality=(r+margin+low_debt)/3,
            cheap=(z.x_v_book_float+z.x_v_earnings_float+z.x_v_sales_float)/3,growth=(g+e)/2,
            confirm=np.minimum(r,z.x_f_cashflow_assets),fundamental=(r+low_asset)/2,
            run=(z.x_worst+z.x_positive+f)/3,dip=(1-z.x_ret21+z.x_f_earnings_accel)/2,
            lowrisk=(1-z.x_vol126+margin)/2,defense=(low_debt+cash+z.x_worst)/3,
            tone=(z.x_n_tone+g)/2)
        ranks = {f"mix_{k}": (v+m)/2 for k,v in confirm.items()}
        ranks.update(momentum=m, growth=g, cashflow=(f+a)/2, growth_mom=(g+m)/2,
                     mix_fresh=((m+margin)/2).where(z.f_filing_age<=60,-1),
                     mix_sector=(z.x_indmom+(e+g)/2)/2)
        ranks.update({"buy_"+k:(m+scored[k])/2 for k in scored if k.startswith("p")})
        self.signals = {k:v.to_numpy() for k,v in ranks.items()}
        self.prob = {k:scored[k].to_numpy() for k in scored if k.startswith("p")}
        self.batches = z.groupby("date").indices
        self.keys = z.ticker.to_numpy()
        self.security = list(zip(z.security,z.issuer,z.sector))

    @lru_cache(None)
    def eligible(self, formula, freq):
        batches = {}
        for j, date in enumerate(list(self.batches)[::12//freq]):
            if j%freq == 0:
                tickers, ids = set(),set()
            budget = 12 + (8*(j%freq)//(freq-1) if freq > 1 else 0)
            seen, industries, selected = set(), Counter(), {}
            batch = self.batches[date]
            order = np.argsort(-self.signals[formula][batch],kind="stable")
            for index in batch[order]:
                symbol = self.keys[index]
                security,issuer,sector = self.security[index]
                if freq == 12 and j%freq and security not in first:
                    continue
                if issuer in seen or industries[sector] >= 2:
                    continue
                if (security not in ids and len(ids) == budget) or (symbol not in tickers and len(tickers) == budget):
                    continue
                tickers.add(symbol)
                ids.add(security)
                seen.add(issuer)
                industries[sector]+=1
                selected[symbol]=index
                if len(selected)==12:
                    break
            if j%freq == 0:
                first=ids.copy()
            batches[date] = selected
        return batches

    def validate(self, spec, row, month, counts):
        d = row['signal']
        s = spec['signal']
        basket = self.eligible(s,spec['freq'])[d]
        positions = {p['ticker']:p for p in row['picks'] if not p['security'].startswith('ETF:')}
        require(positions.keys() <= basket.keys(), f"{d} holding outside the {s} basket")
        counts['reranked_reviews'] += 1
        if spec['freq'] == 4:
            require(positions.keys() == basket.keys(), f"{d} rotation differs")
            for ticker,index in basket.items():
                near(self.signals[s][index], positions[ticker]['score'], f"{d} {ticker} purchase score")
                near(1/12, positions[ticker]['target'], f"{d} {ticker} slot")
            counts['quarterly_reviews'] += 1
        if spec["regime"] != "none" or spec['signal'] != 'momentum':
            return
        if spec["weight"] != "equal" and spec["exit"] != "none":
            return  # Combination weights include additional constraints.
        key = spec['weight'] if spec['weight'] in self.prob else spec['exit']
        if key not in self.prob:
            return
        require(positions.keys() == basket.keys(), f"{d} {key} changed membership")
        pred = {k: self.prob[key][idx] for k,idx in basket.items()}
        total = fsum(v+.25 for v in pred.values())
        for k,v in pred.items():
            if key == spec['weight']:
                target = (v+.25)*len(pred)/(12*total)
            else:
                target = 1/24 if month and v < .25 else 1/12
            near(target, positions[k]['target'], f"{d} {key} {k} forecast weight")
            counts['forecast_weights'] += 1


class ExtendedTape(Tape):
    def __init__(self, frame):
        super().__init__(frame)
        self.reference = ReRank(frame)
        fields = ["close", "adjusted", "distribution"]
        raw = pd.read_csv(HERE/"etf/observations.csv.gz", dtype=dict.fromkeys(fields, str))
        raw[fields] = raw[fields].astype(float)
        wide = raw.pivot(index="date", columns="ticker", values=["close", "distribution", "adjusted"])
        actual = wide["close"]
        ratio = actual / (actual.shift()-wide["distribution"])
        require(np.isfinite(ratio.iloc[1:]).all().all() and (ratio.iloc[1:]>0).all().all(), "Bad distribution")
        fund = ratio.fillna(1.).cumprod()
        require(list(fund.index) == [d for d in self.dates if "2010" <= d <= LAST], "ETF calendar")
        require(np.isfinite(wide.to_numpy()).all(), "Missing ETF values")
        vendor = wide["adjusted"] / wide["adjusted"].shift()
        require((ratio - vendor).abs().iloc[1:].max().max() <= 3e-6, "Unexpected fund adjustments")
        self.funds = set(fund.columns)
        require(self.funds == {"BIL", "SHY", "IEF", "TLT", "GLD"}, "Unexpected ETF universe")
        require(not (self.funds & set(frame.ticker)), "ETF ticker overlaps eligible stocks")
        # TLT and GLD also have macro reference columns. Point their lookup
        # to the freshly reconstructed ex-date paths appended below.
        signals = frame.date.unique()
        for k, t in enumerate(fund.columns, start=self.raw.shape[1]):
            self.columns[t] = k
            self.eligible.update({(d, t):("ETF:"+t,)*3 for d in signals})
        arr = fund.reindex(self.dates).to_numpy()
        self.raw = np.column_stack([self.raw, arr])
        self.valuation = np.column_stack([self.valuation, arr])


def measure(tape, positions, schedule, annual, nav, final, counts, saved):
    """Use marked balances to derive all stock and benchmark comparisons."""
    reviews = saved["reviews"]
    source = nav[1:] / nav[:-1] - 1
    sd = source.std(ddof=1) * sqrt(252)
    statistics = {k: v / CAPITAL - 1 for k, v in final.items()}
    statistics["total"] = statistics.pop("net")
    statistics.update(
        cagr=(nav[-1] / CAPITAL)**(1/len(YEARS))-1,
        volatility=sd,
        drawdown=(nav/np.maximum.accumulate(nav)-1).min(),
        sharpe=252*source.mean()/sd,
        fees=fsum(r["fees"] for r in reviews),
        turnover=fsum(r["turnover"] for r in reviews)/len(YEARS),
        count=len(positions),
        exposure=fsum(r["exposure"] for r in reviews)/len(reviews),
        maxUsed=max(r["used"] for r in reviews),
        unresolved=sum(p["unresolved"] for p in positions),
        unfilled=sum(p["weight"] == 0 for p in positions),
        triggers=sum(x["reason"] not in {"Annual reselection", "No longer eligible",
          "Market exposure cut", "Rank or portfolio limit"} for r in reviews for x in r["exits"]))
    offset = tape.rows[schedule[0][2]]
    starts = [tape.rows[tape.ends[f"{y}-12"]]-offset for y in (2010, 2015, 2020, 2025)]
    for name, a, b in zip(("early","middle","recent"), starts, starts[1:]):
        statistics[name] = nav[b]/nav[a]-1
    for name, key in (("SPY","wins"), ("QQQ","qqqWins")):
        passive = np.array([tape.passive(name, y) for y in YEARS])
        statistics[key] = int(np.sum(annual > passive))
        statistics[name.lower()] = (1+passive).prod()-1
        statistics["recent"+name.title()] = (1+passive[-5:]).prod()-1
    require(set(saved["summary"]) == set(statistics), "Unexpected summary fields")
    for k,v in statistics.items():
        near(v, saved["summary"][k], f"Summary {k}")
    counts["summary_fields"] += len(statistics)


def account_step(opening, carried, targets, holdings, label, length, row):
    """Start with all equity in cash, then settle positions at their final marks."""
    capital, turnover, charge = budget(opening, carried, targets, RATES[label])
    reserve = capital * (1 - fsum(targets.values()))
    if label == "net":
        for k, v in (("opening",opening), ("turnover", turnover/opening), ("fees", charge), ("cash", reserve)):
            near(v, row[k], f"{row['entry']} {k}")
    daily = np.full(length, reserve) if label == "net" else None
    shares = Counter()
    for ticker, (path, successor, cash, uncertain) in holdings.items():
        if label == "zero" and uncertain:
            continue
        dollars = capital * targets[ticker]
        reserve += dollars*cash
        if successor:
            shares[successor] += dollars*(path[-1]-cash)
        if daily is not None:
            daily += dollars*path
    closing = fsum(shares.values()) + reserve
    near(closing/opening-1, row[label], f"{row['entry']} {label} return")
    if daily is not None:
        near(closing, row['closing'], f"{row['entry']} closing balance")
        near(closing, daily[-1], f"{row['entry']} last daily mark")
    return closing, shares, daily


def check_defense(tape, day, picks, code):
    funds = {p["ticker"]:p["target"] for p in picks if p["ticker"] in tape.funds}
    if code == "none":
        require(not funds, "Unexpected fund allocation")
        return
    stock = fsum(p["target"] for p in picks if p["ticker"] not in tape.funds)
    if not funds:
        near(1., stock, f"{day} idle reserve")
        return
    if code in ("trend", "conservative"):
        candidates = tape.funds if code == "trend" else tape.funds - {"GLD"}
        last = tape.rows[day]
        first = last-(63 if code == "trend" else 126)
        ratios = {t:tape.raw[last,tape.columns[t]]/tape.raw[first,tape.columns[t]] for t in candidates}
        require(len(funds) == 1 and funds.keys() <= candidates, "Defensive rotation")
        near(max(ratios.values()), ratios[next(iter(funds))], f"{day} lagged fund leader")
    else:
        pool = {"barbell":{"BIL","TLT"}, "split":{"IEF","GLD"}, "diversify":tape.funds}.get(code, {code})
        require(set(funds) == pool, f"{day} unexpected allocation")
    for t, weight in funds.items():
        near((1-stock)/len(funds), weight, f"{day} {t} allocation")


def replay(tape, spec, output, counts):
    schedule = tape.calendar(spec["freq"])
    counts["accounts"] += 1
    counts["reviews"] += len(schedule)
    wealth = dict.fromkeys(RATES, CAPITAL)
    carried = {k:{} for k in wealth}
    prior = {}
    path = [np.array([CAPITAL])]
    annual = []
    positions = []
    require(len(output["annual"]) == len(YEARS), "Missing year")
    for i, (row, dates) in enumerate(zip(output["reviews"], schedule, strict=True)):
        year, signal, entry, end = dates
        require(tuple(row[k] for k in ("year","signal","entry","end")) == dates,
                f"Review {i} unexpected schedule")
        j = i % spec["freq"]
        if not j:
            starting = wealth.copy()
            ids, symbols = set(), set()
        picked = row["picks"]
        stocks = sum(p["ticker"] not in tape.funds for p in picked)
        require(stocks <= 12, "More than 12 stocks held")
        check_defense(tape, signal, picked, spec["defense"])
        counts["etf_picks"] += len(picked)-stocks
        current = {p["security"]:p["ticker"] for p in picked}
        require(Counter(e["ticker"] for e in row["exits"]) ==
                Counter(prior[k] for k in prior.keys()-current.keys()), f"{signal} exits")
        prior = current
        weights, holdings = verify_picks(tape, row, spec, ids, symbols, counts)
        stock_limit = [12,14,17,20][j] if spec["freq"] == 4 else 12
        require(len({s for s in ids if not s.startswith("ETF:")}) <= stock_limit,
                f"{signal} distinct stock limit")
        require(row["used"] <= row["reserved"] <= row["budget"] <= 20, f"{signal} reservations")
        tape.reference.validate(spec, row, j, counts)
        positions.extend(picked)
        n = tape.rows[end] - tape.rows[entry]
        for scenario in RATES:
            wealth[scenario], carried[scenario], daily = account_step(
                wealth[scenario], carried[scenario], weights, holdings, scenario, n, row)
            if daily is not None:
                path.append(daily)
        if j == spec["freq"]-1:
            saved = output["annual"][year-2011]
            require(saved["year"] == year, "Annual alignment")
            for k in RATES:
                near(wealth[k]/starting[k]-1, saved[k], f"{year} {k} annual growth")
            for symbol in ("SPY", "QQQ"):
                near(tape.passive(symbol,year), saved[symbol.lower()], f"{year} {symbol}")
            annual.append(wealth["net"]/starting["net"]-1)

    nav = np.concatenate(path)
    require(len(nav) == tape.rows[LAST]-tape.rows[schedule[0][2]]+1 and np.all(nav > 0), "Daily NAV")
    same(nav, output["nav"], "Daily balances")
    counts["daily_balances"] += len(nav)
    counts["max_dollar_error"] = max(counts["max_dollar_error"], float(abs(nav-output["nav"]).max()))
    annual = np.array(annual)
    measure(tape, positions, schedule, annual, nav, wealth, counts, output)
    return annual


HORIZONS = [(3,)]*5 + [(6,), (6,), (3,6), (6,), (6,), (1,), (3,), (6,), (3,), (3,),
             (1,), (1,3), (1,3,6), (3,6), (1,3,6)] + [(3,)]*5
QUANTILES = {4:.25, 12:.10}
BINARY = {2,5,8,11,14,16,17,22,24}


def realized(i, panel):
    """Audit the training and validation labels using only each eligible cohort."""
    date = panel.date
    peers = [date, panel.sector]
    r = {h: panel[f"y_ret{h}"] for h in HORIZONS[i-1]}
    excess = {h: v-panel[f"y_spy{h}"] for h,v in r.items()}
    volatility = np.maximum(.1, panel.vol126)
    if i in (1,23):
        residual = r[3]-r[3].groupby(peers).transform("median")
        return residual.clip(-.5,.5) if i == 1 else (2*residual/volatility).clip(-3,3)
    if i in (2,6):
        score = next(iter(r.values())).groupby(peers).rank(pct=True)
        return score.gt(.9) if i == 2 else score
    if i in (5,14,16):
        values = next(iter(r.values()))
        cohort = values[panel.x_mom.gt(.8)]
        alternative = date.map(cohort.groupby(date).mean())
        require(alternative.notna().all(), "Unknown opportunity cost")
        if i == 5:
            return values > alternative+.002
        return values >= alternative-(.10 if i == 14 else .002)
    if i == 18:
        ranks = np.column_stack([v.groupby(date).rank(pct=True) for v in r.values()])
        return (ranks.sum(axis=1)-np.ptp(ranks, axis=1))/3
    if i == 19:
        def relative(h):
            return (1+r[h].clip(lower=-.999))/(1+panel[f"y_spy{h}"])
        return np.log(relative(6)/relative(3)**2).clip(-.5,.5)
    if i == 20:
        return np.min(np.stack(list(excess.values())), axis=0).clip(-.5,.5)
    return {
        3: lambda: (2*excess[3]/np.maximum(panel.downvol, .07)).clip(-4,4),
        4: lambda: excess[3],
        7: lambda: excess[6].clip(-.5,.5),
        8: lambda: (excess[3] > .002) & (excess[6] > .002),
        9: lambda: excess[6].clip(0,.5),
        10:lambda: np.where(excess[6]<0, 2., 1.)*excess[6].clip(-.5,.5),
        11:lambda: r[1] >= -volatility/sqrt(12),
        12:lambda: r[3] - panel.y_spy3 * panel.beta.clip(-1,3),
        13:lambda: -np.square(np.clip(sqrt(2)*excess[6]/volatility,-3,0)),
        15:lambda: excess[3].clip(-.5,0),
        17:lambda: (excess[1] <= 0) | (excess[3] >= -.05),
        21:lambda: np.arcsinh(10*excess[3]),
        22:lambda: excess[3] > .03,
        24:lambda: r[3] > np.maximum(0,panel.y_spy3)+.002,
        25:lambda: r[3].groupby(date).rank(pct=True)
    }[i]()


def check_ml(frame, counts):
    from scipy.stats import rankdata

    info = read(MODELS/"manifest.json")
    for p in (INPUT, HERE/"ml.py", ROOT/"phase2/ml.py"):
        require(info["source"][str(p.relative_to(ROOT))] == digest(p), "Training input drift")
    for file in ("predictions.parquet","scores.parquet","training.csv","diagnostics.csv","reliability.csv"):
        require(info["artifacts"][file] == digest(MODELS/file), f"Changed prediction file {file}")
    model_ids = [f"p{i:02}" for i in range(1,26)]
    require([m["model"] for m in info["models"]] == model_ids, "Objective identifiers")
    require([tuple(m["horizons"]) for m in info["models"]] == HORIZONS, "Forecast horizons")
    require((info["min_months"], info["max_months"]) == (6,108), "Training window")
    for cols in info["features"].values():
        for name in cols:
            src = name.removeprefix("peer_").removesuffix("_panic").removesuffix("_weak")
            require(src.startswith("x_") and src in frame, f"Unexpected predictor {name}")
    scores = pd.read_parquet(MODELS/"scores.parquet")
    forecasts = pd.read_parquet(MODELS/"predictions.parquet")
    cols = KEY+["entry","sector","vol126","beta","downvol","x_mom"]
    cols += [k for k in frame if k.startswith("y_")]
    z = frame[cols]
    sample = z[z.date >= "2010-12"].reset_index(drop=True)
    require(info["observations"] == len(sample) == 88090, "Coverage of predictions")
    for table in (scores, forecasts):
        require(list(table.columns) == KEY+model_ids and table[KEY].equals(sample[KEY]), "Prediction keys")
        require(np.isfinite(table[model_ids].to_numpy()).all(), "Incomplete learned forecasts")
    for day, g in forecasts.groupby("date"):
        normalized = rankdata(g[model_ids].to_numpy(), axis=0)/len(g)
        same(normalized, scores.loc[g.index,model_ids], f"{day} rank transforms")
    counts["scores"] = len(sample) * len(model_ids)

    fits = pd.read_csv(MODELS/"training.csv").set_index(["model","year"])
    report = pd.read_csv(MODELS/"diagnostics.csv").set_index("model")
    require(fits.index.is_unique and len(fits) == 375, "Annual fits")
    require(report.index.is_unique and len(report) == 25, "Diagnostics")
    stamps = {k:pd.to_datetime(z[k]).to_numpy(dtype="datetime64[D]") for k in z
              if k.startswith(("y_end","y_known")) or k in ("entry","date")}
    # NaT propagates through maximum, so no row enters a composite criterion
    # until all outcomes have individually matured and become available.
    clocks = {hs:np.maximum.reduce([stamps[f"y_{label}{h}"] for h in hs
              for label in ("end","known")]+[stamps["entry"],stamps["date"]])
              for hs in set(HORIZONS)}
    groups = sample.date.str[:4].astype(int) + sample.date.str[5:7].eq("12").astype(int)
    for year in YEARS:
        cut = sample.loc[groups == year, "date"].min()
        cache = {}
        for i, (m, hs) in enumerate(zip(model_ids,HORIZONS), 1):
            if hs not in cache:
                eligible = clocks[hs] < np.datetime64(cut)
                dates = np.unique(stamps["date"][eligible])[-108:]
                require(len(dates) >= 6, "Insufficient training history")
                train = z[eligible & np.isin(stamps["date"], dates)]
                expected = dict(cutoff=cut, months=len(dates), eligible_rows=len(train),
                    earliest=str(dates[0]), latest=str(dates[-1]), observations=int((groups == year).sum()),
                    latest_end=max(train[f"y_end{h}"].max() for h in hs),
                    available=max(train[f"y_known{h}"].max() for h in hs),
                    status="fitted", trained_rows=len(train))
                cache[hs] = train, expected
            train, expected = cache[hs]
            row = fits.loc[m,year]
            for key, value in expected.items():
                require(row[key] == value, f"{m} {year} mismatched {key}")
            y = np.asarray(realized(i,train),dtype=float)
            base = np.quantile(y,QUANTILES[i]) if i in QUANTILES else y.mean()
            near(base, row.baseline, f"{m} {year} training-only constant")
            counts["fitted_folds"] += 1


    scored = stamps["date"] >= np.datetime64("2010-12-01")
    for i,(m,hs) in enumerate(zip(model_ids,HORIZONS),1):
        paired = clocks[hs][scored] <= np.datetime64(LAST)
        pred = forecasts[m][paired].to_numpy()
        if i in BINARY:
            require(np.all((pred >= 0) & (pred <= 1)), "Invalid probability")
        years = groups[paired].to_numpy()
        baseline = fits.loc[m].baseline.loc[years].to_numpy()
        actual = np.asarray(realized(i,sample[paired]),dtype=float)
        err = actual - np.vstack([pred,baseline])
        loss = err**2 if i not in QUANTILES else err*(QUANTILES[i] - (err < 0).astype(float))
        diagnostics = report.loc[m]
        for first, prefix in ((2011,""), (2021,"recent_")):
            block = years >= first
            model_loss, reference_loss = loss[:,block].mean(axis=1)
            expected = dict(scored=int((groups>=first).sum()), paired=int(block.sum()),
                error=model_loss, baseline_error=reference_loss, skill=1-model_loss/reference_loss)
            expected["unavailable"] = expected["scored"] - expected["paired"]
            for k,v in expected.items():
                near(v, diagnostics[prefix+k], f"{m} {prefix}{k}")
        counts["forecast_pairs"] += len(years)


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


def check_runs(tape, through, counts):
    plan = read(HERE/"plan.json")
    lock = digest(HERE/"plan.json")
    require(plan["baseline"]["seal"] == SEAL and plan["capital"] == CAPITAL and
            plan["ceiling"] == 20 and plan["bps"] == [10,50,0], "Unexpected study terms")
    for name, h in plan["sources"].items():
        require(digest(HERE/name) == h, f"Study input drift {name}")
    orders = plan["orderHashes"]
    require(len(orders) == len(set(orders.values())) == N+len(plan["controls"]),
            "Nonunique order path")
    previous = read(ROOT/"phase2/plan.json")["orderHashes"]
    earlier = set(previous.values())
    overlap = [k for k,h in orders.items() if k.isdigit() and h in earlier]
    require(not overlap, f"Trial duplicates an earlier study {overlap}")
    counts.update(distinct_orders=len(orders), locked_sources=len(plan["sources"]))
    rules = {r["id"]:r for r in plan["trials"]}
    require(len(plan["trials"]) == N and list(rules) == list(range(1,N+1)), "Missing trial")
    require(list(Counter(r["group"] for r in rules.values()).values()) == [30,25,20,20,25,15,15],
            "Unexpected trial groups")

    def validate(entry, name):
        require(entry["lock"] == lock, f"Wrong study lock {name}")
        out = entry["output"]
        path = [(r["entry"],sorted((p["security"],p["ticker"],round(p["target"],10)) for p in r["picks"]))
                for r in out["reviews"]]
        require(sha256(json.dumps(path).encode()).hexdigest() == orders[name], f"Order drift {name}")
        try:
            return replay(tape, entry["spec"], out, counts)
        except Exception as error:
            raise ValueError(f"Account {name}: {error}") from error

    controls, trials = {}, {}
    for name,spec in plan["controls"].items():
        control = read(RUNS/f"control-{name}.json")
        require(control["spec"] == spec, f"Changed control {name}")
        controls[name] = validate(control,name)
    for i in range(1,through+1):
        entry = read(RUNS/f"trial-{i:03}.json")
        require(all(entry[k] == v for k,v in rules[i].items()), f"Changed definition {i}")
        trials[i] = validate(entry,str(i))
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
    check_ml(frame, counts)
    if through:
        check_runs(ExtendedTape(frame), through, counts)
    seals()
    print(json.dumps(dict(counts, original_seal=SEAL, mandate=PAPER_BG), sort_keys=True, indent=2))


if __name__ == "__main__":
    main()

