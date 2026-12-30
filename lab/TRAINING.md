# Strata · How much of the backtest can we trust?

**The accounting checks out. The training sample still underrepresents companies that disappear, and the revised model has not shown a reliable advantage.** Annual retraining turned a simulated $10,000 into $13,222.67 in the five complete years through December 2025. SPY finished at $19,538.80. All five individual years favored SPY.

Open **Training** in Strata.html or visit `/#training`. Use **Run simulation** to change the years, starting value and cost per dollar traded. Select a model to inspect the annual list and export picks. The earlier **Model lab** preserves the original study for comparison.

## Comparing like with like

| 2021–2025, starting at the December 31, 2020 close | Total return | Max drawdown | Ending value |
|---|---:|---:|---:|
| Annual retraining, reviewed data | +32.23% | −34.17% | $13,222.67 |
| One fit, reviewed data | +31.34% | −30.64% | $13,134.25 |
| Earlier ensemble orders with reviewed proceeds | +38.88% | −26.17% | $13,888.17 |
| Earlier ensemble as originally reported | +38.79% | −26.17% | $13,879.25 |
| Prior year's ten Dow leaders | +74.11% | −21.69% | $17,410.95 |
| SPY | +95.39% | −24.50% | $19,538.80 |
| QQQ | +101.77% | −35.12% | $20,176.89 |

The difference between the first two rows isolates annual refitting with the same reviewed data and fixed settings. The difference between the next two isolates changes to market history, consideration and trading fees on unchanged orders. Comparing the original ensemble to the new annual model mixes data changes, different training labels and refitting.

| Year | Annual refit | SPY | Picks beating SPY before costs | Training rows | Latest training outcome |
|---|---:|---:|---:|---:|---|
| 2021 | +23.25% | +28.73% | 5 of 12 | 51,211 | Nov 30, 2020 |
| 2022 | −24.40% | −18.18% | 3 of 12 | 56,992 | Nov 30, 2021 |
| 2023 | +13.66% | +26.18% | 2 of 12 | 62,850 | Nov 30, 2022 |
| 2024 | +15.92% | +24.89% | 3 of 12 | 68,697 | Nov 29, 2023 |
| 2025 | +7.71% | +17.72% | 1 of 12 | 74,614 | Nov 29, 2024 |
| 2026 through Dec 24 | +10.58% | +9.76% | 6 of 12 | 80,486 | Nov 28, 2025 |

The 2026 row is partial. For the latest trailing five years, the December 23, 2021 to December 24, 2026 return was **18.32%** versus **68.13%** for SPY. The start is the last trading day on or before the five-year anniversary. Shorter simulations rebase an existing account and keep its actual turnover.

Only **14 of 60** stock-year selections beat SPY across the five full years. The mean annual Spearman correlation of predicted and realized stock ranks was **−0.022**, using 2,452 observed returns out of 2,478 scored examples. This gives little evidence that higher ranks identified better returns. Individual holdings and monthly samples overlap. Five annual decisions cannot support a precise forecast of long-term performance.

## How training works

1. Reconstruct each monthly S&P 500 roster, including former members. Require 253 consecutive adjusted closes up to the penultimate trading session. Apply a separate reviewed price layer. Compute 105 inputs from trends, volatility, lagged SEC statements, approximate valuations, sampled GDELT coverage and tone, market indicators and vintage macroeconomic data. A stock with no news stays eligible. Recent FinBERT scores and X posts never enter this study.
2. A training outcome begins at the next close and ends at the closing session of the same month one year later. This matches the simulation's December-to-December horizon. The original study ended labels one session earlier. Outcomes with unresolved prices remain unknown. Merger proceeds affect outcomes and accounts only. Each monthly rank waits until all included results and relevant filings are available.
3. Fit five supervised regressors to within-month return ranks, using only completed labels strictly before the annual signal. The first signal is December 30, 2020. Refit ridge, XGBoost, LightGBM, random forest and a neural network on an expanding history each December. Combine their predicted ranks with the [existing pre-2021 settings and weights](walk_protocol.json). The settings were inherited from the original data and validation process. There was no new performance-based model search. The fixed control uses only the first set of fitted models.
4. Select twelve equal positions, with up to two per approximate sector and one per mapped issuer. The hard ceiling is twenty. Simulate execution at the next close. Sector labels can reflect later classifications and are used for selection limits. Treat these as historical approximations. Orders never consult later index departures, the presence of future quotes or realized returns.
5. The test years were known during development. Later annual fits can learn from earlier evaluation years after the complete 12-month outcome is available. This is a simulation of a retraining policy. It is exploratory and does not establish live performance. The separate precommitted 2027 paper model was left unchanged.

## Sources of uncertainty

**Delistings and incomplete history.** Before the first fit, 52,400 price-eligible monthly examples had reached their target horizon. There were 51,211 usable outcomes. Among the remaining 1,189, there were 1,000 unknown exits, 187 incomplete paths and 2 missing entries. Stocks whose then-current index membership ended by the target date had 742 missing outcomes out of 2,065 (35.93%). Stocks that stayed had 447 out of 50,335 (0.89%). Index departure includes changes of ticker and acquisitions. This grouping is calculated afterwards for diagnosis only. Unknown exits cannot all be assumed to be losses.

A separate, annual LightGBM test earned **54.54%** using known outcomes. Ranking every unknown outcome last during fitting changed the gain to **27.69%**. Ranking all of them first gave **28.97%**. In 2021 those extreme fits retained six and four of the original twelve names respectively. These are stress scenarios, not plausible fills or statistical confidence limits. The main ensemble uses neither extreme.

**Data review.** The [price edit ledger](data/price_edits.parquet) verifies each original value before applying changes. Repairs include the Gannett/TEGNA link and twelve historical price gaps. Uncertain histories and disputed spin-off dates are excluded. The [price review](PRICE_REVIEW.md) explains the scope and data sources. Across the five December decisions, 2,478 of 2,519 membership observations had usable prices. Of the eligible observations 2,470 had a lagged filing and 1,472 a current monthly news match. Missing individual fields are more common. The [financial statement archive](FUNDAMENTALS.md) uses a two-calendar-day lag and as-filed amendments. Public float is a stale valuation proxy. [GDELT](NEWS.md) samples one available day per month since February 2014. It cannot supply complete historical social sentiment or distinguish every platform mention. Corrections made by data vendors after the fact remain possible.

**Accounting.** An [independent dollar ledger](LEDGER.md) matched all 18,036 earlier daily balances within CSV rounding. The reviewed annual portfolio also matches an independent return-based replay to less than a millionth of a dollar. None of its 60 selections in the test relied on a missing quote. The annual account paid $78.66 in modeled fees. The cumulative gain was 33.18% at zero cost, 32.23% at 10 basis points, 30.81% at 25 and 28.48% at 50. Trading costs apply on both sides to actual traded value, with no final liquidation. SPY, QQQ and individual stock comparisons exclude costs. Taxes, bid-ask variation, market impact, settlement delays and execution uncertainty remain outside the model.

**Eight acquisitions.** [SEC 8-K links, effective dates, reference prices and document hashes](data/acquisitions.csv) document seven cash deals and IHS Markit's conversion into 0.2838 SPGI shares. A completed cash deal earns no subsequent interest and incurs no artificial sale fee. Stock deals continue at the successor's adjusted returns. The conversion uses the contemporaneous $375.70 SPGI close from [Larxel version 315](https://www.kaggle.com/datasets/andrewmvd/sp-500-stocks/versions/315), rather than a later rescaled price. Additional [Cerner and Citrix quotes](data/acquisition_prices.csv) use versions [157](https://www.kaggle.com/datasets/andrewmvd/sp-500-stocks/versions/157) and [240](https://www.kaggle.com/datasets/andrewmvd/sp-500-stocks/versions/240) with a common February 25, 2022 price anchor. Two missing Cerner sessions before settlement retain the last price in the earlier momentum portfolio. The end consideration is known, but intraperiod drawdown and any unrecorded distributions remain approximate. The eight identified transactions do not resolve all earlier delistings.

## Reproduce and inspect

From the project root with the [lab dependencies](requirements.txt) installed, use the commands below. The standard rebuild is offline. The original DuckDB panel is needed for the wider test suite.

```sh
python -m lab.features
python -m lab.ledger
python -m lab.walk
python -m lab.quality
python -m lab.performance
python bundle.py
python -m unittest discover -s tests -v
```

Training writes new reviewed artifacts under **lab/results/walk**. Run in a working copy to preserve the supplied models. To just replay the bundled reviewed fits, run only `python -m lab.performance` and `python bundle.py`. The [manifest](results/walk/manifest.json) records input file hashes, dates, annual orders and model digests. Only load trusted joblib files.

- [Training timeline](results/walk/training.csv), [eligible and missing rows by month](results/walk/coverage.csv), [membership attrition and sensitivity](results/walk/quality.csv) and [forecast rank correlations](results/walk/predictive.csv)
- [All scored candidates](results/walk/forecasts.csv), [all picks](results/walk/picks.csv), [hit rates](results/walk/hit_rates.csv), [trades and fees](results/walk/ledger.csv) and [daily balances](results/walk/daily.csv)
- [Full test](results/walk/test.csv), [trailing five years](results/walk/trailing.csv), [year-by-year figures](results/walk/yearly.csv), [cost scenarios](results/walk/costs.csv) and [unchanged-order comparison](results/walk/unchanged_orders.csv)

The largest remaining data improvement would be a security-level archive with permanent issuer and share-class identifiers, dated corporate actions, delisting returns and point-in-time sector history. Collecting dated snapshots going forward and evaluating pre-recorded predictions on unseen years is essential before relying on this model.
