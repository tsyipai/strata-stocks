# Test design · additional data sources

Test one question on the same 2021–25 forecasts used in the previous source comparison. Does adding the four requested data families to the fixed Phase 5 m26 reference improve its probability estimates? This is a new diagnostic on previously studied history. No portfolio orders, re-optimization or changes to the ten 2027 accounts.

## Evidence

Use the historical membership and security identifiers at each monthly signal from December 2010 through November 2025. Preserve missing values. Never fill a historical gap with a current estimate. Test each group on its own and all four together. Keep both substantial improvements and deterioration.

* **Analyst estimates.** Compare two consensus EPS forecasts for the same still-open fiscal quarter on dates about a month apart. Require at least two estimates per snapshot. Use direction and the change divided by the sum of absolute forecasts, clipped to ±0.25. Use a minimum three-day delay.
* **Earnings surprises.** Use the direction and bounded relative difference between actual reported EPS and a consensus estimate for that fiscal period. Count it only after dated disclosure and an additional lag. Distinguish independently dated forecasts from retrospective estimates. If necessary evaluate the retrospective series as a separate diagnostic.
* **Institutional ownership.** Use publicly filed long positions from a small, named manager panel. Compare relative weights, the fraction of comparison managers holding shares, and changes in relative weights when available. A quarter end never determines publication.
* **Options activity.** Prior completed month of single-stock activity on a US options exchange. Test log daily average contract volume and the change relative to the previous six months. No claim about trade direction.

Use only features available by the signal date under the documented reconstruction. For sensitivity repeat with every added group delayed one more monthly decision, requiring consecutive months and the same ticker and historical security. No results from these exercises influence the primary features. Backfilled vendor history, revisions and identifier errors remain possible.

## Matched evaluation

Reproduce the original logistic regression and require its predictions to agree with the archived m26 forecasts to within 1e-10. Keep its original features, standardization, monthly sample weights, regularization and 108-month rolling window. Train once per portfolio year before December formation. Require the latest outcome and known date for both horizons to precede training. Fill extra fields with training-fold medians only. A group with no training variation is unavailable for that fold. Record coverage.

The event is a stock losing at least 7% after one month or at least 12% after three months from the next execution close. Measure mean squared probability error (Brier loss) on the same 28,733 matured cases, lower being better. Report changes relative to the control and the event frequency. Secondary diagnostics are loss on the rows where each group is observed, comparisons on shared complete observations, outcomes by year and the percentage of actual loss events in the highest-risk 20% of stocks each month. This is forecast verification, without a trading cost or a portfolio return.

Estimate uncertainty by resampling whole signal months in six-month circular blocks, 20,000 times with seed 20261228. Keep all securities together within month. Report paired 95% intervals and 99% intervals for the five primary contrasts (Bonferroni). A positive error reduction favors the new inputs. Require a positive 99% lower bound, positive extra-delay reduction and at least three improved portfolio years before calling any gain convincing in this sample. Limited independent time periods, prior development and data vintage limitations still preclude promotion without new data.
