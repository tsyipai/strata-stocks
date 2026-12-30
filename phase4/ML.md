# Phase 4 · Machine learning

The 30 policies produce **monthly stock rankings**. A high percentile favors holding a stock. A score of 0.8 places a candidate around the top fifth of stocks that month. It does not imply an 80% chance of profit. The [portfolio study](REPORT.md) tests the actual buy, sell and sizing rules after trading costs.

## Design and information available

The [design](models/design.json) fixes the model list, targets, scoring, runtime and source hashes before the full historical fit. It is a local reproducibility record. The prior campaigns had already used these years. This is exploratory walk-forward evidence, with no claim that these years were untouched during research.

- Fit 30 policies before each of 15 portfolio years. Refit at the December signal, then score the following 12 monthly signals including December, using each signal's own dated information. Trade execution is a separate step. Each fit uses at most 108 eligible signal months. The earliest six-month model has only six months of training history.
- Use the same [input panel](../phase2/inputs.py) as the previous study. Both the end of the forward holding period and the date the label became known must precede the fit. For combined targets this must hold for every component. Calculate relative targets inside that purged set. Missing stock outcomes remain missing. They can be more common for acquisitions or failures, which may bias the results.
- Use price ranks, dated financial statements, sector-relative differences and short-term reversal interactions. The [manifest](models/manifest.json) specifies the complete predictor sets. No news features, 2026 observations, paper results or account-level performance enter these fits. Data revisions, sector classification problems, adjusted prices and missing filings can still affect results.
- Use regularized linear and logistic models or small deterministic gradient-boosted trees. The standardization step for linear models uses only training records and weights. Each signal month gets equal initial weight. Some policies then give more weight to laggards, leaders, dips of more than 5% below the trailing 63-session high or stocks with above-median cash flow on both measures. These training decisions are recorded in the design. All definitions and estimator calls are in [ml.py](ml.py) and [the shared estimator library](../phase3/ml.py).

## Forecast families

| Policies | Question | Targets |
|---|---|---|
| m01–06 | Can a learned market state improve a shared model? | Three-month excess over SPY clipped to ±50 percentage points. Each gate uses a different future market condition as its training label. |
| m07–12 | Which entries have durable strength? | Sector leadership, beta-adjusted performance, compounding after losses, acceleration, cash flow emphasis and a conservative quantile of upside-capped performance. |
| m13–18 | Which positions have downside risk? | Lower tail, industry shortfall, repeated weakness, losses following gains, reversals and cubic penalty on losses worse than the cost of selling and buying back. |
| m19–24 | Which recovering positions might justify re-entry? | Rapid gains, market-relative rebounds, industry catch-up, gains in months two and three, profit above 0.20% round-trip friction and growth across successive holding periods. |
| m25–30 | How much risk might a stock justify? | Downside per risk unit, weakest rank, industry tail, volatility-scaled performance, consistent outperformance and double weighting on losses. |

Checkpoints are one, three and six months after entry as specified per model. A loss between these dates can be missed. These outcomes measure forecast quality. The portfolio simulator applies the actual trading costs separately.

## Regime experts

Each of m01–06 fits two stock models and one smaller market model. A shared pooled stock model serves as the simpler control. A market gate forecasts a **continuous score** for the next three monthly signals. The six scores are based on trend versus the 200-day moving average, VIX, inflation, industrial production weakness, recovery while below the prior high, and the share of stocks below their trend. These are market indicators, not official recession classifications.

The gate fits a ridge regression with **one observation per month** using 11 contemporary market features. For a historical training row, the third signal used for the gate target must precede both the three-month return endpoint and the fit cutoff. Each specialist fits the same future excess-return target. For a realized gate label g in [0, 1], their training weights are proportional to 0.1 + g and 1.1 − g. The forecast gate value, clipped to [0, 1], blends their predictions. The pooled comparison holds the stock features, return target and regularization constant and omits the regime tilt.

The market sample is small, the successive three-month labels overlap and hundreds of stock returns can share one market shock. Score counts are not independent sample sizes. A useful prediction of VIX or inflation need not improve a stock ranking.

## Evidence

We trained 450 annual policy models and scored 88,090 stock observations across 180 monthly signals. All 30 forecasts were available for every observation. Of 2,642,700 forecast and target pairs, 2,587,798 had outcomes available by December 31, 2025. The other 54,902 were excluded from error measurement. The final three months of each gate have no complete three-signal comparison, leaving 177 monthly comparisons per gate.

| Forecast family | Lower loss than training-only constant | Key observation |
|---|---:|---|
| Market experts | 0 of 6 | Three of six gates anticipated the market indicator better than its historical mean. Four stock models reduced error versus the pooled ridge by only 0.08–0.15%. |
| Stock selection | 3 of 6 | The conservative quantile forecast reduced loss by 1.43%. |
| Sell protection | 5 of 6 | The lower tail of one- and three-month returns showed the largest reduction in its own loss at 8.40%. |
| Re-entry | 1 of 6 | m22 anticipated the size of gains over months two and three with 1.69% less error. The four binary re-entry predictions all lagged their own baselines. |
| Sizing | 2 of 6 | The lower tail of relative industry performance showed a 4.76% improvement. |

Overall 11 of 30 beat their training-only constants across 2011–25 and 13 of 30 did so in the final five years. Five-year statistics include only forecasts made in portfolio years 2021–25 that had matured by the same cutoff. Use these differences as exploratory results. A predictable downside risk can coincide with higher expected returns. Cutting a risky position can still reduce portfolio performance.

The [diagnostics](models/diagnostics.csv) use squared error for continuous forecasts, Brier loss for binary events and pinball loss for quantiles. The baseline is the training mean or the matching training quantile, recalculated before each forecast year. Skill equals one minus the ratio of aggregate loss to baseline loss. Monthly rank correlation compares prediction order with observed target order when both vary. It was positive on average in 21 policies. These targets, loss functions and economic consequences differ by policy.

## Audit and reproduction

- [Training windows](models/training.csv) show the latest maturity and available date for every policy fit.
- [Gate forecasts](models/gates.csv) separate forecast time, known date, training-only baseline and achieved state. [Monthly diagnostics](models/reliability.csv) summarize the stock models.
- [Raw forecasts](models/predictions.parquet), [monthly percentiles](models/scores.parquet) and [shared stock model](models/pooled.parquet) support independent checks.
- Run `OPENBLAS_NUM_THREADS=1 .venv/bin/python -B -m unittest phase4.test_ml` from the project root. The tests alter future outcomes and predictors, delay labels, remove a future stock and solve gated model m01 in 2025 separately using weighted normal equations.
- Run `OPENBLAS_NUM_THREADS=1 .venv/bin/python -B -m phase4.ml` in the recorded runtime to replay every prediction and compare the resulting files with the stored bytes. Any divergence halts the run. Analysis uses the project's existing local data. No network, paper account changes or brokerage permissions are needed.

All six checks passed in the recorded runtime. A second full fit reproduced all stored files byte for byte.
