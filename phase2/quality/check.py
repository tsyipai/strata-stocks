"""Reconcile every unresolved 2011–25 legacy frequency holding. No strategy refit."""

import numpy as np
import pandas as pd

from frequency.market import Market
from .overlay import HERE, TICKERS, apply


def check():
    market = Market()
    base = market.marks.copy()
    prices = market.px.copy()
    directory = HERE.parents[1] / "frequency" / "results"
    keys = ["window", "rule", "mode", "freq", "entry"]
    df = pd.read_csv(directory / "positions.csv").query("window == '2011-25' and unresolved")
    ledger = pd.read_csv(directory / "ledger.csv")
    joined = df.merge(ledger[keys + ["end"]], on=keys, how="left", validate="m:1")
    def read_value(row):
        return market.value(row.ticker, row.security, row.entry, row.end)
    before = [read_value(row) for row in joined.itertuples()]
    assert all(x.unresolved for x in before)
    assert np.allclose([x.curve[-1] - 1 for x in before], joined.gross)
    assert apply(market) is market
    results = [read_value(row) for row in joined.itertuples()]
    joined["repaired"] = [not x.unresolved for x in results]
    joined["revised_gross"] = [x.curve[-1] - 1 for x in results]
    joined["revised_missing"] = [x.missing for x in results]
    joined["revised_status"] = [x.status for x in results]
    assert joined.repaired.equals(joined.ticker.isin(["FTR", "SWN", "HES", "SE"]))
    assert joined.loc[joined.repaired, "revised_missing"].eq(0).all()
    assert np.allclose(joined.loc[~joined.repaired, "gross"], joined.loc[~joined.repaired, "revised_gross"])
    assert market.marks.where(base.notna()).equals(base)
    assert (market.marks.notna() & base.isna()).sum().sum() == len(pd.read_csv(HERE / "daily.csv")) - 8
    assert market.value("SE", "test", "2017-02-24", "2017-02-27").successor == "external:NYSE:ENB"
    restored = market.marks.copy()
    apply(market)
    assert market.marks.equals(restored) and market.px.equals(prices)
    evidence = pd.read_csv(HERE.parents[1] / "recovery" / "evidence.csv").set_index("ticker")
    for t in TICKERS:
        p = market.value(t, "test", "2022-12-30", "2023-12-29")
        assert np.isclose(p.curve[-1], evidence.at[t, "end_value"] / evidence.at[t, "entry_value"])
        assert market.value(t, "test", "2023-01-03", "2023-03-31").curve is None
        assert pd.isna(market.marks.at["2024-01-02", t])
    columns = ["ticker", "entry", "end", "gross", "revised_gross", "missing", "revised_missing",
               "repaired", "revised_status"]
    report = joined.groupby(columns, dropna=False).size().rename("exposures").reset_index()
    print(report.groupby("repaired").exposures.sum())
    print("Extra daily marks", market.marks.count().sum() - base.count().sum())
    return report


if __name__ == "__main__":
    check().to_csv(HERE / "impact.csv", index=False, float_format="%.10g")
