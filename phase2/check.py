"""Read-only audit. Run .venv/bin/python -B -m phase2.check [--through N].

Uses archived rosters and input tapes, not phase2 feature/selection functions.
Reconstructs eligibility, feature values, label clocks, training cohorts, all
filled orders and daily portfolio balances. It does not independently refit
the estimators or choose which eligible securities the strategy should prefer.
"""
import argparse
from collections import Counter, defaultdict
from functools import lru_cache
from hashlib import sha256
import json
from math import fsum, isclose, isfinite, sqrt
from pathlib import Path

from checks.verify_campaign import SEAL, verify_seal
import numpy as np
import pandas as pd
from scipy.stats import rankdata

from lab.ledger import FAILURES
from lab.price_review import DISPUTED
from lab.target_data import series

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DATA = ROOT / "lab/data"
RUNS = HERE / "runs"
MODELS = HERE / "models"
INPUT = HERE / "inputs.parquet"
YEARS = range(2011, 2026)
HORIZONS = (1, 3, 6, 12)
KEY = ["date", "ticker"]
CAPITAL = 10000.
LAST = "2025-12-31"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def near(expected, observed, label):
    if not isfinite(observed) or not isclose(expected, observed, abs_tol=1e-9, rel_tol=1e-10):
        raise ValueError(f"{label}: expected {expected}, got {observed}")


def same(expected, observed, label):
    np.testing.assert_allclose(observed, expected, atol=1e-10, rtol=1e-10,
                               equal_nan=True, err_msg=label)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def sources():
    """Resolve confirmed records by keyed replacement, preserving corrected nulls."""
    members = pd.read_csv(DATA / "members.csv", usecols=KEY+["entry", "start_date"])
    members = members[members.date.str[:7].between("2009-12", "2025-11")]
    intervals = pd.read_csv(DATA / "intervals.csv", keep_default_na=False)
    joined = members.merge(intervals[["ticker", "start_date", "end_date"]],
                           on=["ticker", "start_date"], how="left", validate="m:1")
    require((joined.start_date <= joined.date).all() and
            ((joined.end_date == "") | (joined.date < joined.end_date)).all() and
            joined.end_date.notna().all(), "Invalid membership interval")
    identity = pd.read_csv(DATA / "identity.csv.gz", usecols=KEY+[
        "security_id", "issuer_id", "historical_sector", "classification_date"])
    joined = joined.merge(identity, on=KEY, how="left", validate="1:1")
    require(joined.security_id.notna().all(), "Missing historical identity")
    joined = joined.rename(columns={"security_id": "security", "issuer_id": "issuer",
                                    "historical_sector": "sector"})
    facts = pd.read_csv(DATA / "fundamentals.csv.gz")
    corrected = pd.read_csv(ROOT / "evidence/fundamentals_confirmed.csv.gz")
    require(not facts.duplicated(KEY).any() and not corrected.duplicated(KEY).any(),
            "Duplicate fundamental row")
    facts = pd.concat([facts, corrected]).drop_duplicates(KEY, keep="last")
    joined = joined.merge(facts, on=KEY, how="left", validate="1:1")
    news = pd.read_csv(DATA / "news.csv.gz")
    joined = joined.merge(news, on=KEY, how="left", validate="1:1")
    joined.loc[~(joined.news_date >= joined.start_date).fillna(False), "n_tone"] = np.nan
    for stamp in ("filing_date", "classification_date", "news_date"):
        age = pd.to_datetime(joined.date) - pd.to_datetime(joined[stamp])
        require(age.dropna().dt.days.ge(2).all(), f"Insufficient lag for {stamp}")
    macro = pd.read_csv(DATA / "vintages.csv")
    joined = joined.merge(macro, on="date", how="left", validate="m:1")
    for name in ("production", "payroll", "cpi", "unemployment"):
        require((joined[name+"_screen"] <= joined.date).fillna(False).all(), f"Late {name} vintage")
    return joined


def feature_values(history, market, g):
    """Recompute all training predictors before removing unlinked issuers."""
    p = history
    r = p[1:]/p[:-1]-1
    spy = market["SPY"].to_numpy()
    m = spy[1:]/spy[:-1]-1
    fields = {k:g[k].to_numpy() for k in g if k.startswith(("f_", "v_")) or k == "n_tone"}
    for h in (5, 21, 63, 126, 252):
        fields[f"ret{h}"] = p[-1]/p[-1-h]-1
    for h in (21, 63, 126):
        fields[f"vol{h}"] = np.std(r[-h:], axis=0, ddof=1)*sqrt(252)
    for h in (50, 100, 200):
        fields[f"ma{h}"] = p[-1]/p[-h:].mean(axis=0)-1
    fields.update(
        cross=p[-50:].mean(axis=0)/p[-200:].mean(axis=0)-1,
        mom=p[-22]/p[0]-1,
        peak=p[-1]/p.max(axis=0)-1,
        pull=p[-1]/p[-63:].max(axis=0)-1,
        worst=(p/np.maximum.accumulate(p, axis=0)-1).min(axis=0),
        beta=((r-r.mean(axis=0))*(m-m.mean())[:, None]).sum(axis=0)/((m-m.mean())**2).sum(),
        downvol=np.sqrt(np.square(np.minimum(r, 0)).sum(axis=0)),
        positive=(r > 0).mean(axis=0))
    for src, dst in (("mom", "indmom"), ("ret21", "ind21")):
        v = pd.Series(fields[src], index=g.index)
        fields[dst] = (v-v.groupby(g.sector).transform("median")).to_numpy()
    features = {}
    for name, values in fields.items():
        clean = np.where(np.isfinite(values), values, np.nan)
        rank = rankdata(clean, nan_policy="omit") / max(1, np.isfinite(clean).sum())
        features["x_"+name] = np.nan_to_num(rank, nan=.5)
    for name in ("f_sales_yoy", "f_roa", "v_book_float", "n_tone"):
        features["x_missing_"+name] = g[name].isna().to_numpy(dtype=float)
    features.update(x_market=spy[-1]/spy[-200:].mean()-1, x_mvol=m[-63:].std(ddof=1)*sqrt(252),
                    x_breadth=(fields["ma200"] > 0).mean(), x_spy63=spy[-1]/spy[-64]-1,
                    x_spydd=spy[-1]/spy.max()-1, x_vix=market["^VIX"].dropna().iloc[-1]/100,
                    x_spread=(market["^TNX"].dropna().iloc[-1]-market["^IRX"].dropna().iloc[-1])/100)
    for name in ("production", "payroll", "cpi", "unemployment"):
        features["x_"+name] = g[name].to_numpy()
    # The trading rules can also read unranked fields, including two non-ML signals.
    fields["breakout"] = p[-1]/p[:-1].max(axis=0)-1
    fields["rel63"] = fields["ret63"]-features["x_spy63"]
    return pd.DataFrame(features, index=g.index), pd.DataFrame(fields, index=g.index)


def check_inputs(frame, counts):
    """Membership, 253 trading-day histories and labels from the pre-overlay tape."""
    px, marks, events, _ = series()
    require(px.index.equals(marks.index) and px.columns.equals(marks.columns), "Misaligned tape")
    tape, economic = px.to_numpy(), marks.to_numpy()
    ends = {d[:7]:d for d in px.index if "2009-12" <= d[:7] <= "2025-12"}
    dates = list(ends.values())
    require(len(dates) == 193 and dates[-1] == LAST, "Incorrect label calendar")
    rows = {d:i for i,d in enumerate(px.index)}
    cols = {t:i for i,t in enumerate(px.columns)}
    deals = defaultdict(list)
    for event in events.itertuples():
        deals[event.ticker].append(event)
    features = sorted(c for c in frame if c.startswith("x_"))
    require(np.isfinite(frame[features].to_numpy()).all(), "Non-finite model inputs")
    require(not frame.duplicated(KEY).any(), "Duplicate inputs")
    archived = sources().sort_values(KEY)
    by_day = {d:g for d,g in frame.groupby("date")}
    require(list(by_day) == [px.index[rows[day]-1] for day in dates[:-1]], "Wrong signal schedule")
    require(archived.date.nunique() == len(by_day), "Missing archived roster")
    for j, (day, membership) in enumerate(archived.groupby("date")):
        start = dates[j]
        i = rows[start]
        require(day == px.index[i-1] and i >= 253, f"{day} signal must precede execution")
        locs = np.array([cols[t] for t in membership.ticker])
        past = tape[i-253:i, locs]
        complete = ((past > 0) & np.isfinite(past)).all(axis=0)
        all_names = membership[complete]
        values, raw = feature_values(past[:, complete], px.iloc[i-253:i], all_names)
        pool = all_names[~all_names.issuer.str.startswith("UNKNOWN:")]
        g = by_day[day]
        require(sorted(values.columns) == features, "Feature schema")
        require(pool.ticker.tolist() == g.ticker.tolist() and g.entry.eq(start).all(),
                f"{day} altered eligibility or fill date")
        meta = ["entry", "issuer", "security", "sector", "classification_date",
                "filing_date", "accession", "news_date", "start_date", "period_end", "float_date"]
        pd.testing.assert_frame_equal(pool[meta].reset_index(drop=True), g[meta].reset_index(drop=True),
                                      check_dtype=False)
        same(values.loc[pool.index, features].to_numpy(), g[features].to_numpy(), f"{day} predictors")
        same(raw.loc[pool.index].to_numpy(), g[raw.columns].to_numpy(), f"{day} raw signals")
        locs = np.array([cols[t] for t in g.ticker])
        for h in HORIZONS:
            names = [k+str(h) for k in ("y_end", "y_ret", "y_spy", "y_known")]
            if j+h >= len(dates):
                require(g[names].isna().all().all(), f"{day} labels past archive")
                continue
            end = dates[j+h]
            b = rows[end]
            require(g[names[0]].eq(end).all(), f"{day} wrong {h}m maturity")
            same(px.at[end, "SPY"]/px.at[start, "SPY"]-1, g[names[2]], f"{day} benchmark label")
            purchase = tape[i, locs]
            final = economic[b, locs]
            gaps = np.isnan(economic[i:b+1, locs]).sum(axis=0)
            known = np.full(len(g), end, dtype=object)
            ok = np.isfinite(purchase) & (purchase > 0) & np.isfinite(final)
            for k, t in enumerate(g.ticker):
                settled = False
                for ev in deals.get(t, ()):
                    if start >= ev.stop_before or end < ev.effective:
                        continue
                    if start < ev.effective and end < ev.stop_before:
                        known[k] = max(known[k], ev.filed)
                        settled = True
                    else:
                        ok[k] = False
                if (gaps[k] > 2 and not settled) or known[k] > LAST or any(
                        start <= d <= end for d in DISPUTED.get(t, ())):
                    ok[k] = False
            known[~ok] = ""
            target = np.full(len(g), np.nan)
            target[ok] = final[ok]/purchase[ok]-1
            require(np.array_equal(g[names[3]].fillna("").to_numpy(), known), f"{day} availability {h}m")
            same(target, g[names[1]], f"{day} realized label {h}m")
            counts["verified_labels"] += int(ok.sum())
    counts.update(input_rows=len(frame), features=len(features), signal_months=len(by_day))


QUANTILE = {"ml10": .80, "ml11": .10, "ml15": .20}


def label(model, selected, signal, returns, excess):
    """Independent training targets for the pre-fit baselines and realized losses."""
    def r(h):
        return returns[h][selected]

    def e(h):
        return excess[h][selected]

    def rank(h):
        group = pd.Series(r(h)).groupby(signal[selected])
        return (group.rank()/group.transform("size")).to_numpy()

    target = {
        "ml01": lambda: r(1) >= 0, "ml02": lambda: e(3) >= -.05, "ml03": lambda: e(3),
        "ml04": lambda: rank(6) > .2, "ml05": lambda: r(3) >= -.1, "ml06": lambda: rank(1),
        "ml07": lambda: rank(3) > .8, "ml08": lambda: e(6), "ml09": lambda: rank(12),
        "ml10": lambda: r(3), "ml11": lambda: r(1), "ml12": lambda: r(6) >= -.15,
        "ml13": lambda: np.minimum(r(3), 0), "ml14": lambda: -np.minimum(e(6), 0)**2,
        "ml15": lambda: r(6), "ml16": lambda: e(3) > e(1), "ml17": lambda: e(6) > e(3),
        "ml18": lambda: e(12)-e(6), "ml19": lambda: np.mean([e(1), e(3), e(6)], axis=0),
        "ml20": lambda: np.maximum(e(6), e(12)) > np.maximum(e(1), e(3))
    }[model]()
    return target.astype(float)


def check_training(frame, counts):
    """Recompute fit timing and sample sizes, then verify every saved score."""
    info = json.loads((MODELS / "manifest.json").read_text())
    for path in (INPUT, HERE / "ml.py"):
        require(digest(path) == info["source"][path.name], f"Changed training input {path.name}")
    for name in ("scores.parquet", "predictions.parquet", "training.csv", "diagnostics.csv", "reliability.csv"):
        require(digest(MODELS / name) == info["artifacts"][name], f"Changed training artifact {name}")
    require(info["features"] == sorted(c for c in frame if c.startswith("x_")), "Unapproved predictors")
    require(info["min_months"] == 6 and info["max_months"] == 108, "Changed fit window")
    horizons = [(1,), (3,), (3,), (6,), (3,), (1,), (3,), (6,), (12,), (3,), (1,),
                (6,), (3,), (6,), (6,), (1,3), (3,6), (6,12), (1,3,6), (1,3,6,12)]
    objectives = {f"ml{i:02}":h for i,h in enumerate(horizons, start=1)}
    require({o["model"]:tuple(o["horizons"]) for o in info["models"]} == objectives,
            "Unexpected objectives")
    fold = pd.read_csv(MODELS / "training.csv", keep_default_na=False).set_index(["model", "year"])
    require(fold.index.is_unique and len(fold) == len(YEARS)*len(objectives), "Training fold count")
    predictions = pd.read_parquet(MODELS / "predictions.parquet")
    scores = pd.read_parquet(MODELS / "scores.parquet")
    test = frame[frame.date >= "2010-12"].reset_index(drop=True)
    require(len(test) == info["observations"], "Missing forecast rows")
    for table in (scores, predictions):
        require(list(table) == KEY+list(objectives) and table[KEY].equals(test[KEY]), "Prediction keys")
    signal = pd.to_datetime(frame.date).to_numpy(dtype="datetime64[D]")
    split = test.date.str[:4].astype(int) + test.date.str[5:7].eq("12").astype(int)
    returns = {h:frame[f"y_ret{h}"].to_numpy() for h in HORIZONS}
    excess = {h:returns[h]-frame[f"y_spy{h}"].to_numpy() for h in HORIZONS}

    def horizon_clock(operand):
        maturities = {}
        for h in HORIZONS:
            maturities[h] = pd.to_datetime(frame[f"y_{operand}{h}"]).to_numpy(dtype="datetime64[D]")
        return {hs:np.maximum.reduce([maturities[h] for h in hs]) for hs in set(horizons)}
    known, end = horizon_clock("known"), horizon_clock("end")
    for year in YEARS:
        year_mask = split.eq(year).to_numpy()
        cut = test.date[year_mask].min()
        cache = {}
        for model, hs in objectives.items():
            # Missing horizons propagate through maximum and cannot precede the cutoff.
            if hs not in cache:
                eligible = known[hs] < np.datetime64(cut)
                months = np.unique(signal[eligible])[-108:]
                if len(months):
                    eligible &= signal >= months[0]
                cache[hs] = dict(cutoff=cut, months=len(months), eligible_rows=int(eligible.sum()),
                    observations=int(year_mask.sum()), earliest=str(months[0]) if len(months) else "",
                    latest=str(months[-1]) if len(months) else "",
                    latest_end=str(end[hs][eligible].max()) if len(months) else "",
                    available=str(known[hs][eligible].max()) if len(months) else "")
            expected = cache[hs]
            row = fold.loc[model, year]
            for key, value in expected.items():
                require(row[key] == value, f"{model} {year} {key} training mismatch")
            forecast = predictions.loc[year_mask, model].to_numpy()
            if expected["months"] < 6:
                require(row.status == "momentum_fallback" and row.trained_rows == 0 and
                        np.isnan(forecast).all(), f"{model} {year} insufficient history")
                counts["fallback_folds"] += 1
            else:
                require(row.status == "fitted" and row.trained_rows == expected["eligible_rows"] and
                        np.isfinite(forecast).all(), f"{model} {year} missing fit")
                valid = (signal >= np.datetime64(expected["earliest"])) & (known[hs] < np.datetime64(cut))
                y = label(model, valid, signal, returns, excess)
                baseline = np.quantile(y, QUANTILE[model]) if model in QUANTILE else y.mean()
                near(baseline, float(row.baseline), f"{model} {year} training baseline")
                counts["fitted_folds"] += 1
    names = list(objectives)
    for day, batch in predictions.groupby("date"):
        rank = rankdata(batch[names].to_numpy(), axis=0)/len(batch)
        momentum = test.x_mom.loc[batch.index].to_numpy()[:, None]
        same(np.where(np.isnan(rank), momentum, rank), scores.loc[batch.index, names], f"{day} ranks")
    counts["scores"] = len(scores)*len(names)
    diagnostics = pd.read_csv(MODELS / "diagnostics.csv").set_index("model")
    evaluation = np.flatnonzero(frame.date >= "2010-12")
    for model, hs in objectives.items():
        pred = predictions[model].to_numpy()
        learned = np.isfinite(pred)
        paired = learned & ~np.isnat(known[hs][evaluation])
        y = label(model, evaluation[paired], signal, returns, excess)
        baseline = split[paired].map(fold.loc[model].baseline).to_numpy(dtype=float)
        errors = np.vstack([y-pred[paired], y-baseline])
        losses = errors**2 if model not in QUANTILE else (QUANTILE[model]-(errors < 0))*errors
        model_error, base_error = losses.mean(axis=1)
        audit = dict(scored=len(test), learned=learned.sum(), fallback=(~learned).sum(),
                     paired=len(y), unavailable=learned.sum()-len(y), error=model_error,
                     baseline_error=base_error, skill=1-model_error/base_error)
        for k, expected in audit.items():
            near(expected, diagnostics.loc[model, k], f"{model} {k}")
        counts["forecast_pairs"] += len(y)


class Tape:
    """Separate valuation from labels and decisions. Price from daily observations."""

    def __init__(self, frame):
        from frequency.market import Market
        from phase2.quality.overlay import apply
        market = Market()
        baseline = market.px.copy()
        apply(market)
        require(baseline.equals(market.px), "Overlay modified a selectable quote")
        require(baseline.index.equals(market.marks.index) and
                baseline.columns.equals(market.marks.columns), "Unaligned economic series")
        self.raw = baseline.to_numpy()
        self.valuation = market.marks.to_numpy()
        self.dates = list(baseline.index)
        self.rows = {d:i for i,d in enumerate(self.dates)}
        self.columns = {name:i for i,name in enumerate(baseline.columns)}
        self.ends = {day[:7]:day for day in self.dates}
        self.events, self.links = market.deals, market.keys
        self.eligible = {(r.date,r.ticker):(r.security,r.issuer,r.sector)
                         for r in frame[KEY+["security", "issuer", "sector"]].itertuples()}

    def calendar(self, freq):
        require(freq in (1,2,3,4,6,12), "Invalid number of reviews")
        closes = [self.ends["2010-12"]]
        for y in YEARS:
            closes.extend(self.ends[f"{y}-{month:02}"] for month in range(12//freq, 13, 12//freq))
        return [(int(b[:4]), self.dates[self.rows[a]-1], a, b) for a,b in zip(closes, closes[1:])]

    def passive(self, name, year):
        a, b = self.ends[f"{year-1}-12"], self.ends[f"{year}-12"]
        col = self.columns[name]
        return self.raw[self.rows[b], col]/self.raw[self.rows[a], col]-1

    @lru_cache(None)
    def path(self, name, entry, end):
        """Return daily value per filled dollar and cash vs successor at the end."""
        i, j, col = self.rows[entry], self.rows[end], self.columns[name]
        price = self.raw[i, col]
        if not isfinite(price) or price <= 0:
            return None, None, 0., False, "entry unavailable, cash"
        quotes = self.valuation[i:j+1, col]
        near(price, quotes[0], f"{entry} purchase {name}")
        observed = np.flatnonzero(~np.isnan(quotes))
        conditions = []
        if len(observed) < observed[-1]+1:
            conditions.append("interior quote gap, carry")
        stale = observed[-1] != len(quotes)-1
        if len(observed) < len(quotes):
            quotes = pd.Series(quotes).ffill().to_numpy()
        value = quotes/price
        require(np.isfinite(value).all() and (value > 0).all(), f"{entry} invalid marks {name}")
        failure = FAILURES.get(name, "")
        if stale and entry < failure <= end:
            value[self.rows[failure]-i:] = 0.
            conditions.append("bank failure, write off")
            stale = False
        if stale:
            conditions.append("last mark held flat")
        status = " / ".join(conditions) or "observed"
        successor, _, _ = self.eligible[self.dates[i-1], name]
        cash = 0.
        for event in self.events.get(name, ()):
            if not entry < event.effective <= end:
                continue
            require(end < event.stop_before, f"{name} ambiguous settlement")
            if event.action == "cash":
                successor, cash, status = None, value[-1], "cash settlement"
            else:
                successor = self.links[event.effective, event.successor]
                status = "shares of "+event.successor
                if event.cash_component > 0:
                    cash = event.cash_component*event.reference_adjusted/(event.last_raw*price)
        require(0 <= cash <= value[-1]+1e-9, f"{name} invalid settlement cash")
        disputed = any(entry <= d <= end for d in DISPUTED.get(name, ()))
        if disputed:
            status += " / disputed"
        if stale and "last mark" not in status:
            status += " / last mark held flat"
        return value[1:], successor, cash, stale or disputed, status


def budget(opening, carried, target, rate):
    """Solve net capital C + rate * sum(abs(C*w - old)) = opening.

    Each holding crosses from selling to buying at old/w. On the interval
    between successive crossings the entire equation is linear. Include
    unmatched liquidations in the intercept, ignore pre-existing cash.
    """
    points = sorted((carried.get(k, 0.)/w, w) for k,w in target.items() if w > 0)
    intercept, slope = fsum(carried.values()), -fsum(target.values())
    for breakpoint, weight in points + [(float("inf"), 0.)]:
        capital = (opening-rate*intercept)/(1+rate*slope)
        if capital <= breakpoint:
            break
        slope += 2*weight
        intercept -= 2*weight*breakpoint
    turnover = fsum(abs(capital*target.get(k, 0.)-carried.get(k, 0.)) for k in carried.keys() | target.keys())
    fees = rate*turnover
    require(0 < capital <= opening+1e-8, "Overdrawn account")
    near(opening, capital+fees, "Self-financing trades")
    return capital, turnover, fees


def verify_picks(tape, row, spec, ids, tickers, counts):
    signal, entry, end = row["signal"], row["entry"], row["end"]
    picks = row["picks"]
    n = len(picks)
    for field in ("ticker", "issuer", "security"):
        require(len({p[field] for p in picks}) == n, f"{signal} duplicate {field}")
    require(n <= spec["size"] <= 20, f"{signal} portfolio size")
    sectors = Counter(p["sector"] for p in picks)
    require(max(sectors.values(), default=0) <= spec["limit"] <= 2, f"{signal} sector limit")
    ids.update(p["security"] for p in picks)
    tickers.update(p["ticker"] for p in picks)
    require(max(len(ids), len(tickers)) == row["used"] <= 20, f"{signal} annual limit/tally")
    counts["max_distinct"] = max(counts["max_distinct"], row["used"])
    counts["picks"] += n
    require(fsum(p["target"] for p in picks) <= 1+1e-12, f"{signal} target exposure")
    weights, holdings = {}, {}
    for pick in picks:
        name = pick["ticker"]
        security = pick["security"]
        require(tape.eligible.get((signal, name)) == (security, pick["issuer"], pick["sector"]),
                f"{signal} {name} ineligible or wrong identity")
        path, successor, cash, unresolved, status = tape.path(name, entry, end)
        prices = tape.valuation[tape.rows[entry]:tape.rows[end]+1, tape.columns[name]]
        require(int(np.isnan(prices).sum()) == pick["missing"] and successor == pick["successor"],
                f"{signal} {name} gap or settlement")
        require(status == pick["status"] and unresolved == pick["unresolved"],
                f"{signal} {name} mark status")
        counts["unresolved"] += int(unresolved)
        near(path[-1]-1 if path is not None else 0., pick["gross"], f"{name} {entry} holding return")
        weight = pick["weight"]
        require(0 <= weight <= 1 and 0 < pick["target"] <= 1, f"{name} {entry} weight")
        if path is None:
            require(weight == 0, f"{name} {entry} untradeable")
            counts["unfilled"] += 1
        else:
            near(pick["target"], weight, f"{name} {entry} fill")
            weights[security] = weight
            holdings[security] = path, successor, cash, unresolved
    near(fsum(weights.values()), row["exposure"], f"{signal} gross exposure")
    return weights, holdings


def replay(tape, spec, output, counts):
    """One continuous account, including all turnover at calendar year boundaries."""
    rates = {"net":.001, "stress":.005, "zero":.001, "free":0.}
    cash = dict.fromkeys(rates, CAPITAL)
    books = {k:{} for k in rates}
    nav = [np.array([CAPITAL])]
    ids, tickers = set(), set()
    schedule = tape.calendar(spec["freq"])
    counts["accounts"] += 1
    counts["reviews"] += len(schedule)
    annual = []
    previous = {}
    for j, (row, expected) in enumerate(zip(output["reviews"], schedule, strict=True)):
        require(tuple(row[k] for k in ("year", "signal", "entry", "end")) == expected,
                f"Review {j} incorrect calendar")
        year, signal, entry, end = expected
        if j % spec["freq"] == 0:
            ids.clear()
            tickers.clear()
            year_open = {s:cash[s]+fsum(books[s].values()) for s in rates}
        month = j % spec["freq"]
        budgeted = spec["size"]
        if month:
            budgeted += (20-spec["size"])*month//(spec["freq"]-1)
        require(row["budget"] == budgeted and row["used"] <= row["reserved"] <= budgeted,
                f"{signal} reservation budget")
        current = {p["security"]:p["ticker"] for p in row["picks"]}
        require(Counter(x["ticker"] for x in row["exits"]) ==
                Counter(previous[k] for k in previous.keys()-current.keys()), f"{signal} exits")
        previous = current
        target, holdings = verify_picks(tape, row, spec, ids, tickers, counts)
        for scenario, rate in rates.items():
            base = scenario == "net"
            opening = fsum(books[scenario].values())+cash[scenario]
            capital, volume, fees = budget(opening, books[scenario], target, rate)
            reserve = capital*(1-fsum(target.values()))
            if base:
                near(opening, row["opening"], f"{entry} starting balance")
                near(volume/opening, row["turnover"], f"{entry} turnover")
                near(fees, row["fees"], f"{entry} fees")
                near(reserve, row["cash"], f"{entry} cash")
                daily = np.full(tape.rows[end]-tape.rows[entry], reserve)
            ending = defaultdict(float)
            for key, (path, successor, settlement, unresolved) in holdings.items():
                if scenario == "zero" and unresolved:
                    continue
                amount = target[key]*capital
                if base:
                    daily += amount*path
                if successor:
                    ending[successor] += amount*(path[-1]-settlement)
                reserve += amount*settlement
            books[scenario], cash[scenario] = ending, reserve
            close = fsum(ending.values())+reserve
            near(close/opening-1, row[scenario], f"{entry} {scenario} return")
            if base:
                near(close, row["closing"], f"{entry} close")
                near(close, daily[-1], f"{entry} daily marks")
                nav.append(daily)
        if (j+1) % spec["freq"] == 0:
            for s in rates:
                growth = (cash[s]+fsum(books[s].values()))/year_open[s]-1
                near(growth, output["annual"][year-2011][s], f"{year} {s}")
            annual.append(nav[-1][-1]/year_open["net"]-1)
    for year, net, saved in zip(YEARS, annual, output["annual"], strict=True):
        require(year == saved["year"], f"Annual rollup {year}")
        near(net, saved["net"], f"{year} account return")
        for benchmark in ("spy", "qqq"):
            near(tape.passive(benchmark.upper(), year), saved[benchmark], f"{year} {benchmark}")
    nav = np.concatenate(nav)
    require(len(nav) == tape.rows[LAST]-tape.rows[schedule[0][2]]+1, "Incomplete NAV calendar")
    require((nav > 0).all(), "Nonpositive NAV")
    same(nav, output["nav"], "NAV from marked positions")
    counts["daily_balances"] += len(nav)
    counts["max_dollar_error"] = max(counts["max_dollar_error"], float(abs(nav-output["nav"]).max()))
    returns = np.diff(nav)/nav[:-1]
    metrics = {s:(fsum(books[s].values())+cash[s])/CAPITAL-1 for s in rates}
    metrics["total"] = metrics.pop("net")
    metrics["sharpe"] = sqrt(252)*returns.mean()/returns.std(ddof=1)
    metrics["drawdown"] = min(nav/np.maximum.accumulate(nav)-1)
    reviews = output["reviews"]
    positions = [p for row in reviews for p in row["picks"]]
    other = {"Annual reselection", "No longer eligible", "Market exposure cut", "Rank or portfolio limit"}
    metrics.update(cagr=(nav[-1]/nav[0])**(1/15)-1, volatility=sqrt(252)*returns.std(ddof=1),
                   count=len(positions), fees=fsum(row["fees"] for row in reviews),
                   turnover=fsum(row["turnover"] for row in reviews)/15,
                   exposure=fsum(row["exposure"] for row in reviews)/len(reviews),
                   maxUsed=max(row["used"] for row in reviews),
                   unresolved=sum(p["unresolved"] for p in positions),
                   unfilled=sum(p["weight"] == 0 for p in positions),
                   triggers=sum(e["reason"] not in other for row in reviews for e in row["exits"]))
    for i, name in enumerate(("early", "middle", "recent")):
        start, stop = 2010+5*i, 2015+5*i
        a, b = [tape.rows[tape.ends[f"{year}-12"]]-tape.rows[schedule[0][2]] for year in (start, stop)]
        metrics[name] = nav[b]/nav[a]-1
    for symbol, wins in (("SPY", "wins"), ("QQQ", "qqqWins")):
        passive = np.array([tape.passive(symbol, y) for y in YEARS])
        metrics[wins] = int((np.asarray(annual) > passive).sum())
        metrics[symbol.lower()] = np.prod(1+passive)-1
        metrics["recent"+symbol.title()] = np.prod(1+passive[-5:])-1
    require(set(metrics) == set(output["summary"]), "Unknown summary fields")
    for key, value in metrics.items():
        near(value, output["summary"][key], f"Summary {key}")
    return np.array(annual)


def sign_p(gaps):
    """Flipping a subset increases the observed sum iff that subset sums to <= 0."""
    partial = np.array([0.])
    for gap in gaps:
        partial = np.concatenate([partial, partial+gap])
    require(len(partial) == 32768, "Expected 15 annual pairs")
    return np.count_nonzero(partial <= 5e-13) / len(partial)


def paired(trials, control, spy, rules, counts):
    family = json.loads((RUNS / "family.json").read_text())
    rows = {row["id"]:row for row in family}
    require(len(family) == len(rows) and set(rows) == set(trials), "Incomplete comparison family")
    for p_key, adj_key in (("p", "holm"), ("controlP", "controlHolm")):
        ranked = []
        for i, annual in trials.items():
            reference = spy if p_key == "p" else control[rules[i]["control"]]
            p = sign_p(annual-reference)
            near(p, rows[i][p_key], f"Trial {i} {p_key}")
            ranked.append((p, i))
        adjusted = 0.
        for rank, (p, i) in enumerate(sorted(ranked)):
            adjusted = max(adjusted, min(1., p*(len(ranked)-rank)))
            near(adjusted, rows[i][adj_key], f"Trial {i} {adj_key}")
            counts["paired_tests"] += 1


def check_runs(tape, through, counts):
    plan = json.loads((HERE / "plan.json").read_text())
    stamp = digest(HERE / "plan.json")
    require(plan["baseline"]["seal"] == SEAL and plan["capital"] == CAPITAL and
            plan["ceiling"] == 20 and plan["bps"] == [10,50,0], "Unexpected protocol")
    for source, checksum in plan["sources"].items():
        require(digest(HERE / source) == checksum, f"Changed protocol source {source}")
    hashes = plan["orderHashes"]
    require(len(hashes) == len(set(hashes.values())) == 100+len(plan["controls"]), "Duplicate order path")

    def verify_orders(account, name):
        require(account["lock"] == stamp, f"Outdated lock {name}")
        path = [(r["entry"], sorted((p["security"], p["ticker"], round(p["target"], 10))
                                    for p in r["picks"])) for r in account["output"]["reviews"]]
        require(sha256(json.dumps(path).encode()).hexdigest() == hashes[name], f"Changed targets {name}")

    rules = {t["id"]:t for t in plan["trials"]}
    require(list(rules) == list(range(1, 101)) and len(plan["trials"]) == 100, "Trial plan")
    spy = np.array([tape.passive("SPY", y) for y in YEARS])
    required = {rules[i]["control"] for i in range(1, through+1)}
    controls, trials = {}, {}
    for name, spec in plan["controls"].items():
        path = RUNS / f"control-{name}.json"
        if through < 100 and name not in required and not path.exists():
            continue
        control = json.loads(path.read_text())
        verify_orders(control, name)
        require(control["spec"] == spec, f"Changed control {name}")
        controls[name] = replay(tape, spec, control["output"], counts)
    require(required <= set(controls), "Missing matched control")
    for i in range(1, through+1):
        item = json.loads((RUNS / f"trial-{i:03}.json").read_text())
        verify_orders(item, str(i))
        require(all(item[k] == v for k,v in rules[i].items()), f"Changed trial {i}")
        try:
            trials[i] = replay(tape, item["spec"], item["output"], counts)
        except Exception as error:
            raise ValueError(f"Trial {i}: {error}") from error
    if through == 100:
        paired(trials, controls, spy, rules, counts)
        manifest = json.loads((RUNS / "manifest.json").read_text())
        require(manifest["lock"] == stamp and manifest["files"] == {
            p.name:digest(p) for p in RUNS.glob("*.json") if p.name != "manifest.json"},
            "Run archive integrity")
    counts.update(trials=len(trials), controls=len(controls))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--through", type=int, default=100, metavar="N",
                        help="audit trials 1..N (default 100). Use 0 for inputs and ML only")
    through = parser.parse_args().through
    require(0 <= through <= 100, "Trial count outside 0..100")
    verify_seal()
    counts = Counter()
    frame = pd.read_parquet(INPUT).sort_values(KEY).reset_index(drop=True)
    check_inputs(frame, counts)
    check_training(frame, counts)
    if through:
        check_runs(Tape(frame), through, counts)
    verify_seal()
    print(json.dumps(dict(counts, seal_2027=SEAL), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
