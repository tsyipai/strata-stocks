"""Independently audit the frequency experiment without importing its engine.

Run from the project root with .venv/bin/python -B -m frequency.verify.
The accounting uses a piecewise linear dollar budget and references the
original market and settlement series. Derive ranks from the archived
monthly rosters, prices and confirmed accounting records independently.
"""
from collections import Counter, defaultdict
import csv
from functools import lru_cache
from hashlib import sha256
import json
from math import fsum, isclose, prod, sqrt
from pathlib import Path
import sys

import numpy as np
import pandas as pd
from scipy.stats import rankdata

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from lab.identity import identity
from lab.ledger import FAILURES
from lab.price_review import DISPUTED
from lab.valuation import audited
from checks.verify_campaign import verify_seal

OUT = HERE / "results"
DATA = ROOT / "lab/data"
WINDOWS = {"2011-15": (2011, 2015), "2016-20": (2016, 2020),
           "2021-25": (2021, 2025), "2011-25": (2011, 2025)}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def near(a, b, label):
    if not isclose(float(a), float(b), rel_tol=1e-10, abs_tol=1e-8):
        raise ValueError(f"{label}: expected {a}, got {b}")


def read(file):
    with file.open(newline="") as f:
        yield from csv.DictReader(f)


def account(row):
    return row["window"], row["rule"], row["mode"], int(row["freq"])


def budget(opening, prior, targets, rate):
    """Solve 12 * slot + rate * turnover(slot) == opening.

    Each interval between sorted prior dollar amounts has a constant
    number of buys and sells. Include all previous holdings in turnover,
    then remove each matched amount twice to net two opposite trades.
    """
    old = sorted(prior.get(security, 0.) for security in targets)
    total = fsum(prior.values())
    for k in range(len(old)+1):
        slope = 2*k - len(old)
        offset = total - 2*fsum(old[:k])
        slot = (opening-rate*offset)/(12+rate*slope)
        if k < len(old) and slot > old[k]:
            continue
        require(slot > 0 and (not k or slot >= old[k-1]-1e-8), "No valid slot")
        turnover = fsum(abs(slot-a) for a in old) + total - fsum(old)
        fee = rate*turnover
        near(opening, 12*slot+fee, "Dollar budget")
        return slot, fee, turnover
    raise ValueError("Unsolved dollar budget")


class Market:
    def __init__(self):
        annual = pd.read_parquet(ROOT / "lab/results/targets/rolling.parquet")
        (market, marks, events), _, _ = audited(annual[annual.year.between(2016, 2025)])
        require(market.index.equals(marks.index) and market.columns.equals(marks.columns),
                "Unaligned market and settlement series")
        self.px = market.to_numpy()
        self.marks = marks.to_numpy()
        self.row = {day:i for i,day in enumerate(market.index)}
        self.col = {name:i for i,name in enumerate(market.columns)}
        self.dates = list(market.index)
        self.ends = {day[:7]:day for day in market.index}
        self.events = defaultdict(list)
        for event in events.itertuples():
            self.events[event.ticker].append(event)
        links = events.loc[events.action.eq("stock"), ["effective","successor"]].copy()
        links.columns = ["date", "ticker"]
        linked = identity(links.reset_index(drop=True))
        self.successor = {(x.date,x.ticker):x.security_id for x in linked.itertuples()}
        members = pd.read_csv(DATA / "members.csv", keep_default_na=False)
        ids = pd.read_csv(DATA / "identity.csv.gz", keep_default_na=False)
        joint = members.merge(ids, on=["date","ticker"], validate="1:1")
        require(len(joint)==len(members), "Missing issuer record")
        self.roster = {(m.date,m.ticker):(m.issuer_id,m.security_id,m.historical_sector)
                       for m in joint.itertuples() if m.start_date<=m.date and
                       m.classification_date<=m.date and not m.issuer_id.startswith("UNKNOWN:")}
        columns = ["date","ticker","filing_date","f_sales_yoy","v_book_float","f_roa"]
        source = pd.read_csv(DATA / "fundamentals.csv.gz",usecols=columns)
        changes = pd.read_csv(ROOT / "evidence/fundamentals_confirmed.csv.gz",usecols=columns)
        financial = pd.concat([source,changes]).drop_duplicates(["date","ticker"],keep="last")
        dates = joint.date.str[:7].between("2010-12","2025-11")
        active = joint.loc[dates].merge(financial,how="left",on=["date","ticker"],validate="1:1")
        for stamp in ("filing_date","classification_date"):
            age = pd.to_datetime(active.date) - pd.to_datetime(active[stamp].replace("",np.nan))
            require(age.dropna().dt.days.ge(2).all(),f"Insufficient release lag {stamp}")
        self.universe = {day:g.set_index("ticker").sort_index() for day,g in active.groupby("date")}
        require(len(self.universe)==180,"Missing monthly roster")

    @lru_cache(None)
    def rankings(self, day):
        """Use only eligible, previously priced names and trailing information."""
        g = self.universe[day]
        i = self.row[day]
        loc = np.array([self.col[k] for k in g.index])
        series = self.px[i-252:i+1,loc]
        good = (series>0).all(axis=0)
        series,g = series[:,good],g[good]
        def pct(x):
            result = rankdata(x,nan_policy="omit") / np.isfinite(x).sum()
            return np.nan_to_num(result,nan=.5)
        momentum = pct(series[-22]/series[0]-1)
        lowvol = pct(-np.std(series[-126:]/series[-127:-1]-1,axis=0,ddof=1))
        spy = self.px[i-199:i+1,self.col["SPY"]]
        value = pct(g.v_book_float.to_numpy())
        growth = pct(g.f_sales_yoy.to_numpy())
        scores = dict(momentum_skip=momentum, dual=momentum,
                      trend_regime=momentum if spy[-1]>spy.mean() else lowvol,
                      low_vol=lowvol,sales_growth=growth,book_value=value,
                      roa=pct(g.f_roa.to_numpy()),value_momentum=momentum+value,
                      growth_momentum=momentum+growth)
        return {k:g.index[np.argsort(-v,kind="stable")].tolist() for k,v in scores.items()}

    def schedule(self, window, freq):
        require(freq in (1,2,4,12), "Unexpected trading frequency")
        first,last = WINDOWS[window]
        closes = [self.ends[f"{first-1}-12"]]
        for y in range(first,last+1):
            for month in range(12//freq,13,12//freq):
                closes.append(self.ends[f"{y}-{month:02}"])
        return [(self.dates[self.row[a]-1],a,b) for a,b in zip(closes,closes[1:])]

    @lru_cache(None)
    def history(self, entry, end, name):
        """Mark one invested dollar per session and split out corporate-action cash."""
        start, stop, col = self.row[entry], self.row[end], self.col[name]
        require(np.all(self.px[start-253:start,col]>0), f"Insufficient history {entry} {name}")
        price = self.px[start,col]
        if not np.isfinite(price):
            return None, None, None, False
        quotes = self.marks[start:stop+1,col]
        near(price,quotes[0],"Purchase at market")
        stale = np.isnan(quotes[-1])
        if np.isnan(quotes).any():
            quotes = pd.Series(quotes).ffill().to_numpy()
        values = quotes/price
        failure = FAILURES.get(name,"")
        if entry < failure <= end:
            values[self.row[failure]-start:] = 0.
            stale = False
        require(np.all(values>=0) and np.isfinite(values).all(), f"Invalid marks {name}")
        _,successor,_ = self.roster[self.dates[start-1],name]
        cash = 0.
        for event in self.events[name]:
            if entry < event.effective <= end:
                require(end < event.stop_before, f"Ambiguous successor for {name}")
                if event.action=="cash":
                    cash, successor = values[-1], None
                else:
                    successor = self.successor[event.effective,event.successor]
                    if pd.notna(event.cash_component) and event.cash_component:
                        cash = event.cash_component*event.reference_adjusted/(event.last_raw*price)
        require(0<=cash<=values[-1]+1e-8, "Invalid cash proceeds")
        suspect = any(entry<=day<=end for day in DISPUTED.get(name,()))
        return values[1:],successor,cash,stale or suspect


class Allocation:
    def __init__(self, market):
        self.m = market
        self.pool, self.symbols, self.held = set(), set(), set()

    def expected(self, rule, mode, freq, j, row):
        signal = row["signal"]
        i = self.m.row[signal]
        ranking = self.m.rankings(signal)[rule]
        budget = 12 if j==0 else 20 if mode=="immediate" else 12+8*j//(freq-1)
        ids = self.m.roster
        if j and mode=="buffer":
            preferred = {n for n in ranking[:24] if ids[signal,n][1] in self.held}
            ranking = sorted(ranking,key=lambda name:name not in preferred)
        selected,issuers,industries = {},set(),Counter()
        for name in ranking:
            issuer,sid,industry = ids[signal,name]
            if j and mode in {"exit","reset"} and sid not in self.initial:
                continue
            if issuer in issuers or industries[industry]>=2:
                continue
            if len(self.pool | {sid})>budget or len(self.symbols | {name})>budget:
                continue
            self.pool.add(sid)
            self.symbols.add(name)
            industries[industry]+=1
            issuers.add(issuer)
            prices = self.m.px[i-252:i+1,self.m.col[name]]
            if ((rule!="dual" or prices[-1]>prices[0]) and
                    (mode!="exit" or prices[-1]>prices[-200:].mean())):
                selected[sid]=name
            if len(issuers)==12:
                break
        if not j:
            self.initial = self.pool.copy()
        self.held = set(selected)
        require(int(row["budget"])==budget and
                int(row["reserved"])==max(len(self.pool),len(self.symbols))<=budget,
                f"Reserved capacity {signal}")
        return set(selected.values())


def roll(market, key, rows, baskets, signatures, controls, counts):
    window,rule,mode,freq = key
    schedule = market.schedule(window,freq)
    require(len(rows)==len(schedule), "Missing or extra intervals")
    used, symbols = defaultdict(set),defaultdict(set)
    rates = {"net":.001, "stress":.005, "zero":.001, "free":0.}
    capital = {scenario:10000. for scenario in rates}
    books = {scenario:{} for scenario in rates}
    values = [np.array([capital["net"]])]
    annual = defaultdict(list)
    for k,(row,(signal,entry,end)) in enumerate(zip(rows,schedule,strict=True)):
        year = int(end[:4])
        require((row["signal"],row["entry"],row["end"])==(signal,entry,end)
                and int(row["year"])==year, f"Invalid dates or year for {entry}")
        targets = baskets.pop((*key,year,entry),[])
        if k%freq==0:
            check = Allocation(market)
        expected = check.expected(rule,mode,freq,k%freq,row)
        require(expected=={p["ticker"] for p in targets}, f"Selection mismatch {entry} {expected}")
        counts["reviews"] += 1
        counts["selections"] += len(targets)
        require(len(targets)<=12 and len({x["issuer"] for x in targets})==len(targets),
                f"Target size or duplicate issuer {entry}")
        require(max(Counter(x["sector"] for x in targets).values(), default=0)<=2,
                f"Sector limit {entry}")
        signature = frozenset(x["security"] for x in targets)
        prior_signature = signatures.setdefault((rule,mode,freq,entry),signature)
        require(prior_signature==signature, f"Restart changed selections at {entry}")
        used[year].update(signature)
        symbols[year].update(p["ticker"] for p in targets)
        require(int(row["used"])==max(len(used[year]),len(symbols[year]))<=20,
                f"Annual security limit or tally {entry}")
        if freq==1:
            controls[window,rule,year] = frozenset(x["ticker"] for x in targets)
        funded = {}
        for p in targets:
            name = p["ticker"]
            require(market.roster.get((signal,name))==(p["issuer"],p["security"],p["sector"]),
                    f"Roster or identity mismatch {signal} {name}")
            path, successor, cash, unresolved = market.history(entry,end,name)
            near(1/12 if path is not None else 0.,p["weight"],"Weight")
            require(bool(unresolved)==(p["unresolved"]=="True"), f"Wrong stale mark {name} {entry}")
            if path is not None:
                near(path[-1]-1,p["gross"],f"{entry} {name} holding return")
                funded[p["security"]] = (path,successor,cash,unresolved)
        near(capital["net"],row["opening"],"Opening")
        require(int(row["unresolved"])==sum(int(r[-1]) for r in funded.values()), "Stale tally")
        days = market.row[end]-market.row[entry]
        for scenario,rate in rates.items():
            opening = capital[scenario]
            slot,fees,volume = budget(opening,books[scenario],funded,rate)
            reserve = (12-len(funded))*slot
            if scenario=="net":
                near(fees,row["fees"],"Fees")
                near(volume/opening,row["turnover"],"Turnover")
                near(reserve,row["cash"],"Cash")
                for p in targets:
                    near(slot if p["security"] in funded else 0.,p["invested"],"Filled amount")
                daily = np.full(days,reserve)
            ending = defaultdict(float)
            for path,successor,cash,unresolved in funded.values():
                if scenario=="zero" and unresolved:
                    continue
                if scenario=="net":
                    daily += path*slot
                if successor:
                    ending[successor] += slot*(path[-1]-cash)
                reserve += slot*cash
            books[scenario] = ending
            closing = capital[scenario] = fsum(ending.values())+reserve
            near(closing/opening-1,row[scenario],f"{scenario} interval return")
            if scenario=="net":
                near(closing,row["closing"],"Closing")
                near(closing,daily[-1],"NAV")
                counts["max_dollar_error"] = max(counts["max_dollar_error"],
                                                  abs(closing-float(row["closing"])))
                values.append(daily)
                annual[year].append(closing/opening)
    nav = np.concatenate(values)
    dates = market.dates[market.row[rows[0]["entry"]]:market.row[rows[-1]["end"]]+1]
    require(len(nav)==len(dates), "Daily account calendar")
    returns = np.diff(nav)/nav[:-1]
    metrics = dict(total=capital["net"]/10000-1,stress=capital["stress"]/10000-1,
                   zero=capital["zero"]/10000-1,free=capital["free"]/10000-1,
                   closing=capital["net"],annualized=(capital["net"]/10000)**(1/len(annual))-1,
                   volatility=returns.std(ddof=1)*sqrt(252.),
                   drawdown=np.min(nav/np.maximum.accumulate(nav)-1),
                   sharpe=returns.mean()/returns.std(ddof=1)*sqrt(252.))
    for year,growth in annual.items():
        if window=="2021-25" and freq==1 and rule in ("momentum_skip","trend_regime","low_vol","sales_growth","roa"):
            near(prod(growth)-1, controls[rule,year], f"Prior annual ledger {rule} {year}")
    return metrics


def rollups(market,ledger,summary,counts):
    annual = {}
    for item in read(OUT/"annual.csv"):
        key = account(item)
        year = int(item["year"])
        group = [r for r in ledger[key] if int(r["year"])==year]
        require(len(group)==key[-1] and (key,year) not in annual,"Duplicate or absent account-year")
        near(group[-1]["used"],item["used"],"Distinct names at year end")
        for k in ("net","stress","free","zero"):
            near(prod(1+float(g[k]) for g in group)-1,item[k],"Annual return "+k)
        for k in ("turnover","fees"):
            near(fsum(float(g[k]) for g in group),item[k],"Annual trading "+k)
        annual[key,year] = float(item["net"])
    counts["account_years"]=len(annual)
    for key,rows in ledger.items():
        start,last = WINDOWS[key[0]]
        rates=[annual[key,y] for y in range(start,last+1)]
        near(prod(v+1 for v in rates)-1,summary[key]["total"],"Yearly rollup")
        near(fsum(float(r["fees"]) for r in rows),summary[key]["fees"],"Total fees")
        near(fsum(float(r["turnover"]) for r in rows)/len(rates),summary[key]["turnover"],"Avg volume")
    # Every subset of yearly gaps can have its sign reversed. The upper tail
    # contains exactly the subsets whose summed original gaps are nonpositive.
    pairs = list(read(OUT/"paired.csv"))
    family = {("2011-25",p["rule"],p["mode"],int(p["freq"])) for p in pairs}
    require(len(pairs)==63 and family=={k for k in ledger if k[0]=="2011-25" and k[-1]>1},
            "Incomplete comparison family")
    adjusted = 0.
    for j,p in enumerate(sorted(pairs,key=lambda x:float(x["p"]))):
        key=("2011-25",p["rule"],p["mode"],int(p["freq"]))
        ref=("2011-25",p["rule"],"rotate",1)
        diff = [annual[key,y]-annual[ref,y] for y in range(2011,2026)]
        near(fsum(diff)/len(diff),p["mean_gap"],"Mean annual difference")
        near(sum(v>1e-12 for v in diff),p["year_wins"],"Win count")
        subset = np.array([0.])
        for v in diff:
            subset = np.concatenate([subset,subset+v])
        exact = np.mean(subset<=5e-13)
        near(exact,p["p"],"Sign-flip tail")
        adjusted=max(adjusted,min(1.,exact*(len(pairs)-j)))
        near(adjusted,p["holm"],"Holm adjustment")
    counts["paired_tests"] = len(pairs)
    for name,annual_data in (("benchmarks",False),("benchmark_years",True)):
        n = 0
        for b in read(OUT/(name+".csv")):
            start,last = WINDOWS[b["window"]]
            if annual_data:
                start=last=int(b["year"])
            i = market.row[market.ends[f"{start-1}-12"]]
            j = market.row[market.ends[f"{last}-12"]]
            px = market.px[i:j+1,market.col[b["rule"]]]
            near(px[-1]/px[0]-1,b["net" if annual_data else "total"],"ETF result")
            n+=1
        require(n==(60 if annual_data else 8),"Missing benchmark rows")


def main():
    verify_seal()
    manifest = json.loads((OUT/"manifest.json").read_text())
    for folder,files in ((ROOT,manifest["inputs"]["frequency"]),(OUT,manifest["files"])):
        for name,digest in files.items():
            require(sha256((folder/name).read_bytes()).hexdigest()==digest,"Changed file "+name)
    market = Market()
    ledger,positions = defaultdict(list),defaultdict(list)
    for row in read(OUT/"ledger.csv"):
        ledger[account(row)].append(row)
    for p in read(OUT/"positions.csv"):
        positions[(*account(p),int(p["year"]),p["entry"])].append(p)
    summaries = list(read(OUT/"summary.csv"))
    summary = {account(s):s for s in summaries}
    plan = json.loads((HERE/"protocol.json").read_text())
    expected = {(w,r,m,f) for w in WINDOWS for r in plan["rules"]
                for m,frequencies in plan["modes"].items() for f in frequencies}
    require(len(summary)==len(summaries) and set(summary)==set(ledger)==expected, "Incomplete results")
    counts = Counter(accounts=len(ledger))
    controls = {(d["rule"],int(d["year"])):d["net"] for d in read(ROOT/"study/annual.csv")}
    signatures = {}
    for key,rows in ledger.items():
        try:
            stats = roll(market,key,rows,positions,signatures,controls,counts)
            for metric,value in stats.items():
                near(value,summary[key][metric],metric)
        except Exception as exc:
            raise ValueError(f"{key} failed: {exc}") from exc
    require(not positions,"Extra position records")
    rollups(market,ledger,summary,counts)
    for ref in read(ROOT/"study/confirmed.csv"):
        rule=ref["rule"]
        if rule not in {"momentum_skip","trend_regime","low_vol","sales_growth","roa","book_value"}:
            continue
        for year in range(2021,2026):
            require(controls["2021-25",rule,year]==frozenset(ref[f"picks_{year}"].split()),
                    f"Prior annual selections {rule} {year}")
        row=summary["2021-25",rule,"rotate",1]
        near(ref["confirmed"],row["total"],"Confirmed filings replay")
        near(ref["stress"],row["stress"],"Confirmed filings stress")
        counts["recent_references"] += 1
    old = defaultdict(set)
    for p in read(ROOT/"checks/earlier_positions.csv"):
        old[p["strategy"],int(p["year"])].add(p["ticker"])
    for ref in read(ROOT/"checks/earlier_summary.csv"):
        rule=ref["strategy"]
        if rule not in {"momentum_skip","trend_regime","sales_growth"}:
            continue
        for year in range(2016,2021):
            require(controls["2016-20",rule,year]==old[rule,year], f"Earlier selections {rule} {year}")
        row=summary["2016-20",rule,"rotate",1]
        near(ref["total"],row["total"],f"Earlier replay {rule}")
        near(ref["stress_50bps"],row["stress"],f"Earlier stress {rule}")
        counts["early_references"] += 1
    verify_seal()
    print(json.dumps(dict(counts),indent=2))


if __name__=="__main__":
    main()
