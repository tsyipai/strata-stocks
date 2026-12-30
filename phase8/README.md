# Strata Phase 8 • Which selling rules survived validation?

[Interactive report](Results.html) · [All 200 experiments](Trials.csv) · [Protocol](DESIGN.md) · [Selections](results/locked.json) · [Decision table](results/assessment.csv)

**Keep the existing benchmarks.** None of the eight preselected finalists passed the economic and statistical requirements. The original monthly 139 remains a useful US reference. Staged 139 remains a useful reference on the calendar-aligned historical stock basket and in the five country tests. This is historical research. All ten 2027 paper portfolios and their schedules are unchanged.

## The main findings

The grid comprises 50 recovery signals and profiles, 40 gradual allocation rules, 40 individual stock exits and 40 machine learning strategies. Six preselected market policies then ran on each of five country funds, giving another 30 experimental comparisons. The controls and cost checks are additional to this count. Variants share signals. The 130 market rules produced 121 distinct US return paths during 2011–25, five of which also matched a monthly control. See [duplicate paths](results/equivalences.csv). Counting each ID does not create an independent observation.

### Recovery, gradual sizing and ML

[Final assessment](results/scores.csv) uses the full 2011–25 window for these families. Annualized growth and maximum daily drawdown include costs. J uses the January-aligned basket described below. The first and second choices in each family were fixed with pre-2011 US returns.

| Rule | Description | US growth | US drawdown | J growth | J drawdown |
|---|---|---:|---:|---:|---:|
| Full | Unscaled | 13.93% | −34.20% | 14.85% | −29.71% |
| 139 | Monthly, 20% floor | 14.31% | −20.31% | 14.70% | −23.80% |
| 140 | Monthly, 60% floor | 14.19% | −25.58% | 14.85% | −24.94% |
| 139S | Staged 139 | 14.05% | −20.31% | 14.96% | −23.80% |
| 140S | Staged 140 | 14.02% | −25.58% | 14.93% | −26.54% |
| R032 | Treasury spread with 140 | 13.92% | −27.00% | 14.62% | −31.71% |
| R034 | Treasury spread with staged 140 | 14.05% | −26.29% | 14.89% | −30.64% |
| G025 | Sell 40%, restore 25% of the cut | 13.55% | −30.75% | 14.42% | −31.11% |
| G027 | Sell 40%, restore 75% of the cut | 13.64% | −30.75% | 14.59% | −30.06% |
| M012 | Boosting with 140 | 13.47% | −25.58% | 14.33% | −27.10% |
| M009 | Forest with staged 140 | 13.68% | −25.58% | 14.67% | −28.01% |

R034 is worth understanding because it beat the unscaled US market on growth and drawdown. Its annual growth was almost identical to staged 139 despite a 5.99 percentage point deeper drawdown. Its J drawdown exceeded even unscaled J. During [2020 and 2022](results/crises.csv) the same US rule gained 28.51% and lost 20.72% respectively. Staged 139 gained 20.70% and lost 7.85%. The faster rule captured 14.37% versus 4.22% in the first 21 sessions after the 2020 market low. That benefit did not generalize to the prolonged decline.

All 40 gradual rules trailed full US exposure on growth during 2011–25. Of the 130 market policies, 37 beat full US growth and none beat 139. The best numerical tie, M001, reproduced 139's daily returns. During 2021–25, 139 grew at 16.50%, lost at most 19.52% and had an excess Sharpe of 0.927 on the US series. M001 and M016 matched it in those five years. These shorter-period outcomes overlap the assessment history.

[ML evidence](ml/README.md) covers 276 annual fits, 92 ensemble records and eight probability series using prices alone or prices with lagged industries. The forecast target is a positive 42-session return without a loss reaching 8% from entry. All eight had higher squared probability error than the training-frequency forecast over 773 eligible weeks. Even the best model increased error by 2.54%. These are overlapping observations. Forecast quality over all weeks is distinct from profitability on re-entry dates.

### Individual stock exits

The stock tests used 2011–15 development, 2016–20 selection and 2021–25 evaluation. The last five years use the same dated monthly roster for all comparisons. Annual buying was moved to the first January close for every tested stock rule and the control, with the outgoing basket sold at the last December close. This avoids counting two annual lists as purchases in one year. The first session of January is flat except for liquidation charges. No year had more than 13 eligible symbols, including aliases and successors. No replacement purchases are added.

| 2021–25 on aligned J | Growth | Drawdown | Sharpe |
|---|---:|---:|---:|
| No additional exits | 21.02% | −29.56% | 0.785 |
| Staged 139 | 21.33% | −23.80% | 0.866 |
| S036, volatility and loss, daily half sale | 18.91% | −30.93% | 0.735 |
| S023, 15% drawdown, weekly half sale | 17.66% | −27.58% | 0.786 |
| S032, highest growth after reviewing results | 20.41% | −27.27% | 0.829 |

All 40 grew more slowly than the aligned basket. Twenty-six reduced its drawdown. Across matched settings half sales averaged 18.38% growth versus 15.61% for full sales. S001 achieved the smallest drawdown of 21.44% but grew only 12.75%. None reached the 20% drawdown target. Full account histories and fees are in [the stock ledger](results/stock-trades.csv).

### Five country checks

Six policies transferred unchanged to Japan, Germany, the UK, Canada and Brazil. The ETF histories were excluded from selection. Every control uses the same US signals and that country's USD returns. Across [30 comparisons](Trials.csv), 23 improved growth, 22 reduced drawdown and 18 did both versus the corresponding unscaled ETF. **Zero beat staged 139 on growth.** US conditions are correlated with foreign markets. All five funds were chosen from survivors and share a price vendor. This is a historical transfer test with limited statistical independence.

## What changed in the data

* The [input register](inputs.json) pins the study design and all base data. [Quality results](results/quality.json) cover 11,595 US test sessions, 3,772 paired J and SPY observations and 9,504 industry-months. The daily market adds French Mkt−RF and RF. The 12 industries are value weighted. French daily compounds and separately published monthly series differ by more than 20 bp in 43 industry-months. Maximum discrepancy was 314.91 bp. We use daily values consistently. Industry breadth here counts rising industry portfolios, with a 21-session lag. It is not a stock-level advance/decline line.
* [External audit](external/README.md) covers 5,535 sessions for each of six adjusted ETF prices. Corporate actions reconcile to within 0.013 bp per return. Compared with prior SPY retrieval, the maximum daily difference was 0.0164 bp. This checks two captures from the same vendor. There were 4,097 paired Cboe VIX and VIX3M observations beginning September 2009. SPY volume identifies up-day participation only. It cannot distinguish institutions. The Baa–Aaa proxy is investment-grade credit. See [market](data/market.json), [industry](data/industry-source.json) and [rates](data/sources.json) receipts.
* [Stock replay](stocks/README.md) uses 1,897 monthly holding records. The raw panel lacked 203 marks, reconciled from archived corporate actions, settlement records and supplemental quotes. Unmodified historical J matched 3,772 prior daily returns within 5 × 10⁻¹⁵. It earned 14.95% a year versus 14.85% after the January alignment. Both its internal fees and the separate exposure adjustment are included when applicable. Applying three corrected ARNC valuation marks to exit signals in a separate [sensitivity run](results/price-sensitivity.json) left both selections and all stock returns unchanged within numerical tolerance. The underlying roster was previously researched, so replay establishes accounting consistency only.
* The audit identified floating-point errors around exact credit-spread ties. Subtracting integer basis points prevents an unchanged spread from triggering recovery. A separate correction includes numerical ties in the adjusted p-value tail. The rerun produced the same eight selections and a byte-identical primary trial table. All [control paths](results/controls.json) match the archived Phase 7 daily series. Control replication precedes scoring.

## How to evaluate the evidence

For market rules the US development period is 1980–99, validation 2000–10 and assessment 2011–25. The full 1980–2025 view includes selection. For stock exits the last five years are primary. Comparison windows use returns from continuous histories for S and the recent five-year views. The market simulation resets to $10,000 at each primary window with carried targets. A supplemental five-year chart rebases the existing daily path. The 30 country cells have explicit mappings in [the registry](results/registry.json). See the [decision protocol](DESIGN.md) and [selection hashes](results/locked.json).

Annualized growth is geometric. Loss columns are positive magnitudes in CSVs. Sharpe uses daily returns less bill accruals, sample standard deviation and 252 sessions. Orders use the first affected return date, two sessions after the signal. Missing orders mean positions drift. Monthly reviews also correct drift. Stress fees increase from 10 to 50 bp on equity turnover, including internal stock costs on aligned J. [Overlay costs](results/overlay-costs.csv) show the separate layer and an extra session of execution delay. Uninvested overlay capital and proceeds of individual exits earn historical RF. Pre-existing idle J cash remains at zero. Taxes, capacity and slippage beyond stated fees are excluded.

[Inference](results/inference.csv) uses 10,000 paired circular 12-month block resamples of monthly log returns. Each rule is compared with all five controls. The centered maximum statistic accounts for all 130 market rules, 40 stock rules or 170 combined rules in the corresponding comparison. No candidate passed. For example, R034 versus unscaled US had a 95% interval of −0.34 to +0.71 annual log percentage points and adjusted p near 0.94. Intervals condition on the existing paths. They do not repeat previous model selection. Control and fund comparisons also share shocks.

These are historical simulations through December 2025. The benchmark may be published later than assumed. Data revisions, surviving funds, prior use of US history and few independent crises all limit inference. No 2026 returns were used. A [research-only receipt](results/future.json) records the choices and hashes for possible forward evaluation from January 2027. There are zero forward observations and no new scheduled tasks. No paper holdings were changed.

## Offline reproduction

Open **Results.html** directly, or extract the archive and run the following from its **folio** directory using Python 3.12 with the [pinned dependencies](requirements.txt) installed.

```sh
python -B -m phase8.pipeline
```

The pipeline runs 26 tests, verifies inputs and controls, fits the models, repeats selection, measures uncertainty and rebuilds the dashboard. It refuses conflicting outputs. For a clean build on another platform copy the phase8 source and input directories without the results directory, Results.html or Trials.csv. Binary encodings and floating-point libraries can change byte comparisons. [Output checksums](results/checksums.json) are provided. Data and code are packaged for private research. Review provider terms before distribution. No credentials, live portfolios, orders to brokers, external publication or network access are required for replay.
