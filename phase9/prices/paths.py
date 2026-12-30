"""Offline gross holding returns. No information from this module enters signals."""
from functools import lru_cache

import numpy as np
import pandas as pd

from .signals import HERE, YEARS, save


FAILURES = {"SIVB":"2023-03-10", "SBNY":"2023-03-13", "FRC":"2023-05-01"}


@lru_cache(16)
def _year(year):
    if year not in YEARS:
        raise ValueError("Holding year must be in 2010–25")
    events = pd.read_parquet(HERE/"events.parquet")
    meta = events[events.year==year].copy().set_index("ticker")
    with np.load(HERE/"marks.npz", allow_pickle=False) as archive:
        dates = pd.Index(archive[str(year)+"_dates"],name="date")
        marks = pd.DataFrame(archive[str(year)],index=dates,columns=meta.index)
    if not (meta.index.is_unique and dates.is_unique and dates.is_monotonic_increasing
            and dates[0]==meta.entry.unique().item() and dates[-1]==meta.end.unique().item()
            and marks.iloc[0].notna().equals(meta.entry_ok) and (dates[1:].str[:4]==str(year)).all()):
        raise ValueError("Inconsistent metadata")
    if np.isinf(marks.to_numpy()).any() or (marks.to_numpy()<=0).any():
        raise ValueError("Invalid economic mark")

    missing = marks.iloc[1:].isna()
    meta["missing"] = missing.sum()
    meta["first_missing"] = missing.idxmax().where(missing.any(),"")
    meta["last_mark"] = marks.notna().iloc[::-1].idxmax().where(meta.entry_ok,"")
    stale = marks.iloc[-1].isna() & meta.entry_ok
    meta["unresolved"] = ~meta.entry_ok | stale | meta.status.isin(["TT continuation proxy","spin price only"])
    meta.loc[stale,"status"] += " / last mark carried"
    live = marks.ffill()
    live.loc[:,~meta.entry_ok] = 1.
    for t,day in FAILURES.items():
        if year==2023:
            if not (stale[t] and day in dates):
                raise ValueError("Review bank failure")
            live.loc[day:,t] = 0.
            meta.loc[t,["effective","successor","status"]] = [day,"","failure, zero recovery assumed"]
    growth = live.iloc[-1]/live.iloc[0]
    meta["net"] = growth-1
    meta.loc[meta.successor=="","cash_ratio"] = growth
    meta["stress"] = meta.net.mask(meta.unresolved & meta.entry_ok, -1.)
    if not (meta.cash_ratio.ge(0) & meta.cash_ratio.le(growth+1e-12)).all():
        raise ValueError("Inconsistent cash value")
    # A written-off unit never revives. Subsequent returns on zero are represented by zero.
    returns = live.pct_change(fill_method=None).iloc[1:].fillna(0.)
    if not np.allclose((1+returns).prod(),growth,rtol=1e-12,atol=1e-12):
        raise ValueError("Path fails endpoint reconciliation")
    return returns,missing,meta


def load_year(year, stress=False):
    """Return daily simple returns and missing flags indexed by ISO date, columns ticker.

    Dates exclude the purchase close. The downside case writes off every unresolved
    invested position at the final close. An unfilled order always remains cash.
    """
    r, missing, meta = _year(year)
    out = r.copy()
    if stress:
        out.loc[out.index[-1],meta.unresolved & meta.entry_ok & meta.net.gt(-1)] = -1.
    return out,missing.copy()


def outcomes():
    return pd.concat([_year(y)[2].reset_index() for y in YEARS], ignore_index=True)


if __name__ == "__main__":
    result = outcomes()
    save(result, "outcomes.parquet")
    result[(result.missing>0) | result.effective.ne("")].to_csv(HERE/"exceptions.csv",index=False)
    print(result.groupby("year").agg(names=("ticker","size"), fills=("entry_ok","sum"),
                        missing=("missing","sum"), unresolved=("unresolved","sum")))
