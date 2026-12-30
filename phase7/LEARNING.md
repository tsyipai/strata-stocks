# US downside forecasts

**The forecasts show little evidence of improvement over historical event rates.** In 2011–25 the fast model increased mean squared probability error by 4.52%. The slow model reduced it by 0.18%. Both models did worse in 2020. These estimates support an exploratory check only.

## How to reproduce the results

Run from the directory containing `phase7` in the environment specified by `phase7/requirements.txt`.

```python
import pandas as pd
from phase7 import learn

r = pd.read_csv("phase7/data/daily.csv", parse_dates=["date"], index_col="date").market
pred, folds, metrics = learn.fit(r)
print(metrics.to_string(index=False))
```

`fit` takes the complete US market daily simple total-return series in decimal units, ordered by unique trading date. It fits from scratch in memory without any network or portfolio access.

* `pred` has 11,595 US signal dates from 2 January 1980 through 31 December 2025. Each row contains `fast`, `slow`, `base_fast` and `base_slow`. The last two fields are the respective training event rates.
* `folds` records the year, target, exclusive maturity cutoff, first and last training origins, latest known outcome date, sample size, event count and rate for 92 fits.
* `metrics` records weekly origin counts, event counts, observed and mean forecast rates, both Brier scores and fractional skill for each target and period.

## What the models estimate

At signal close *t*, assume execution at the next US close *t+1*. Compound returns starting at *t+2*. The event is the first close at least 8% below the execution close, even if the market subsequently recovers.

| Target | Sessions after execution for first crossing | Label available after close |
|---|---|---|
| Fast | 1–10 | *t+11* |
| Slow | 11–63 | *t+64* |

An early crossing makes the slow label zero. The slow estimate is unconditional. Each label requires a complete horizon, even if the event occurs early. The last 11 fast and 64 slow daily origins lack labels. They still receive forecasts.

Each January, use weekly origins in the preceding 15 calendar years whose full target horizon ended before 1 January. Sample the final US trading close of each Friday-ending week for fitting and scoring. This differs from the Thursday policy checks, which use daily forecasts. Each fast fit uses 779–780 weeks and each slow fit uses 769–770 weeks. Coefficients, feature scaling and baseline rates remain fixed for the calendar year.

The five inputs through *t* are compounded returns over 5 and 63 sessions, sample standard deviations of daily log returns over 21 and 126 sessions, and the total-return index divided by its trailing 252-close high minus one. Standardize within each training sample. Fit separate L2 logistic regressions with a fixed penalty setting of `C=0.05`, an intercept and no class balancing or tuning.

The exploratory recovery check requires each estimate to be at or below its own training rate. The models are fitted independently. Their probabilities can sum to more than one, so adding them would give an invalid estimate of total risk. The targets concern the US market even when the policy is evaluated on SPY or historical J.

## Weekly results

Period membership follows the signal date. A late-year forecast can concern a decline the following year. Brier score is the mean squared error of the probability against the binary outcome. Skill is one minus the ratio of the model Brier score to the annual training-rate baseline's Brier score over the same eligible weeks. Positive skill means lower error.

| Signal years | Target | Events / weeks | Model Brier | Baseline Brier | Skill |
|---|---|---:|---:|---:|---:|
| 2011–25 | Fast | 18 / 780 | 0.023829 | 0.022799 | −4.518% |
| 2011–25 | Slow | 119 / 769 | 0.133936 | 0.134173 | +0.176% |
| 2020 | Fast | 4 / 53 | 0.093020 | 0.071774 | −29.602% |
| 2020 | Slow | 6 / 53 | 0.139193 | 0.102011 | −36.450% |
| 2022 | Fast | 4 / 52 | 0.072656 | 0.072689 | +0.045% |
| 2022 | Slow | 22 / 52 | 0.301220 | 0.310609 | +3.023% |

Weekly horizons overlap. A single decline can produce several hits, and the named years also enter the full period. Fast events are rare. Past research already examined this history, and the source is a retrospective series. These descriptive scores establish neither reliable forecasting gains nor profitable re-entry after costs.

## Tests

Run `python -B -m unittest -v phase7.test_learn`. The suite checks execution timing, the exact 8% boundary, first crossings on days 1, 10, 11, 63 and 64, and end-of-sample censoring. It recomputes weekly outcomes, training membership, rates and scores independently. It also changes future returns at the first 2025 forecast and again in June to verify that earlier and same-day predictions stay fixed.
