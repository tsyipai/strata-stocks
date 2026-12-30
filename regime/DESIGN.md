# Downside risk study design

December 28, 2026. This design precedes fitting the new models. The existing model's shortfall in 2022 motivated this analysis. The period has already been studied. All results are research diagnostics. No orders, allocation changes, model deployment, or edits to the 2027 paper portfolios.

## Forecast target and control

Predict whether an individual stock loses at least 7% at one month or 12% at three months, relative to the next execution close. Keep the original price adjustments and ARNC quarantine. Require both returns, both matching SPY returns and all end and availability dates to be known strictly before each training or scoring cutoff. Refit Phase 5 m26 annually at the December decision using the original last 108 eligible signal months at most. Use equal total weight per month, the same stock predictors, weighted standardization and logistic regression. Reproduce every archived probability as 1 minus m26 to within 1e-10. Retain all monthly predictions including unscorable rows and apply the maturity filter only for evaluation.

## Four fixed contrasts with the control

1. **Regime.** Flag stress if SPY was below its 200-session mean, at least 10% off its 252-session peak, or had annualized volatility of at least 25% over 21 log returns. Use the prior session's close, never a price on or after the signal. Add the binary flag and its interaction with the stock's beta percentile minus 0.5 to the annual logistic regression. Let the fit determine direction.
2. **Calibration.** At each signal fit a monotone logistic recalibration of the control log odds. Use the most recent 60 eligible months of earlier walk-forward predictions with matured outcomes, at least 48. Give each month equal weight. Add 12 equivalent months of soft targets equal to the original probabilities over the same covariates to shrink the map toward identity. Require slope at least 0.05.
3. **Both.** Recalibrate the regime model with the same method using its own past walk-forward forecasts.
4. **Conditional calibration.** Calibrate the control as in (2) and also let the intercept depend on the stress flag and log volatility relative to 15%, clipped to ±1. Use the same shrinkage and a quadratic penalty of 0.5 times the sum of squares of the two additional coefficients in monthly loss units. Tests a continuously updated market adjustment alongside the binary annual approach.

Use 2011–15 portfolio years for initial out-of-sample calibration history. The earliest base fits have short histories. Use the 2016–20 portfolio years as an earlier diagnostic and 2021–25 for the main comparison. The year begins with the preceding December's decision. Training proceeds in chronological order and is allowed to update from earlier evaluation outcomes only after maturity. The last two signals lack complete horizons at the January 1, 2026 scoring cutoff.

## Evaluation

* Primary endpoint is relative reduction in mean Brier loss versus control on all 28,733 matched stock-months. Positive is better. Record log loss, average probability, event rate, signed probability bias, ten fixed equal-width calibration bins and expected calibration error. For each model and month, count the events in the top risk fifth using ticker order to break ties.
* Report 2022 separately, including its twelve monthly predictions and annual error. Show the other portfolio years, the calendar 2022 signals, the main sample excluding portfolio 2022, stress and non-stress months, and earlier-period results including 2018 and 2020. Subgroups are descriptive.
* For a distinct retrospective test, call a signal a pre-decline decision if SPY subsequently loses at least 5% at one month or 10% at three months from execution. These realized returns are evaluation labels only. Compare warnings with these drops by signal month and report misses and false alarms. Also summarize realized declines outside 2022. Distinguish the warning target from the stock loss target.
* Estimate paired intervals for overall reduction by resampling all stocks together in six-month circular time blocks, 20,000 replicates, seed 20261229. Use a two-sided 98.75% interval for each of four contrasts (Bonferroni family level 95%) plus unadjusted 95% intervals. Do not infer significance from one year or a few stress months.
* Require a positive adjusted lower bound, better Brier loss in at least three portfolio years, positive reduction both in 2022 and outside 2022, and no deterioration in stress months before calling any method a robust improvement. As a sensitivity, freeze calibration at the preceding December signal for each portfolio year, using the same contemporaneous inputs. No parameter selection from these runs. No promotion without independent forward evidence.
