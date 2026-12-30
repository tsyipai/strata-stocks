# Stock options activity

This research panel tests whether a stock's options trading intensity adds information to the existing stock model. Cboe offers a [free historical archive](https://www.cboe.com/us/options/market_statistics/historical_data/) with per-underlying activity over the full test window. The annual [2010 example](https://www.cboe.com/us/options/market_statistics/historical_data/download/all_symbols/?reportType=volume&month=&year=2010&volumeType=sum&volumeAggType=monthly&exchanges=CBOE) illustrates the monthly export. The exact request, capture time, server date, byte count and SHA-256 for each file appear in `sources.csv`.

## Coverage

The 2010–25 reconstruction provides the activity level for **86,711 of 88,090** stock decisions (98.43%) and the change for **84,631** (96.07%). Among rows missing a level, 782 had no usable match, 578 had insufficient historical membership and 19 crossed a security transition. Decision dates follow the final session of the measurement month by **25 to 32 calendar days**. These counts describe data availability before any held-out outcome filters.

## What the measures mean

Use only these two columns as features, keyed by the original `date,ticker` in `phase2/inputs.parquet`.

* `options_log_adv` is ln(1 + contracts / trading sessions) for the previous calendar month. Higher values indicate heavier trading, which can also reflect company size and liquidity.
* `options_surge` subtracts the mean of the **preceding** six monthly log values from that level. Positive values indicate an increase versus the stock's own recent history. Missing any one of those six values leaves the change unknown.

For instance, the December 2010 decision uses November 2010 activity and a May through October baseline. No December observations enter either measure. The `options_asof` metadata field identifies the final SPY session of the target month, even if a ticker was unmatched. It is a measurement cutoff. `options_status`, `options_volume` and `options_sessions` explain coverage and allow the level to be reproduced.

Cboe's CBOE exchange is a single venue. Figures count contracts across all reported options classes for each stock underlying (product code S), excluding index products (I). Historical share of trading routed to this venue, adjusted contracts, splits and changes to listings can all affect the numbers. These data do not identify trade direction, open interest, trader type or put/call mix. The [OCC volume query](https://www.theocc.com/market-data/market-data-reports/volume-and-open-interest/volume-query) supports put/call queries but enforces a two-year lookback. Its [configuration](https://www.theocc.com/OCC/api/configs/volumeQueryConfigs/volumeQuery.json) and a rejected 2015 query confirmed this limit. Cboe's older [equity put/call file](https://cdn.cboe.com/resources/options/volume_and_call_put_ratios/equitypc.csv) is aggregated across securities and ends in 2019.

## Timing and identity

* The panel preserves all 88,090 stock observations across the existing 180 monthly decisions from December 2010 through November 2025. The lag is at least 20 calendar days.
* Records use the Cboe underlying ticker, with BRKB and BFB mapped to BRK.B and BF.B. The stock must have entered the historical universe by the first session of each measurement month. The dated issuer and share class must cover the full month and match the decision security. No backfill across missing symbols or unobserved months is allowed.
* Unknown and nonpositive activity remain null. Missing observations can reflect listing history, ticker differences or lack of trading. Do not equate absence with zero.
* These are retrospective exchange reports downloaded in 2026. The archive cannot establish when every historical total was published or whether corrections were made later. The lag limits look-ahead risk but does not establish original publication vintages. Ticker matching also depends on the local dated security history. Use the findings for research only. Nothing in this folder changes a paper portfolio.

## Reproduction

From `folio` with the project environment active, run these commands.

```sh
python -B -m unittest alternatives.options.test_options
python -B -m alternatives.options.fetch
python -B -m alternatives.options.build
python -B -m alternatives.options.check --archives
```

`fetch` reuses verified local archives in `.cache` and pauses on rate limits. `build` checks the exchange, schema, dates and duplicates, then reconciles selected monthly exports with separate daily files for every underlying. It writes the compact source ledger in `volumes.parquet`, the aligned `panel.parquet`, `coverage.csv`, `sources.csv` and `manifest.json` with hashes. These are immutable snapshots. Preserve the original files if a later download differs.

For offline verification without the full cache, run `python -B -m alternatives.options.check`. This verifies the input and output hashes and independently recalculates both measures for every decision using the compact ledger and issuer history. The `--archives` option also requires the original responses and reproduces the full build.
