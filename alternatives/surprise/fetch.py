"""Replay only the pinned sample of Nasdaq calendar days, with integrity checks."""
from datetime import datetime, timezone
from pathlib import Path
from hashlib import sha256
from urllib.request import urlopen, Request
from bisect import bisect_left
import gzip
import json
import time

import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
INPUT = ROOT / "phase2/inputs.parquet"
SEC = ROOT / "enrichment/events/filings.parquet"
EVENTS = ROOT / "enrichment/events/panel.parquet"
CACHE = HERE / ".cache"
MIN_ISSUERS = 30


def eligible():
    e = pd.read_parquet(SEC, columns=["cik", "filed", "available", "earnings", "usable"])
    e = e[e.earnings & e.usable & e.filed.between("2010-09-01", "2025-11-23")]
    m = pd.read_parquet(INPUT, columns=["date", "cik"])
    rosters = {k: set(v.cik) - {0} for k, v in m.groupby("date")}
    dates = sorted(rosters)
    daily = {}
    for d, x in e.groupby("filed"):
        ix = bisect_left(dates, d)
        if not ix:
            continue
        roster = rosters[dates[ix - 1]]
        reports = x[x.cik.isin(roster)].groupby("cik").available.min().sort_values()
        if len(reports) >= MIN_ISSUERS:
            daily[d] = dict(issuers=len(reports), ready=reports.iloc[MIN_ISSUERS - 1])
    return daily


def url(d):
    return "https://api.nasdaq.com/api/calendar/earnings?date=" + d


def day(d, body):
    result = json.loads(body)["data"]
    if datetime.strptime(result["asOf"], "%a, %b %d, %Y").date().isoformat() != d:
        raise ValueError("Wrong date")
    if result["headers"]["epsForecast"] != "Consensus EPS* Forecast":
        raise ValueError("No consensus field")
    return result["rows"] or []


def replay():
    CACHE.mkdir(exist_ok=True)
    for record in pd.read_csv(HERE / "sources.csv").to_dict("records"):
        d = record["date"]
        p = CACHE / (d + ".gz")
        if p.is_file():
            continue
        time.sleep(1)
        start = datetime.now(timezone.utc).isoformat()
        req = Request(url(d), headers={"User-Agent": "Strata historical market research 1.0"})
        with urlopen(req, timeout=20) as r:
            b = r.read(1_000_001)
            end = datetime.now(timezone.utc).isoformat()
            mod = r.headers.get("Last-Modified")
        if sha256(b).hexdigest() != record["sha256"]:
            raise ValueError(f"Source changed on {d}. Preserve the existing evidence.")
        info = dict(date=d, started=start, received=end, url=url(d), modified=mod,
                    bytes=len(b), sha256=sha256(b).hexdigest(), rows=len(day(d, b)))
        p.with_suffix(".json").write_text(json.dumps(info))
        p.write_bytes(gzip.compress(b, mtime=0))


if __name__ == "__main__":
    replay()
