# Five defensive ETF histories

The [loader](../defensive.py) returns one adjusted-close series per fund on every market session from January 4, 2010 through December 31, 2025. The 4,024 dates exactly match the study's equity calendar. All 20,120 records have positive split-adjusted prices, vendor-adjusted closes and trading volume. No quote was interpolated, carried, backfilled or substituted.

| Ticker | Exposure | Cash distributions recorded |
|---|---|---:|
| BIL | One- to three-month US Treasury bills | 89 |
| SHY | One- to three-year US Treasury bonds | 191 |
| IEF | Seven- to ten-year US Treasury bonds | 192 |
| TLT | US Treasury bonds with maturities over 20 years | 191 |
| GLD | Gold | 0 |

USMV’s first observation is October 20, 2011. No fund or synthetic proxy stands in for its earlier returns. The selected instruments all existed at the start of the study, and are surviving funds identified retrospectively. Their returns do not represent every fund an investor could have selected in 2010. BIL has trading costs and modest price risk. Idle cash remains a separate investment assumption.

## Price construction and timing

The [primary observations](observations.csv.gz) come from Yahoo Finance daily chart files. The [manifest](manifest.json) identifies exact URLs, capture date and raw response digests. Only dates inside the evaluation history enter the archive. Yahoo nominal closes already reflect split adjustments, including BIL’s one-for-two reverse split on November 30, 2017.

The first reported close anchors the price scale. On each later day, the loader multiplies yesterday's adjusted level by today's close divided by yesterday's close less today's ex-date distribution. All amounts use the same split-adjusted units. This reproduces the vendor’s dividend adjustment in chronological order. Use ratios for returns, relative strength, trend and account valuation. The constructed levels do not represent historical cash fill prices or literal share counts. Do not add another dividend or split credit.

No subsequent distribution or vendor adjustment factor enters a signal. At all 16 calendar year-ends, restricting the inputs to the historical prefix produced exactly the same adjusted levels through that date. Neither source is a contemporaneously recorded archive of all historical revisions. Later adjustments to nominal prices, split factors, trading volume and event fields remain possible. Only ex-date observations are used. A distribution date does not identify an earlier announcement or the bank settlement date.

## Independent checks

Run `python -B -m phase3.etf.check` from the project root to audit the bundled extracts. The [verification results](checks.csv) show maximum daily reconstruction discrepancies below 0.019 basis points against the primary source's reported adjusted returns. As a separate sensitivity check, crediting cash and reinvesting at the ex-day close changed compounded levels by less than 0.38 basis points across the full period. The checker also compares GLD and TLT returns with the earlier study’s archived prices.

[Stock Analysis](comparison.json) provided a [second series](comparison.csv.gz) for all five ETFs from December 27, 2021 through December 31, 2025, totaling 1,008 observations per fund. Nominal price differences were at most 0.51 US cents. The largest daily adjusted-return discrepancy was 2.41 basis points for BIL on March 1, 2022, when Yahoo records a $0.022 distribution. At the end of the overlap BIL’s second series was 2.31 basis points lower on a common starting value. The remaining four cumulative gaps were each under 0.61 basis points in absolute value. Neither source can settle this difference by itself, and both providers may share underlying feeds. The second series never enters the simulation.

The extraction helpers accept exact copies of the archived responses, stored outside the study as `TICKER.json` for the primary source and `TICKER-sa.json` for the comparison. Run `python -B -m phase3.etf.extract /path/to/snapshots` and `python -B -m phase3.etf.check /path/to/snapshots` to compare the supplied raw bytes and resulting extracts to their manifests. The six primary files include USMV for the availability check. Source URLs are rolling windows and may change. Offline verification of the supplied observations and their historical adjustments requires no fresh downloads.

