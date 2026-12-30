# Campaign log

Each group follows the questions already registered in campaign/plan.json. Amounts are simulated with 10 bps per dollar bought or sold. The review gates do not change subsequent registered specifications.

## 01–10 · Combining the forecasts

Only 04 finished above SPY. Combining the forecasts as probability plus the return quantile minus the expected loss returned 151.18%, versus 45.23% from the original rank blend. It beat SPY in every calendar year. This is a score in different units, not an estimate of investment return. Removing calibration in 10 lowered the return to 83.14%. The probability and industry constraints on their own did not repair the original blend. Removing the probability rank in 03 raised the result to 93.1%, while omitting upside in 02 cut it to 30.1%.

The 2023 and 2024 lists for 04 included very large single-stock winners. Test their impact separately from measuring the unchanged account. Keep the comparisons against simple investment rules next, especially momentum and profitability. A strong five-year result does not justify replacing the sealed strategy.

## 11–20 · Single signals

Two simple rules beat SPY cumulatively. Sales growth (17) reached 182.96% with a 23.8% drawdown but won only three years. Momentum skipping the latest month (11) reached 167.1% and won four years, at the cost of a 33.3% drawdown. Low volatility cut the drawdown to 15.4% and still lost to SPY in four years. Neither profitability nor the two quality combinations explained an advantage. News tone paired with momentum lost in three years and included one unresolved holding. A missing mark also affects 18.

Keep both sales growth and momentum as serious comparisons when judging the ML results. Prioritize testing dependence on the dates and coverage of reported statements, valuations, news and macro data. Examine concentration in individual winners before drawing a conclusion from the two top returns.

## 21–30 · Inputs and training windows

None of the ten refitted blends beat SPY. Weighting calendar years equally (30) reached 75.07%, removing statement features (22) reached 72.79% and prices alone (21) reached 60.58%. Excluding statements improved on the 45.23% blend four years out of five. This is consistent with data quality or interaction problems even though simple sales growth looked strong. Other inputs interact with the statement ratios, so the result cannot isolate which field caused the damage.

Excluding news reduced the result to 35.28%. Missingness flags may carry economically relevant information or simply identify differences in coverage. Removing them returned 23.32%. Trial 25 has a missing mark. Longer history and fewer overlapping cohorts did not fix the ranking. Prioritize comparing model objectives on the same panel, and separately check the date and unit of each statement.

## 31–40 · Model objectives

No challenger beat SPY and none held a stale price. Ridge on return percentile led at 86.7% with a 24.0% drawdown, but won only twice. Ridge, Huber and logistic regression all returned roughly 52.4% in 2023, indicating overlapping concentration. The pairwise ranker beat the pointwise boosted model four times, yet returned only 49.66%. The consensus also beat that weak control four times while losing every year to SPY. A named comparison alone is insufficient.

Proceed with position counts, portfolio risk and market regimes. Report how often each switch actually activated, because a rule that changes only one year offers very little evidence of timing skill. Keep the same screening criteria and apply both multiple-testing corrections to all 50 results.

## 41–50 · Portfolio design and timing

Only 48 beat SPY. The trend switch held momentum in four of five years. Its one move to low volatility in 2023 cost about 3.66 percentage points that year versus momentum and left the five-year return at 158.12% versus 167.06%. The volatility switch in 49 also fired only in 2023 and cut about 26.86 points that year relative to upside. Small subsequent differences reflect turnover. A single switch is inadequate evidence for either timing policy. Changing the blend to 8 or 20 stocks, adjusting risk weights, changing sector limits and diversifying away from correlated holdings all trailed the original. A turnover buffer improved on the original by about five points but still lagged SPY.

Four of the fifty rules exceeded both ETFs at both cost levels. Trial 04 alone passed the exploratory screen. Its five wins give a one-sided raw sign-flip probability of 0.03125. Neither family of tests survives adjustment. All four depend on large annual winners. Prioritize verifying the filing chronology, resolving acquisitions and judging these strategies under a different market regime before any separate prospective test. Leave the 2027 account sealed and close this campaign.
