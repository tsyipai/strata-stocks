# Strata research · Four sources for downside risk

[Interactive report](Results.html) · [Test design](DESIGN.md) · [Summary CSV](comparison/results.csv) · [Annual diagnostics](comparison/metrics.csv) · [Data coverage](comparison/coverage.csv) · [Fitting dates](comparison/folds.csv)

**Keep the existing model for now.** None of the four sources or the combination cleared the criteria set before scoring. The four-manager ownership signal deserves further study. It reduced error slightly at both timings, but uncertainty includes no change. All ten 2027 paper portfolios remain frozen.

## Results

The study evaluates whether a stock will lose at least 7% at one month or 12% at three months, measured from its next execution close. Brier loss is the mean squared difference between the forecast probability and a zero or one outcome. Lower is better. Relative reduction is 100 × (1 − new loss / reference loss). **Positive means improved accuracy.** These results quantify forecast accuracy. They do not estimate a trading return.

| Sources added | Complete inputs | Brier loss | Reduction | 99% interval | Delay one month | Improved years |
|---|---:|---:|---:|---:|---:|---:|
| Existing m26 | 28,733 | 0.177666 | — | — | — | — |
| [Analyst revisions](revisions/README.md) | 27,498 | 0.177550 | +0.065% | −0.160% to +0.270% | −0.016% | 4/5 |
| [Earnings surprises](surprise/README.md) | 7,646 | 0.177810 | −0.081% | −0.323% to +0.114% | −0.052% | 1/5 |
| [Institutional ownership](ownership/README.md) | 28,431 | 0.177618 | +0.027% | −0.061% to +0.141% | +0.033% | 4/5 |
| [Options volume](options/README.md) | 27,813 | 0.177719 | −0.030% | −0.081% to +0.015% | −0.026% | 2/5 |
| All four | 7,239 | 0.177741 | −0.042% | −0.363% to +0.272% | −0.083% | 2/5 |

Each primary score includes the same 28,733 decisions across 585 ticker strings. Complete inputs count the rows before filling gaps. On the 7,239 common complete cases the relative reductions were +0.124% for revisions, −0.093% for surprises, +0.052% for ownership, −0.073% for options and −0.048% for the combination. This subset favors firms with standard earnings calendars.

**Flagging high-risk stocks.** Among 6,746 loss events, the reference model's highest-risk fifth each month captured 1,942. Ownership captured 1,948, revisions 1,937, surprises 1,924, options 1,934 and the combination 1,914. The six extra cases with ownership are weak evidence for a change in selling rules.

**Calibration.** The reference predicted 19.49% on average while 23.48% of cases met either threshold. The 2022 portfolio year was the largest miss at 17.18% forecast versus 36.40% observed. An appropriate next test is recalibration using only earlier matured forecasts, with a separate forward evaluation in new data. Do not fit a fixed adjustment from that historical gap.

## Free source evaluation

* [Weekly EPS archive](https://huggingface.co/datasets/siddharthmb/stocks-earnings-eps_estimate) supplied changes in consensus for the same fiscal quarter. Changes can reflect analyst turnover. First usable pairs came in December 2017.
* [Nasdaq](https://api.nasdaq.com/api/calendar/earnings?date=2025-07-31) supplied calendar EPS and forecasts on 324 busy reporting days. A primary record requires matching announcement timing in an SEC 8-K and consensus agreement with a separately dated estimate before the event. Only 4,267 distinct stock-events qualified in the historical panel. The SEC confirms timing only. The upstream forecast providers may overlap.
* [SEC EDGAR](https://www.sec.gov/data-research/sec-markets-data/form-13f-data-sets) supplied 200 original 13F filings for Vanguard, Dodge & Cox, FMR and PRIMECAP. Their relative weights, changes and breadth are a limited proxy for institutional positions. Manager selection and security matching are retrospective. The study excludes a quarter with an anomalous filing.
* [Cboe](https://www.cboe.com/us/options/market_statistics/historical_data/) supplied monthly stock-level volume on one exchange with daily reconciliation samples. Activity does not reveal investor direction or the market-wide put/call split.

The archives were obtained in December 2026. Public access for this research does not guarantee rights for commercial use or redistribution. The 180-month historical universe includes gaps for the added features. A filing lag and dated snapshots reduce hindsight risk, but they cannot rule out retrospective corrections, security identification errors or incomplete coverage. This is a previously studied period. The scores should be treated as exploratory evidence.

## Evaluation protocol

An annual regularized logistic regression reproduces the archived Phase 5 m26 probabilities to within 1e-10. Every model uses the same rolling 108 eligible training months, equal total weight per training month, weighted standardization, fixed regularization and known one- and three-month outcomes. The [plan](comparison/plan.json) records the script, features and input hashes before training. The primary study fits 55 regressions, including the five controls and the extra-delay checks. Dates, contributor counts, metadata, labels and future fiscal ends never enter as new predictors. Only the nine declared fields are added. Missing values use that training fold's medians.

Portfolio years run from the preceding December signal through November. The last two months of the 2025 portfolio year lack both matured horizons by the end of 2025, leaving 58 scored months from December 2020 through September 2025. Delayed features require consecutive months within a single security, ticker and membership spell. Uncertainty estimates use 20,000 paired six-month circular block resamples with all stocks together, conditional on the fitted forecasts. The five 99% intervals apply a Bonferroni adjustment to the primary comparisons. Only 58 monthly clusters and overlapping returns limit inference.

## Follow-up diagnostics

These checks were added after scoring. They do not change the decision rule.

* [Availability flags](diagnostics/availability.csv) isolate the information conveyed by the presence of a field. The flags for revisions alone reduced error by 0.421%. Adding actual revision values to that model increased error by 0.084%. Only ownership values gave a small incremental improvement (+0.012%). A field's existence can identify an era or type of stock. The flags alone are unsuitable evidence of predictive value for the underlying data.
* [Broader earnings calendar](diagnostics/calendar.csv) removes the requirement for dated forecast agreement while keeping SEC timing. Coverage increased to 11,961 cases. Error across all 28,733 cases rose by 0.006%. The gain in coverage comes with less certainty about estimate timing.

## Offline replay

The small research archive adds `folio/alternatives/` to the prior Strata Sources release. The full research archive includes both. Use the original Linux x86-64 Python 3.12 environment with [lab requirements](../lab/requirements.txt) and numba 0.68.1. Run from `folio` with the environment active. The tests use the existing training panel and model archive. They require no network access.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B -m unittest alternatives.revisions.test_revisions alternatives.surprise.test_surprise alternatives.ownership.test_ownership alternatives.options.test_options alternatives.test_compare
python -B -m alternatives.revisions.build check
python -B -m alternatives.surprise.check
python -B -m alternatives.options.check
python -B -m alternatives.compare
python -B -m alternatives.diagnostics
python -B -m alternatives.report
python -B -m lab.target_paper check
python -B -m forward27.run check
python -B -m next27.run check
```

The retained prediction tables and CSV scores use fractions. Multiply by 100 for percentages. Existing comparison files are byte-checked on replay. Differences in software versions can change serialized outputs. Preserve the originals before experimenting. Source notes linked above explain acquisition and raw replay. The bundle omits caches, underlying estimates and individual EPS quotes. This work adds no scheduled jobs, orders, signals to paper accounts or new portfolio decisions.
