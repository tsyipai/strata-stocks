# Annual stock rankings

Each December, 15 scores rank the candidates on that date for the next holding year. Selecting 10 or 20 stocks at equal weights gives 30 experiments. Both portfolio sizes use the same underlying score, and the blended scores reuse four forecasts. The experiments share substantial information.

## Timing and candidate coverage

For holding year *y*, the signal is the common December close in *y* − 1. The annual return for that preceding year may still be incomplete. The expanding training window therefore runs from 2010 through *y* − 2 inclusive. The first forecast for 2015 uses 2010–13 and the last forecast for 2025 uses 2010–23. This gives 11 annual folds, 132 fitted estimators and 33 blends. All settings stay fixed across years. Training advances on the annual calendar, including during later evaluation years.

The input panel determines each year's roster. The prediction step reads the entire year's panel without joining outcomes. Every member receives every score, including members with no usable fields. For training and retrospective diagnostics only, a label requires a resolved outcome and finite stock and SPY returns. The input column `net` denotes the supplied annual stock return before strategy costs. Missing outcomes can bias diagnostics when failure to resolve an outcome is related to its return. The fold table reports the total number omitted across all mature training years and the numbers scored without any price or fundamental inputs.

## Features

The [implementation](models.py) uses an explicit list of fields. [Price inputs](../prices/signals.py) include gains over 21, 63, 126 and 252 sessions, the gain from 252 to 21 sessions ago, annualized volatility over 63 and 126 sessions and drawdown from the highest of 253 closes. The second set contains sales and earnings growth and acceleration, return on assets, operating margin, leverage, cash to assets, asset growth, cash flow to assets, accruals, and four ratios of book value, earnings, sales and cash flow to reported public float. The third set combines all 23 inputs.

Each signal date uses its entire cross-section for each field. Among *n* finite observations the percentile is (average tied rank − 0.5) / *n*, with the smallest value ranked first. Map this percentile to [−1, 1] and fill missing and infinite values with zero, the neutral center. This avoids fitting a transformation on subsequent years. The model checks dates where provided. The upstream data preparation establishes that the candidate list, financial filings and price histories were available by the signal.

## Fixed methods

Three regressors learn the percentile of each stock's annual return among the resolved outcomes in that holding year. This limits the influence of extreme outcomes. The classifier instead learns whether the stock strictly beat SPY. All resolved training rows receive equal weight.

| Method | Settings |
|---|---|
| Ridge regression | Penalty 25, Cholesky solver |
| Logistic regression | L2 penalty, C = 0.1, L-BFGS, tolerance 10⁻⁸, up to 500 iterations |
| Random forest | 64 bootstrap trees, depth at most five, at least 30 rows per leaf, square root feature rule |
| Histogram gradient boosting | 40 iterations, learning rate 0.05, depth at most three, up to eight leaves, at least 40 rows per leaf, L2 regularization 1, early stopping disabled |
| Average rank | Arithmetic mean of the four within-date prediction percentiles |

Both tree methods use seed 9025. The classifier uses the observed constant if all training labels have the same class. Rank all four predictions separately within the signal date before averaging. Higher is better. Scores measure relative ordering. A score of 0.8 does not imply an 80% chance of beating SPY.

## Outputs and tests

`phase9.ml.models.fit(panel, outcomes)` returns three data frames and writes no files.

* **Scores** contain one row per annual candidate and 15 score columns in `SPEC` order. The portfolio layer handles tied selections and trading costs.
* **Folds** record the signal date, permitted training years, calendar cutoff, training counts, count beating SPY, exclusions and prediction coverage.
* **Metrics** report the resolved sample size, Spearman correlation of the score with realized return and area under the ROC curve for beating SPY by year and score. AUC gives half credit to tied scores. Undefined metrics are left blank. These diagnostics cover all resolved members and do not measure portfolio performance. Stocks share market shocks, years recur in training and only 11 annual forecast dates are available.

Run the offline synthetic checks from the folio directory.

```sh
python -B -m unittest phase9.ml.test_models
```
