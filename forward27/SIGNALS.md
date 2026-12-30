# 2027 paper portfolios B through E

The [decision function](signals.py) computes target weights for the paper simulator. It never submits orders or creates a decision file. The separate runner controls timing, evidence, costs, fills and the decision ledger. These portfolios have no write access requirement for the earlier experiment. Each account has its own 20-name annual limit.

| Book | Initial selection | Later reviews | Historical reference |
|---|---|---|---|
| B | 12 momentum leaders with weights from 12/78 down to 1/78 | None | [63](../phase2/runs/trial-063.json) |
| C | Eight momentum leaders at 1/8 each | None | [56](../phase2/runs/trial-056.json) |
| D | 12 stocks with high cash flow relative to public float and low accruals, each at 1/12 | March, June and September | [28](../phase2/runs/trial-028.json) |
| E | 12 sales growth leaders at 1/12 each | Monthly, January through November | [49](../phase2/runs/trial-049.json) |

## What information can enter?

The year starts with a December 30, 2026 signal for execution at the December 31 close. The original account has its own procedure. The new accounts read the December 27 roster of 503 securities, fixed statements, archived news tone and economic vintages. Issuer IDs and historical industry groupings are resolved on that snapshot date. Financial reporting, news and classifications have a minimum two-calendar-day lag. Market prices update at each review. The date and quote checks run before ranking. Missing financial or tone observations receive neutral percentile ranks and the downside model also receives missingness indicators for selected fields.

The year uses a **fixed roster and non-price snapshot**. This protects the initial inputs but sacrifices freshness. Newly listed or admitted constituents and later company reports, news and economic releases cannot enter. Filing ages remain those in the snapshot. The D cash flow proxy divides reported cash flow by historical public float and does not continuously update the denominator with price. D therefore re-ranks the same fundamental observations among securities with complete trailing prices. Its holdings may stay the same while weights reset. E updates price, trend, market breadth, rates and volatility inputs at monthly reviews while its other inputs age. Adjusted prices remain subject to corrections. Acquisitions, delistings and renamed securities can require reconciliation. These prospective rules adapt the historical strategies to the available observations. Historical returns cannot be assumed for these accounts.

Each decision requires columns for all 503 symbols, SPY, VIX, the ten-year yield and the short rate. There must be at least 450 eligible stocks with 253 consecutive finite, positive observations. Signals use the latest 253 closes through the prescribed decision date. Later prices are rejected. Search ranks are cross-sectional, with ticker order breaking ties. Every basket includes at most one share class per issuer and two stocks per historical industry group.

- **B and C** rank the return from 252 trading sessions earlier through 21 trading sessions earlier. Exposure is left to drift after the initial allocation.
- **D** averages the percentile rank of the cash flow proxy and one minus the accruals rank. A total of 12, 14, 17 and 20 distinct securities can have been selected by each successive review. Unfilled target names also consume this budget. The fixed mapping makes ticker and security counts identical. A slot stays in cash if it cannot be filled.
- **E** starts from the snapshot’s reported year-over-year quarterly revenue growth. Beginning one month later it omits any held security with a downside score rank strictly below 30%. Such a sale is permanent for the portfolio year. Missing quote history temporarily removes eligibility. Other members of the original basket can regain eligibility. Remaining target weights stay at 1/12 each, so selling can leave considerable cash. A missed signal produces no retrospective order.

## Learning and verification

The [frozen coefficients](fit/ml14.json) fit the Phase 2 [ML14 objective](../phase2/ML.md) using standardized ridge regression with a penalty of 150. A training target is zero if the security matched or exceeded SPY over six months. Otherwise it is the negative squared difference between the two six-month cumulative returns. Higher predicted values therefore indicate less estimated downside. The output is used as a cross-sectional rank and is not a probability.

The training panel consists of 52,904 observations in 108 monthly cohorts, July 28, 2016 through June 27, 2025. Each feature date, entry, outcome maturity and outcome availability was strictly before January 1, 2026. The latest accepted maturity and availability were both December 31, 2025. The model excludes all 2026 and 2027 outcomes. Its 54 predictors, means, scale factors, intercept, coefficients and source hashes are in the JSON file. Reading the model checks its exact digest.

Run from the project root with the research environment active. The first command recomputes training in memory and requires byte equality if the fitted file exists. Neither command records paper decisions.

```sh
export OPENBLAS_NUM_THREADS=1
python -B -m forward27.signals
python -B -m unittest forward27.test_signals
```

The tests independently solve the ridge normal equations, exercise fabricated histories, validate inputs and lags, enforce permanent exits and quarterly trading budgets, and reproduce the four historical 2025 sets of selections, ranks and weights from previously archived monthly scores. They provide no new return evidence.

