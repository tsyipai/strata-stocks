"""Rebuild the compact annual tapes from the frozen Strata archives, offline."""

import numpy as np
import pandas as pd

from .bridges import ANCHORS
from .signals import HERE, ROOT, members, save, extract_signals, features


def bridge_marks(market):
    raw = pd.read_parquet(HERE / "bridges.parquet")
    if raw.duplicated(["symbol", "date"]).any() or not raw.volume.gt(0).all():
        raise ValueError("Invalid archive rows")
    marks = market.marks
    log = []
    for anchor, names in ANCHORS.items():
        for t in names.split():
            series = raw[raw.symbol==t].set_index("date")
            prior = series.close.loc[:anchor]
            other = market.px.loc[prior.index, t]
            corr = prior.pct_change().corr(other.pct_change(fill_method=None))
            if (len(prior) < 50 or corr < .96 or not np.isfinite(corr)
                    or abs(prior.at[anchor]-other.at[anchor]) > .011):
                raise ValueError(f"Unverified quote link {t}")
            block = series.loc[anchor:]
            daily = (block.close+block.dividend) / block.close.shift()
            if daily.dropna().sub(1).abs().max() > .5:
                raise ValueError(f"Inspect distribution in {t}")
            link = other.at[anchor]*daily.fillna(1.).cumprod()
            old = marks.loc[link.index,t]
            if old.iloc[1:].notna().any() and t not in ("HBI","JWN"):
                raise ValueError(f"Overwrite blocked for {t}")
            marks.loc[link.index,t] = link
            log.append(dict(ticker=t, anchor=anchor, last=link.index[-1], observations=len(link),
                            overlap=len(prior), correlation=corr, original=other.at[anchor],
                            close=prior.at[anchor], distributions=block.dividend.gt(0).sum()))
    pd.DataFrame(log).to_csv(HERE/"bridges.csv", index=False)
    for t in ("NLSN","ABMD","FBHS"):
        q = raw[raw.symbol==t].set_index("date")
        if not q.index.equals(marks.loc["2021-12-31":q.index[-1]].index):
            raise ValueError("Incomplete coverage for " + t)
        basis = q.close if t=="FBHS" else q.adjusted
        marks.loc[q.index,t] = marks.at[q.index[0],t]*basis/basis.iloc[0]


def add_evidence(market):
    # Only this economic tape may include prices of successor packages.
    marks = market.marks
    bridge_marks(market)
    repairs = {}
    extra = pd.read_csv(ROOT/"recovery/evidence.csv").set_index("ticker")
    for t in ("ABMD","WBA","NLSN","FBHS","PBCT","ANSS","DFS"):
        x = extra.loc[t]
        day = x.event_or_archive_date
        year = int(day[:4])
        start = marks.loc[:str(year-1)+"-12-31"].index[-1]
        end = marks.loc[:str(year)+"-12-31"].index[-1]
        basis = market.px.at[start,t]/x.entry_value
        successor, cash = "", 0.
        if t == "PBCT":
            mtb = marks.loc[day:end, "MTB"]
            if not np.allclose(mtb.iloc[[0,-1]], [x.adj_base, x.adj_end]):
                raise ValueError("MTB conversion price")
            value = x.ratio*x.end_value*mtb/x.adj_base + x.extra
            successor, cash = "SEC:0000036270:COMMON", x.extra/x.entry_value
            status = "shares of MTB plus dividend"
        elif t in ("ANSS","DFS","FBHS"):
            day = end
            successor = "bundle:FBIN+MBC" if t=="FBHS" else None
            value = x.end_value+x.extra
            status = "spin price only" if t=="FBHS" else "issuer total-return index"
        else:
            value = x.end_value
            status = "cash, contingent right at zero" if x.cap>0 else "cash settlement"
        marks.loc[day:end,t] = value*basis
        repairs[year,t] = status, day, successor, cash, x.filing_date

    # Reinvest only the successor's later distributions. Keep the stub and cash fixed.
    day = "2015-06-30"
    q = pd.read_csv(ROOT/"phase4/quality/audit_prices.csv").set_index(["ticker","date"])
    wec = marks.loc[day:"2015-12-31","WEC"]
    if not np.isclose(marks.at["2015-05-29","TEG"], q.at[("TEG","2015-05-29"),"close"]):
        raise ValueError("TEG scale")
    cash = 18.58 + 30*.007234
    marks.loc[wec.index,"TEG"] = cash + 1.128*q.at[("WEC",day),"close"]*wec/wec.iloc[0]
    repairs[2015,"TEG"] = ("shares of WEC plus stub",day,"SEC:0000783325:COMMON",
                            cash/market.px.at["2014-12-31","TEG"],day)
    # The legacy IR was Trane's registrant. Do not price it as a new issuer.
    if not np.allclose(marks.loc["2019-12-31":"2020-02-28","TT"],
                       marks.loc["2019-12-31":"2020-02-28","IR"]):
        raise ValueError("Check pre-separation IR")
    marks.loc["2020-03-02":"2020-12-31","IR"] = marks.loc["2020-03-02":"2020-12-31","TT"]
    repairs[2020,"IR"] = ("TT continuation proxy","2020-03-02",None,0.,"2020-03-02")
    repairs[2017,"DD"] = ("DWDP predecessor extension","2017-09-01",
                           "SEC:0001666700:COMMON",0.,"2017-09-01")
    return repairs


def extract_year(market, group, repairs, spy, disputed):
    year = group.year.unique().item()
    entry = market.calendar[market.calendar.get_loc(group.entry.unique().item()) + 1]
    data = market.marks.loc[entry:str(year)+'-12-31',group.ticker].copy()
    end = data.index[-1]
    # Use observed Jan session-one closes including verified 2023 quote
    # bridges. If only the previous session is observed, retain a flagged
    # one-session execution proxy and never switch to a later purchase day.
    target = data.iloc[0].copy()
    prior = market.px.loc[group.entry.unique().item(),group.ticker]
    extra = target.notna() & market.px.loc[entry,group.ticker].isna()
    allowed = {"AVB","HES","MRO","PXD","TECH","WRK","DISH"} if year==2023 else set()
    if set(target.index[extra]) - allowed - ({"BCR"} if year==2018 else set()):
        raise ValueError("Undocumented January entry")
    # A completed BCR conversion is a valuation for a prior holder only.
    target.loc[extra & ~target.index.isin(allowed)] = np.nan
    proxy = target.isna() & prior.notna()
    if set(target.index[proxy]) != {2017:{"XRX"},2023:{"FRC","SBNY"}}.get(year,set()):
        raise ValueError("Review January execution proxies")
    target = target.fillna(prior)
    data.iloc[0] = target
    if str(year) != entry[:4] or entry[5:7] != "01":
        raise ValueError("Unexpected start")
    items = []
    for row in group.itertuples():
        t, security = row.ticker, row.security_id
        ok = pd.notna(target[t])
        successor, cash, effective, available = security, 0., "", end
        detail = "observed"
        if not ok:
            detail, successor = "entry unavailable, cash", ""
            data[t] = np.nan
        else:
            for event in market.deals[t]:
                if not entry < event.effective <= end:
                    continue
                if effective or end >= event.stop_before:
                    raise ValueError("Overlapping conversion " + t)
                effective, available = event.effective, max(end, event.filed)
                if event.action == "cash":
                    successor, detail = "", "cash settlement"
                else:
                    successor = market.keys[effective, event.successor]
                    if t=="MWV":
                        # WRK joined the roster one day after conversion.
                        successor = "SEC:0001636023:COMMON"
                    detail = "shares of " + event.successor
                    if event.cash_component > 0:
                        cash = event.cash_component*event.reference_adjusted/event.last_raw/target[t]
            if (year,t) in repairs:
                if effective:
                    raise ValueError("Duplicate event " + t)
                detail,effective,key,cash,filed = repairs[year,t]
                successor = security if key is None else key
                if cash:
                    cash *= prior[t] / target[t]
                available = max(end,filed)
            # Do not cross a known scale disagreement or price the surviving stub alone.
            for day in disputed.get(t,()):
                if entry <= day <= end:
                    data.loc[(data.index>=day) & (data.index>entry),t] = np.nan
                    detail = "disputed distribution"
        items.append(dict(year=year,ticker=t,entry=entry,end=end,security=security,
                          successor=successor,entry_ok=bool(ok),entry_proxy=bool(proxy[t]),effective=effective,
                          cash_ratio=cash,status=detail,available=available,spy=spy))
    return pd.DataFrame(items), data


def extract():
    from frequency.market import Market
    from phase2.quality.overlay import apply as apply2
    from phase4.quality.overlay import apply as apply4
    from lab.price_review import DISPUTED
    market = apply4(apply2(Market()))
    roster = members()
    calendar = pd.read_csv(ROOT/"phase8/data/daily.csv",index_col="date").loc["2008":].index
    if not calendar.equals(market.calendar):
        raise ValueError("Mismatch to Phase 8 sessions")
    extract_signals(market.px, roster)
    save(features(),"features.parquet")
    repairs = add_evidence(market)
    disputed = {**DISPUTED, "DF":["2013-05-24"]}
    ref = pd.read_csv(ROOT/"phase8/data/reference.csv",index_col="date").spy
    spy = pd.read_csv(ROOT/"phase8/data/spy.csv",index_col="date").SPY
    if not ref.index.equals(calendar[calendar>="2011"]):
        raise ValueError("Incomplete benchmark")
    meta, values = [], {}
    for y, g in roster.groupby("year"):
        annual = (ref.loc[str(y):f"{y}-12-31"].iloc[1:]+1).prod()-1 if y>2010 else spy["2010-12-31"]/spy["2010-01-04"]-1
        m, data = extract_year(market,g,repairs,annual,disputed)
        meta.append(m)
        values[str(y)] = data.to_numpy()
        values[str(y)+"_dates"] = np.array(data.index, dtype="U10")
    save(pd.concat(meta, ignore_index=True),"events.parquet")
    np.savez_compressed(HERE/"marks.npz", **values)


if __name__ == "__main__":
    extract()
