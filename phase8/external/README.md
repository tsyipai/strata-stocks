# External market observations

[Adjusted ETF prices and SPY volume](prices.csv) · [Corporate actions](checks.csv) · [Paired Cboe closes](vix.csv) · [Source receipts](sources.json) · [Audit results](manifest.json)

## ETF coverage

Each ETF has **5,535 daily closes** from January 2, 2004 through December 31, 2025. The ordered New York trading dates match every US session in that window in [daily.csv](../data/daily.csv). No prices were filled or interpolated. All six funds trade on NYSE Arca in USD. The final field in the price file is SPY daily volume in shares.

| Ticker | Exposure | Distributions | Split ratio, new shares per old share | Largest daily adjustment error in basis points |
|---|---|---:|---:|---:|
| EWJ | Japan | 40 | 0.25 on November 7, 2016 | 0.00997 |
| EWG | Germany | 31 | — | 0.00755 |
| EWU | United Kingdom | 40 | 0.50 on November 7, 2016 | 0.00682 |
| EWC | Canada | 40 | — | 0.00798 |
| EWZ | Brazil | 49 | — | 0.01064 |
| SPY | US large companies | 89 | — | 0.01220 |

Yahoo Finance daily chart requests specified January 1, 2004 inclusive to January 1, 2026 exclusive. The parser checks the symbol, currency, exchange, instrument, timezone and daily frequency. It keeps the adjusted closes at the precision supplied. The checks file contains split-adjusted ordinary closes, distributions per share on their ex-dates and split ratios. Zero in the distribution field and one in the split field denote no action. Yahoo placed a $0.014 EWZ dividend dated December 31, 2003 under the January 2, 2004 timestamp. The parser skips that exact event and rejects other date conflicts.

For each of **33,204 daily return pairs** across the six funds, the verifier compares `adjusted[t] / adjusted[t−1]` with `close[t] / (close[t−1] − dividend[t])`. Both price columns already account for splits. Compute returns directly from the adjusted series. Applying events again would count them twice.

A separate SPY retrieval agrees with [the archived SPY series](../data/spy.csv) across 4,529 closing dates from January 2, 2008 through December 31, 2025. Across 4,528 adjacent returns, the mean absolute difference was 0.00235 basis points and the maximum was 0.01639 on April 17, 2009. The two captures share a vendor. These checks test consistency across fields and retrievals, with no independent second price vendor.

## Volatility coverage

Cboe publishes daily [VIX](https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv) and [VIX3M](https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX3M_History.csv) histories. The paired file starts with the first available VIX3M observation on **September 18, 2009** and ends December 31, 2025. All 4,097 US trading dates in that interval have both closes. All paired VIX closes also match [the archived context panel](../data/context.csv). Only sessions with both observations enter the file. No earlier VIX3M values are estimated. The two indices measure annualized implied volatility in percentage points at approximately 30 days and three months. Their difference measures the slope between these horizons. Neither series represents a futures contract price.

## Scope and provenance

The source receipts record the URLs, retrieval times, byte counts and SHA-256 digests of the vendor responses. Cboe supplies full histories. The parser filters dates before reading closing values. The ETF parser ignores current quote metadata. The most recent retained observation in any series is December 31, 2025.

The December 29, 2026 retrieval captures retrospective data. Vendor revisions or later distributions can rescale historical prices. Use price ratios for comparisons, and allow for a later execution time after the closing observations are available. The archive cannot establish the exact data vintage available in real time. The country funds share global equity exposure and a common US trading calendar. Local exchange closures, currency movements and differences between market prices and net asset values can affect results. Selection of surviving funds introduces potential survivorship bias.

## Offline verification

Run from the directory containing the Phase 8 package.

```sh
.venv/bin/python -B -m phase8.external.source check
.venv/bin/python -B -m unittest phase8.external.test_external
```

The checks need only Python 3.10 or later, timezone data and the bundled files. The verifier checks the receipts, hashes, ordered dates, adjustment equations, SPY return differences and paired volatility observations. It recreates the audit report and compares it byte for byte.

On the original workspace, `.venv/bin/python -B -m phase8.external.source build` checks the eight archived responses in `../scratch/phase8/external`, rebuilds the tables and refuses conflicting files. The raw JSON and Cboe downloads stay outside the portable package. Later requests can yield changed histories. Preserve the current data and treat any update as a separate vintage. Check vendor terms before redistribution.
