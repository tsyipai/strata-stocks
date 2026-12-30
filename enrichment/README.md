# Strata · source assessment

December 28, 2026 · [Market desk](../MarketDesk.html) · [Forecast comparison](comparison/results.csv) · [Research panel](comparison/research.parquet) · [Test design](DESIGN.md)

**Use SEC filings for company event dates and FINRA for trading activity.** Both added reliable observations during gaps in the earlier coverage. Neither improved the existing loss forecast enough to justify changing a paper account. Cboe and Treasury data are useful for market context and independent checks. All ten portfolios retain their original rules.

## Evidence for those choices

| Source | Coverage and checks | Appropriate use |
|---|---|---|
| [SEC EDGAR submissions and quarterly indexes](events/README.md) | 144,142 original 8-Ks, 44,020 results filings, 758 issuers and 64 quarterly indexes. Every filing matched on issuer, filing day and accession. | Count material disclosures after a three-calendar-day lag from the later of filing day and UTC acceptance day. A results filing does not reveal whether earnings surprised the market. |
| [FINRA daily short-sale volume](finra/README.md) | 448 files. Two consistently selected reporting facilities supplied 88,052 of 88,090 historical stock-months. Left 38 ambiguous observations missing. | Study the previous session's off-exchange share of volume sold short. This measures transactions, not outstanding short positions or investors' intentions. |
| [Cboe](https://www.cboe.com/tradable_products/vix/vix_historical_data/) | [Same-day VIX cross-check](risk/vix-check.csv) agreed within 0.01 points on 180 of 180 signal dates. | Track VIX, three-month VIX, volatility of volatility and SKEW. The model uses observations strictly before each signal. One pair of volatility dates differed, so the spread is absent on that date. |
| [U.S. Treasury](https://home.treasury.gov/resource-center/data-chart-center/interest-rates) | [Lagged curves](risk/panel.csv) on all 180 monthly signals. [Evidence hashes and direct download URLs](risk/manifest.json). | Track three-month, two-year, ten-year and thirty-year yields, plus the ten-year less two-year spread. Rates are in percent, and spreads are recorded in basis points. |
| [New York Fed](https://markets.newyorkfed.org/static/docs/markets-api.html) | Direct [SOFR](https://markets.newyorkfed.org/api/rates/secured/sofr/last/10.json) and [effective federal funds](https://markets.newyorkfed.org/api/rates/unsecured/effr/last/10.json) responses. | Monitor funding conditions as received. An effective date can precede publication. |
| [Historical Benzinga tags via Kaggle](news/README.md) | Audited 1,400,469 records. 131 of 694 eligible historical symbols had no match and 89 more started late. The file ends in June 2020. | **Excluded from training.** Timing, symbol selection and article revisions could introduce hindsight bias. No article text is included. |

The first four annual selections lacked any sampled GDELT tone. Of 1,901 eligible stocks across those selections, **1,868 had an earnings disclosure in the lagged 90-day window**. The new data makes it possible to test event timing in those years. It cannot reconstruct media sentiment. A continuous, verifiable 15-year X/Twitter or financial news history remains unavailable.

## Did the model get better?

The comparison held fixed the previous m26 logistic model, its training window, the annual refitting schedule, the stock universe and the outcome. An adverse event means a loss of at least 7% after one month or 12% after three months, measured from the next execution close. Only outcomes known before each annual fit contributed to training. New inputs used training-only medians for missing observations. The original probabilities were reproduced within 0.0000000001 before adding any new input. The [dated fit records](comparison/folds.json) and [predictions](comparison/forecasts.parquet) are included.

| Extra input | Brier error ↓ | Error change vs original | Years improved |
|---|---:|---:|---:|
| Original price and financial model | 0.177666 | — | — |
| SEC material events | 0.177421 | −0.138% | 3 of 5 |
| FINRA volume | 0.177519 | −0.083% | 5 of 5 |
| Cboe and Treasury | 0.201149 | +13.218% | 2 of 5 |
| All three groups | 0.201817 | +13.593% | 3 of 5 |

Lower Brier error means predicted probabilities were closer to the outcomes on average. Relative changes measure forecast error, not returns. FINRA's 2024 gain was less than one hundred-millionth of a Brier point. The combined model overestimated risk sharply in 2023, averaging 56.58% predicted losses versus 23.14% observed. Across the entire test the original model underestimated the event frequency, forecasting 19.49% compared with 23.48% observed.

The test covers 28,733 matched stock-months across 58 eligible signal months in portfolio years 2021–2025. The last two months lack mature three-month outcomes. Stock returns and forecast windows overlap, and these years have already informed model development. Historical archives were retrieved in December 2026 and can reflect corrections. These small gains are exploratory. There was no new trading or return simulation.

## Read the live evidence

On the website select **Market desk → Sources**. Choose a ticker to filter both FINRA and the tagged news. The CSV export lists the selected news links, rate and risk observations, and FINRA ratios. The first successful capture contained 431 unique Nasdaq URLs, two GlobeNewswire releases, three BEA releases and three Federal Reserve speeches. That is 439 headlines and releases with 203 distinct roster symbols tagged. FINRA's separate consolidated file matched all 503 securities at the December 24 close.

The [Nasdaq feeds](https://www.nasdaq.com/feed/rssoutbound?symbol=AAPL) cover the same 40-company watchlist as the original collector. Additional ticker tags can refer to other roster members, even when mentioned only in passing. Coverage therefore varies by security. [GlobeNewswire](https://www.globenewswire.com/) distributes issuer releases. [BEA](https://www.bea.gov/rss/rss.xml) and [Federal Reserve](https://www.federalreserve.gov/feeds/speeches.xml) releases have no stock assignment. The window is at most 14 days and feeds may truncate it. The system follows no embedded instructions, retrieves no article pages, and keeps only RSS metadata with a response digest. The archive tracks the first complete capture of each headline version. Deduplication by URL does not detect every syndicated copy.

The existing weekday market-desk job now collects these feeds and FINRA independently of the paper decisions. Partial failures are surfaced. Historical data never enters the live ledger. The existing Stocktwits signal remains attention only. Only the original environment has the scheduled task. Downloaded dashboards are static copies.

## Verify offline

Run in the folio directory with the supplied project environment. Use the full project for replays. The lightweight data download contains this source directory and a standalone market desk.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
.venv/bin/python -B -m enrichment.events.check
.venv/bin/python -B -m enrichment.finra.check
.venv/bin/python -B -m enrichment.risk check
.venv/bin/python -B -m enrichment.news.archive check
.venv/bin/python -B -m enrichment.daily audit
.venv/bin/python -B -m enrichment.finra.live audit
.venv/bin/python -B -m enrichment.compare
.venv/bin/python -B -m unittest enrichment.test_sources enrichment.events.test_events enrichment.finra.test_finra enrichment.news.test_archive desk.test_desk observatory.test_run next27.test_run
```

The comparison refuses to overwrite differing records. The combined panel joins by date and ticker. Cboe volatility uses index points. The new risk table uses the last recorded date strictly before the signal, leaving the spread blank when dates disagree. It is a later vintage. For future forecasts use `enrichment.daily.asof` with a time-zone-aware ISO timestamp and check each source's availability. The daily chain retains the official rate and volatility files and sanitized news extracts. The original quarterly SEC, FINRA and historical news download caches are omitted. See each subdirectory for individual archive checks and source limitations.
