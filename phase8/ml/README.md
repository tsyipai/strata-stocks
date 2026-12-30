# Phase 8 recovery probabilities

**The trailing historical success rate had the lowest Brier score across 2011–25.** Among 773 weekly signals, 558 (72.19%) led to a positive 42-session US market return without a loss of 8% or more from entry at any close. The annual historical probabilities averaged 66.08% and produced a Brier score of 0.209425. Each model underestimated the observed event rate over this period. The industry logistic model had the lowest error among the eight forecasts, yet its Brier score exceeded the historical baseline by 2.54%.

| Forecast | 2011–25 Brier | 2011–25 skill | 2020 skill | 2022 skill | 2011–25 calibration error |
|---|---:|---:|---:|---:|---:|
| Historical rate | 0.209425 | 0% | 0% | 0% | 11.21% |
| Logistic, basic | 0.214779 | −2.56% | −49.24% | +4.84% | 9.00% |
| Forest, basic | 0.220321 | −5.20% | −13.21% | −0.43% | 14.58% |
| Boosting, basic | 0.220966 | −5.51% | −25.00% | −6.30% | 12.72% |
| Average, basic | 0.217602 | −3.90% | −27.51% | −0.22% | 12.05% |
| Logistic, rich | 0.214748 | −2.54% | −30.65% | +5.62% | 7.94% |
| Forest, rich | 0.220203 | −5.15% | −15.95% | +1.38% | 14.24% |
| Boosting, rich | 0.218737 | −4.45% | −28.02% | −4.13% | 11.54% |
| Average, rich | 0.216632 | −3.44% | −23.53% | +1.63% | 10.85% |

The Brier score averages the squared difference between each predicted probability and the binary result. Skill equals one minus the model score divided by the historical score. Positive skill indicates lower error. Calibration error averages the absolute gap between predicted and observed frequencies within ten fixed bins, weighting by each bin's share of observations. The intervals start at 0%, 10%, …, 90%, include their left endpoints and include 100% in the final bin. The industry logistic model improved this binned measure while increasing overall squared error.

## Timing and controls

1. Observe the market through signal close *t* and industry information through *t*−21 US sessions. Execute at close *t*+1. Compound the 42 returns from *t*+2 through *t*+43. Require terminal wealth above 1 and every close above 0.92 per dollar invested. The loss test uses the entry price. A decline from a later high can still pass. The forecast concerns gross US market returns before any allocation, trading fees or bill accruals.
2. Each January from 1980 through 2025, take the last US trading session of each Friday-ending week in the preceding 15 calendar years. Admit only signals whose *t*+43 falls strictly before January 1. This also delays known early failures. Fit once for the full prediction year. The historical control is the event fraction of these same 773–774 weekly observations. Reject samples with fewer than 700 observations or fewer than 50 examples of either outcome.
3. Predict on all 11,595 daily US sessions. The two sets of three estimators produce 276 annual fits. Averaging within each set adds 92 annual records. The five allocation profiles in the [decision protocol](../DESIGN.md) share each probability stream. There are eight distinct forecasts behind the 40 policy tests.
4. Score all weekly origins with a complete outcome through December 31, 2025. The last scored signal is October 24, 2025. The final 43 daily signals retain probabilities and have no labels. Group by signal year, so some late-year outcomes mature the next year. In 2020, 42 of 53 signals succeeded. In 2022, 24 of 52 did. The windows overlap and these observations are dependent. These diagnostics cover all eligible weeks, including weeks with no sale or re-entry opportunity. Prior research used the same US history.

## Fixed inputs and methods

The basic inputs are compounded market returns over 5, 21, 63 and 126 sessions, sample standard deviations of daily log returns over 21 and 63 sessions, and the current wealth index divided by its highest close in 252 sessions minus one. The rich set adds four measures delayed by 21 sessions. Two are the fractions of the 12 industries with positive compounded returns over 21 and 63 sessions. The third is the sample standard deviation across the 12 industry returns over 63 sessions. Leadership is the difference between the equal-weight means of 63-session returns for Durbl, Manuf, BusEq and for NoDur, Hlth, Utils.

* Logistic regression standardizes features on each training set only. L2 penalty, C = 0.05, L-BFGS, tolerance 10⁻⁸ and at most 500 iterations.
* Random forest uses 64 bootstrap trees of depth at most four, at least 30 observations per leaf, and the square root feature rule.
* Gradient boosting uses 40 trees of depth at most two, at least 30 observations per leaf and a learning rate of 0.05.
* The average is the arithmetic mean of the three probabilities for a given input set. Both tree methods use seed 8122026. No parameter search or recalibration.

The October 2026 vintage of the [Kenneth R. French Data Library](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html) supplies the [US market](../data/daily.csv) and [12 industry portfolios](../data/industries.csv). The Phase 7 market series adds daily Mkt−RF and RF. The Phase 6 industry returns are value weighted with dividends. Inputs are daily simple returns in decimal units. The exact common calendar has 16,610 sessions from January 4, 1960 through December 31, 2025. No missing values were filled. The [tests](test_models.py) pin both file hashes to the archived extracts. The [code](models.py) also checks the joint calendar against its own digest. The 21-session delay is an assumption about availability. Revisions, rounding and publication timing limit any live interpretation.

Run the six offline checks from the extracted folio directory with the [pinned dependencies](../requirements.txt) installed.

```sh
python -B -m unittest phase8.ml.test_models
```
