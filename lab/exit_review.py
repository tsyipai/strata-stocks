"""Dated, offline valuation of documented mergers for pre-existing holdings only."""
from pathlib import Path

import numpy as np
import pandas as pd


EXITS = pd.read_csv(Path(__file__).with_name("data") / "exit_terms.csv", keep_default_na=False)


def _validate(terms):
    stock = terms.action.eq("stock")
    if (terms.ticker.duplicated().any()
            or not terms.action.isin(["cash", "stock"]).all()
            or not stock.eq(terms.successor.ne("")).all()
            or not (terms.reference_day < terms.effective).all()
            or not (terms.effective <= terms.filed).all()
            or not (terms.sec_filed <= terms.filed).all()
            or not (terms.effective < terms.stop_before).all()
            or not (terms[["last_raw", "reference_adjusted", "per_share"]] > 0).all().all()
            or not (terms.cash_component >= 0).all()
            or not (terms.loc[~stock, "cash_component"] == 0).all()
            or not (terms.loc[stock, ["unadjusted_close", "successor_adjusted"]] > 0).all().all()
            or not terms.source.str.startswith("https://www.sec.gov/Archives/edgar/data/").all()
            or not terms.sha256.str.fullmatch(r"[a-f0-9]{64}").all()):
        raise ValueError("Invalid exit consideration or chronology")


_validate(EXITS)


def reviewed_exits(market, marks):
    """Return marks for old holders. Keep market untouched for trades and features.

    Exits are bounded by the next observed use of the symbol. Only match a label
    to an event when entry < effective <= end < stop_before. Training labels
    must wait for both end and filed. Missing successor marks stay unknown.
    """
    if (not market.index.equals(marks.index) or not market.columns.equals(marks.columns)
            or not market.index.is_unique or not market.index.is_monotonic_increasing
            or not market.columns.is_unique):
        raise ValueError("Exit mark panel differs from the market panel")
    result = marks.copy()
    for a in EXITS.sort_values("effective", ascending=False).itertuples():
        if a.ticker not in market or a.effective > market.index[-1] or a.stop_before <= market.index[0]:
            continue
        if a.reference_day not in market.index or a.effective not in market.index:
            raise ValueError("Missing exit calendar anchor for " + a.ticker)
        base = market.at[a.reference_day, a.ticker]
        if not np.isclose(base, a.reference_adjusted, rtol=1e-6):
            raise ValueError("Pre-exit price scale changed for " + a.ticker)
        window = (market.index >= a.effective) & (market.index < a.stop_before)
        value = a.per_share
        if a.action == "stock":
            anchor = market.at[a.effective, a.successor]
            if not np.isclose(anchor, a.successor_adjusted, rtol=1e-6):
                raise ValueError("Conversion price scale changed for " + a.ticker)
            relative = result.loc[window, a.successor] / anchor
            value = a.cash_component + a.per_share * a.unadjusted_close * relative
        result.loc[window, a.ticker] = (base / a.last_raw) * value
    return result
