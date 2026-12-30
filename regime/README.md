# Market stress and probability calibration

[Interactive report](Results.html) · [Design](DESIGN.md) · [Model comparisons](study/results.csv) · [Detailed metrics](study/metrics.csv) · [Monthly forecasts](study/months.csv) · [Detector](study/detector.csv)

**Recommendation — retain m26.** Monthly recalibration improved the probability estimates in the 2022 portfolio year. It was less accurate across the other four years combined. No method met the prespecified requirements. The ten frozen 2027 portfolios and their scheduled tasks remain unchanged.

## Results for 2021–25

The target is a stock loss of at least 7% at one month or 12% at three months, measured from the next execution close. Each scored stock-month counts once. The primary measure is relative reduction in Brier loss, the average squared difference between forecast probability and the binary outcome. A positive number means lower forecast error. These are probability forecasts. No portfolio returns or trades were simulated.

| Method | All 58 months | 2022 | Excluding 2022 | Flagged months | Before major declines | Years improved |
|---|---:|---:|---:|---:|---:|---:|
| Monthly calibration | +0.22% | +3.34% | −1.14% | +1.47% | +5.17% | 2/5 |
| Regime only | −2.34% | −7.51% | −0.08% | −7.32% | −6.97% | 1/5 |
| Regime plus calibration | −1.52% | −1.53% | −1.51% | −3.36% | +0.04% | 1/5 |
| Conditional calibration | −1.79% | −2.59% | −1.44% | −3.26% | −1.43% | 1/5 |

All 28,733 scored cases match the prior study exactly. The 2022 portfolio year runs from December 30, 2021 through November 29, 2022. It contains 5,954 stock-months and 2,167 events. On calendar-year 2022 signal dates, monthly calibration reduced error by 2.82%. The main analysis uses the portfolio-year definition throughout. Only ten 2025 decisions had mature outcomes by year end.

| Sample | Baseline forecast | Calibrated forecast | Actual | Baseline Brier | Calibrated Brier |
|---|---:|---:|---:|---:|---:|
| 2021–25 | 19.49% | 23.18% | 23.48% | 0.177666 | 0.177278 |
| 2022 | 17.18% | 20.38% | 36.40% | 0.260831 | 0.252129 |
| Other four years | 20.09% | 23.91% | 20.10% | 0.155928 | 0.157713 |
| Six pre-decline decisions | 17.83% | 21.10% | 52.02% | 0.356915 | 0.338474 |

The overall mean obscures opposite errors. Recalibration underestimated the 2022 loss rate by 16.02 percentage points and overestimated it outside 2022 by 3.81 points. Across the main period, [ten-bin calibration error](study/bins.csv) fell from 4.03 to 1.20 percentage points. It increased from 0.66 to 3.81 points outside 2022. Log loss improved from 0.5421 to 0.5388 overall. Updating the map only once per year increased overall Brier loss by 0.32% versus the baseline.

Recalibration preserves monthly rankings. The highest-risk fifth of stocks captured 1,942 of 6,746 loss events with or without calibration. The regime model captured 1,930. The results give no support for changing which stocks to sell.

## Warnings and missed selloffs

The [detector](MARKET.md) uses the previous SPY close. It flags a close below its 200-session average, a drawdown of at least 10% from the 252-session high, or 21-session annualized volatility of at least 25%. The flag describes current conditions. For evaluation only, a subsequent **major decline** means SPY fell at least 5% at the one-month endpoint or 10% at the three-month endpoint from execution. An intramonth fall followed by a recovery may not qualify.

| Portfolio years | Decisions | Flags | Declines | Hits | Misses | False alerts |
|---|---:|---:|---:|---:|---:|---:|
| 2021–25 | 58 | 17 | 6 | 3 | 3 | 14 |
| 2022 | 12 | 10 | 5 | 3 | 2 | 7 |
| Other four years | 46 | 7 | 1 | 0 | 1 | 7 |
| Earlier 2016–20 | 60 | 9 | 6 | 0 | 6 | 9 |

Five of the six main-sample major declines occurred in the 2022 portfolio year. The rule missed December 2021 and March 2022, plus February 2025. The remaining 14 alerts lacked a qualifying market decline. Individual stocks could still have suffered losses. Calibration reduced error by only 0.08% during the six earlier pre-decline decisions. Across all earlier decisions the reduction was 0.10%, including a 2.46% deterioration in 2018 and a 0.37% gain in 2020.

**Why the stress model failed.** A [post-test check](attribution.csv) reproduced the annual fit, then switched the stress flag and its interaction on and off while keeping every stock feature fixed. The 2022 model had 11 prior flagged months averaging a subsequent 10.56% stock loss rate. The 97 unflagged months averaged 17.77%. The model learned a negative association between the flag and future losses. For the same stocks during the ten flagged 2022 months, switching the flag on reduced mean risk from 18.22% to 10.95%. Actual losses occurred in 32.86% of those cases. Training averages give equal weight to months. The last three figures weight scored stock-months equally. This check explains model behavior without attributing causality.

## How the models were evaluated

* Refit the two [annual classifiers](study/annual.csv) for 2011–25 in December, with expanding history up to 108 eligible months. The first fit has nine months. Reproduce all 88,090 original m26 forecasts as one minus their archived safety probabilities. The regime model adds the flag and its interaction with centered stock beta percentile.
* Starting in portfolio 2016, relearn the [calibration coefficients](study/calibration.csv) monthly using up to 60 months of earlier walk-forward predictions whose labels had matured. Require all outcome end dates and availability dates to precede the decision. The December 2021 fit used signals through August 2021. April 2022 was the first monthly update able to use a portfolio 2022 outcome.
* Fit logistic calibration on log odds with a positive slope and 12 equivalent months of shrinkage toward the original probabilities. Apply it to the baseline or the regime model separately. The conditional variant adjusts the baseline intercept with stress and log volatility. See the [fixed design](DESIGN.md) and [input hashes](study/plan.json). The extra annual-refresh variants keep each December map until the next portfolio year.
* Score the same mature stocks across methods. Missing or quarantined outcomes exclude 68 stock-months across the 58 scored decisions. The last two signals are retained in the issued archive only. [Issued predictions](study/issued.parquet) contain no outcomes. [Scored predictions](study/scored.parquet) include evaluation labels.
* Resample 20,000 paired draws in circular blocks of six consecutive signal months, retaining all stocks together. The 98.75% interval for calibration was −3.15% to +2.41% after allowing for four comparisons. All four adjusted intervals include zero. These estimates condition on the fitted predictions. Overlapping horizons, few stress periods, retrospective adjusted price histories and prior study of 2022 limit generalization. Excluding 2022 removes its rows from scoring. Later fits still use known 2022 history as they would in real time.

## Replay offline

The small archive adds `folio/regime` to the prior Strata Research release. The full archive includes both. Use the project environment on Linux x86-64 with Python 3.12, [the lab requirements](../lab/requirements.txt) and numba 0.68.1. Run from `folio` with the environment active. The builders check existing bytes and refuse conflicting results. Use a separate copy for new experiments.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B -m regime.market
python -B -m regime.run
python -B -m regime.explain
python -B -m regime.report
python -B -m unittest regime.test_market regime.test_study
python -B -m lab.target_paper check
python -B -m forward27.run check
python -B -m next27.run check
```

The study requires no live data, subscription, or credentials. CSV probability fields and changes are fractions. Multiply by 100 for percentages. The standalone HTML report opens offline. The study has no order or paper portfolio write path.
