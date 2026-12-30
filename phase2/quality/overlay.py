"""Economic marks for already selected holdings. Never change the entry panel."""
import hashlib
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

HERE = Path(__file__).parent
DIGEST = "0159518305ee0e5495a3a1d94beae88423ea8483c7eadcf6e3e4bf285f3f8079"
TICKERS = ("AVB", "HES", "MRO", "PXD", "TECH", "WRK")


def apply(market):
    """Attach date-bounded valuation paths only. Returns the same Market."""
    path = HERE / "daily.csv"
    if hashlib.sha256(path.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("Review changed daily quote inputs before re-running")
    data = pd.read_csv(path, float_precision="round_trip")
    numbers = data[["adjusted", "close", "volume"]].to_numpy()
    if not np.isfinite(numbers).all() or not (numbers > 0).all():
        raise ValueError("Invalid or untraded quotes")
    if market.marks is market.px:
        raise ValueError("A separate economic mark panel is required")
    updates = {}
    for symbol in (*TICKERS, "ENB", "FTR", "SWN"):
        quotes = data[data.ticker == symbol].set_index("date")
        se = symbol == "ENB"
        ticker = "SE" if se else symbol
        first, end = ("2017-02-27", "2017-12-29") if se else ("2022-12-30", "2023-12-29")
        if ticker in ("SWN", "FTR"):
            first, end = "2017-04-25", "2017-12-29"
        if not quotes.index.equals(market.px.loc[first:end].index):
            raise ValueError(f"Missing or duplicate quote sessions for {symbol}")
        if se:
            # SE's final WIKI adjusted and nominal closes were both $40.68.
            if not np.isclose(market.px.at["2017-02-24", "SE"], 40.68):
                raise ValueError("Check Spectra's final pre-merger scale")
            anchor = 0.984 * quotes.close.iloc[0]
        else:
            anchor = market.px.at[first, ticker]
            if not (np.isfinite(anchor) and anchor > 0):
                raise ValueError(f"Unavailable prior mark for {ticker}")
        values = anchor * (quotes.adjusted / quotes.adjusted.iloc[0])
        if not se:
            values = values.iloc[1:]
        old = market.marks.loc[values.index, ticker]
        if (market.px.loc[values.index, ticker].notna().any() or
                not (old.isna() | (old == values)).all()):
            raise ValueError(f"Existing quote conflict for {ticker}")
        updates[ticker] = values
    event = SimpleNamespace(ticker="SE", effective="2017-02-27", filed="2017-02-27",
                            action="stock", successor="ENB", cash_component=0.,
                            stop_before="2018-01-01")
    if market.deals["SE"] and market.deals["SE"] != [event]:
        raise ValueError("Conflicting Spectra event")
    market.marks = market.marks.copy()
    for ticker, values in updates.items():
        market.marks.loc[values.index, ticker] = values
    market.keys[event.effective, event.successor] = "external:NYSE:ENB"
    market.deals["SE"] = [event]
    market.value.cache_clear()
    return market
