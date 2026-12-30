# Do better sources improve downside forecasts?

Use the previous study's m26 logistic model as the reference, fixed before this source comparison because it was the strongest price and filing model at the loss task. Compare predictions over portfolio years 2021–2025. Each annual fit uses up to 108 earlier signal months whose one- and three-month outcomes were already known before its December signal. This interval gives the new historical inputs a full training window. No fit sees a later year's outcomes. Test every eligible stock with mature outcomes, including later removals. Reproduce the exact saved reference predictions first.

Predict the probability of losing at least 7% after one month or at least 12% after three. Use adjusted close returns from the first execution, with no intra-month stops. Hold the logistic model, normalization, training dates, outcomes and controls fixed. Test each data group separately, then all three together.

* Original SEC 8-K filings. Counts of all 8-Ks, earnings, leadership, financing and risk disclosures in the last 90 days, and earnings in 30 days. Use log of one plus each count. Keep two full intervening calendar days after filing or acceptance.
* Prior-session FINRA short volume divided by volume in the same two facilities. Exclude the later, broader consolidated measure to avoid changing venues mid-study.
* Previous observations of Cboe VVIX, SKEW, the difference between three-month and one-month VIX, the Treasury 10-year yield and the 10-year less 2-year spread.

Impute missing inputs with each training window's medians. Exclude all retrospective headline counts, current feeds and future prices from the features. Measure average squared probability error (Brier loss) across matched stock-months, lower is better. Also show each year, calibration in aggregate and how many years improve. These observations overlap. This is a diagnostic on previously studied history and establishes no independent trading advantage. No parameter search or portfolio changes.
