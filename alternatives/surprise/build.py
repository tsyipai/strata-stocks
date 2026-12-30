"""Calculate two earnings surprise proxies using no returns or future universe."""
from hashlib import sha256
import gzip
import json
import re

import duckdb
import numpy as np
import pandas as pd

from .fetch import CACHE, INPUT, SEC, EVENTS, HERE, ROOT, day, url, eligible

KEY = ["date", "ticker"]
FEATURES = ["surprise_sign", "surprise_scaled"]
FIELDS = ["surprise_asof", "surprise_available", "surprise_accession", *FEATURES]
EVENT_KEY = ["ticker", "cik", "surprise_accession"]
ESTIMATES = ROOT / "alternatives/revisions/.cache/eps_estimate.csv"


def money(s):
    if not isinstance(s, str) or not re.fullmatch(r"\$\d+(?:\.\d+)?|\(\$\d+(?:\.\d+)?\)", s):
        return np.nan
    return -float(s[2:-1]) if s.startswith("(") else float(s[1:])


def archive():
    provenance, records = [], []
    for d, plan in sorted(eligible().items()):
        p = CACHE / (d + ".gz")
        info = json.loads(p.with_suffix(".json").read_text())
        b = gzip.decompress(p.read_bytes())
        rows = day(d, b)
        if (info["date"] != d or info["url"] != url(d) or len(b) != info["bytes"]
                or len(rows) != info["rows"] or sha256(b).hexdigest() != info["sha256"]):
            raise ValueError(f"Invalid calendar snapshot for {d}")
        provenance.append(dict(**info, **plan))
        for r in rows:
            records.append(dict(ticker=r["symbol"], surprise_asof=d, ready=plan["ready"],
                                actual=money(r["eps"]), forecast=money(r["epsForecast"]),
                                estimates=r["noOfEsts"], pct=r["surprise"],
                                fiscal=r["fiscalQuarterEnding"]))
    return pd.DataFrame(provenance), pd.DataFrame(records)


def score(x):
    x = x.drop_duplicates(["ticker", "surprise_asof"], keep=False).copy()
    for c in ["pct", "estimates"]:
        x[c] = pd.to_numeric(x[c].replace("N/A", np.nan), errors="coerce")
    x["quarter_end"] = pd.to_datetime(x.fiscal, format="%b/%Y", errors="coerce") + pd.offsets.MonthEnd()
    age = (pd.to_datetime(x.surprise_asof) - x.quarter_end).dt.days
    x = x[age.between(1, 120) & x.estimates.ge(1) & (x.estimates % 1 == 0)
          & x.actual.notna() & x.forecast.notna() & x.forecast.ne(0)].copy()
    delta = x.actual - x.forecast
    expected = 100 * delta / x.forecast.abs()
    valid = (expected - x.pct).abs().le(.011) | (delta.eq(0) & x.pct.isna())
    x["surprise_sign"] = np.sign(delta)
    x["surprise_scaled"] = delta / (x.actual.abs() + x.forecast.abs())
    return x.loc[valid].copy()


def base():
    m = pd.read_parquet(INPUT, columns=[*KEY, "cik", "start_date"])
    m = m[m.date >= "2010-12"].reset_index(drop=True)
    e = pd.read_parquet(EVENTS, columns=[*KEY, "e_available", "e_earnings90",
                                         "e_earnings_accession"])
    pd.testing.assert_frame_equal(m[KEY], e[KEY])
    e = e[e.e_available.eq(1) & e.e_earnings90.gt(0)]
    m["surprise_accession"] = e.e_earnings_accession
    sec = pd.read_parquet(SEC, columns=["cik", "accession", "filed", "accepted", "available",
                                        "earnings", "usable", "match"])
    sec = sec[sec.earnings & sec.usable & sec.match.eq("both")].rename(
        columns={"filed": "surprise_asof", "accession": "surprise_accession"})
    return m.merge(sec, how="left", on=["cik", "surprise_accession"], validate="m:1")


def valid_age(x):
    delayed = x[["available", "ready"]].max(axis=1)
    age = (pd.to_datetime(x.date) - pd.to_datetime(x.available)).dt.days
    return (x.start_date <= x.surprise_asof) & (x.date >= delayed) & age.between(0, 89)


def align(m, scored):
    x = m.merge(scored, on=["ticker", "surprise_asof"], validate="m:1")
    x = x[valid_age(x)].copy()
    x["surprise_available"] = x[["available", "ready"]].max(axis=1)
    panel = m[KEY].merge(x[[*KEY, *FIELDS]], how="left", on=KEY, validate="1:1")
    fields = [*EVENT_KEY, "surprise_asof", "accepted", "surprise_available", "fiscal",
              "actual", "forecast", "estimates", "pct", *FEATURES]
    evidence = x[fields].drop_duplicates().sort_values(["surprise_asof", "ticker"])
    return panel, evidence.reset_index(drop=True)


def digest(p):
    with open(p, "rb") as f:
        h = sha256()
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def vintages(evidence):
    with duckdb.connect(config={"threads": 2}) as db:
        db.register("evidence", evidence)
        return db.execute("""
            WITH history AS (
                SELECT act_symbol AS symbol, date::date AS obs,
                       period_end_date::date AS quarter_end,
                       try_cast(consensus AS DOUBLE) AS prior_estimate
                FROM read_csv(?, all_varchar=true, header=true)
                WHERE period = 'Current Quarter' AND try_cast(count AS INT) >= 1
                QUALIFY count(*) OVER (
                    PARTITION BY act_symbol, date, period_end_date) = 1
            )
            SELECT e.*, h.obs::varchar AS estimate_date, h.prior_estimate
            FROM evidence e JOIN history h
              ON e.ticker=h.symbol
             AND strftime(h.quarter_end, '%b/%Y')=e.fiscal
             AND e.surprise_asof::date - h.obs BETWEEN 3 AND 35
            QUALIFY row_number() OVER (
                PARTITION BY e.ticker,e.cik,e.surprise_accession ORDER BY h.obs DESC) = 1
            ORDER BY e.surprise_asof,e.ticker
        """, [str(ESTIMATES)]).df()


def dated_panel(calendar, evidence):
    matched = evidence[evidence.prior_estimate == evidence.forecast].copy()
    delta = matched.actual - matched.prior_estimate
    matched["surprise_sign"] = np.sign(delta)
    matched["surprise_scaled"] = delta / (matched.actual.abs() + matched.prior_estimate.abs())
    join = ["ticker", "surprise_asof", "surprise_accession"]
    x = calendar[[*KEY, "surprise_asof", "surprise_accession"]].merge(
        matched[[*FIELDS, "ticker", "estimate_date"]], on=join, how="inner", validate="m:1")
    return calendar[KEY].merge(x, on=KEY, how="left", validate="1:1")


def build():
    sources, raw = archive()
    scored = score(raw)
    m = base()
    calendar, ev = align(m, scored)
    prior = vintages(ev)
    evidence = ev.merge(prior[[*EVENT_KEY, "estimate_date", "prior_estimate"]],
                        on=EVENT_KEY, how="left", validate="1:1")
    panel = dated_panel(calendar, evidence)
    if len(panel) != 88090 or evidence.duplicated(EVENT_KEY).any():
        raise ValueError("Invalid cohort")
    sources.to_csv(HERE / "sources.csv", index=False)
    evidence.to_parquet(HERE / "evidence.parquet", index=False)
    calendar.to_parquet(HERE / "calendar.parquet", index=False)
    panel.to_parquet(HERE / "panel.parquet", index=False)
    by_month = panel.groupby("date").surprise_sign.agg(rows="size", covered="count")
    by_month["retrospective"] = calendar.groupby("date").surprise_sign.count()
    by_month.to_csv(HERE / "coverage.csv")
    summary = dict(dates=len(sources), rows=len(raw), after_validation=len(scored),
                   events=len(evidence), with_prior=len(prior),
                   with_agreement=int(prior.prior_estimate.eq(prior.forecast).sum()),
                   months=len(by_month), covered=int(by_month.covered.sum()),
                   securities=panel.dropna().ticker.nunique(),
                   first_date=panel.dropna().date.min(), last_date=panel.dropna().date.max(),
                   eligible=len(panel), calendar_covered=int(by_month.retrospective.sum()),
                   annual_covered=int(by_month.loc[
                       by_month.index.str[5:7] == "12", "covered"].sum()))
    print(summary)
    paths = [INPUT, SEC, EVENTS, ESTIMATES, *(HERE / n for n in [
        "fetch.py", "build.py", "sources.csv", "evidence.parquet",
        "panel.parquet", "calendar.parquet", "coverage.csv"])]
    manifest = dict(summary=summary, sha256={str(p.relative_to(ROOT)): digest(p) for p in paths})
    (HERE / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    build()
