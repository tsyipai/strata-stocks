# Independent replay of the 150 trials

Run from the extracted `folio/` directory with the study's Python environment. The command reads the archive without updating either paper account or requesting new prices.

```sh
OPENBLAS_NUM_THREADS=1 python -B -m phase3.check
```

The optional `--through 0` checks inputs and learning alone. To check a partial run, specify the last completed trial number. A full replay also checks the paired comparisons and run manifest. Exceptions halt the audit. Keep the original archive when investigating any mismatch.

## Results

The [recorded audit](verification.json) passed all 150 trials and 10 controls. All 160 order paths were distinct. The independent replay reconstructed 603,680 daily balances, with a maximum absolute difference under $0.000000007. Across 23,085 reviews it checked 268,753 position intervals, including 2,876 ETF intervals. No account exceeded 20 distinct names in a portfolio year. Every entry filled. In the 150 trials, 140 intervals had unresolved prices. Across trials and controls the corresponding count was 151. Repeated exposure to the same quote across portfolios counts separately.

For 375 annual model fits, the checks cover 2,202,250 cross-sectional ranks and 2,159,127 outcomes paired with forecasts. The audit checked 2,280 quarterly baskets and 22,180 forecast-driven position sizes or trims directly. It reproduced 4,000 account summary fields and 300 paired tests and matched all 15 review checkpoints. Both paper mandates matched their original digests.

## Scope

1. **Integrity.** Verify the original 2027 seal and the separate B–G mandate and their recorded evidence before and after the audit. Verify source hashes, order fingerprints, control specifications and trial definitions. Check that no new trial reproduces another complete order path.
2. **Data.** The [historical checker](../phase2/check.py) independently reconstructs each eligible cohort from membership spells and 253 dated closes. It checks identity, filing and news lags, vintage economics, raw inputs, 54 predictors, as-of entry dates, realized outcomes and label availability. The later valuation repairs cannot make a stock eligible. They apply to positions after selection.
3. **Machine learning.** Recompute the training dates for every fit using the latest required outcome and publication time across its horizons. Restrict observations to the prior 108 eligible months, or fewer when history is short. Independently rebuild all 25 outcome definitions. Compare the training-only baseline for every fit, each monthly forecast rank, and loss versus the baseline both over the full test and from 2021. The [ML tests](test_ml.py) separately check for future data contamination.
4. **Order checks.** Reconstruct the cross-sectional selection scores and rerank candidates in ticker order from archived fields and validated prediction ranks. Check every selected stock against the permitted basket. For quarterly strategies, verify the entire stock selection, scores and weights. For the dedicated forecast-based sizing and trimming strategies, also recalculate weights from model scores. Check eligibility, industry and issuer caps and separate distinct security and ticker limits for every portfolio year. ETF positions count toward the 20-name limit. Check the identity and equal split of any defensive reserve, including the lagged 63- and 126-session leaders for rotating funds.
5. **Money and risk.** Reconstruct fund returns from split-adjusted closes and ex-date distributions. Check the [ETF data audit](etf/README.md) for comparisons with a second source. For stocks, reuse the independent historical tape reader to rebuild the daily path of each filled position, check missing quotes and separate successor holdings from cash settlements. Recalculate trading costs by solving the piecewise-linear trade budget for every rebalance. Independently roll four accounts through the study, tracking held securities, cash, turnover and costs. Recompute all annual returns, the base account's daily balances, benchmark returns and performance summaries.
6. **Inference.** For each trial compare the 15 annual return differences against SPY and against its named control. Independently count sign assignments reaching the observed sum via subset sums. Recalculate Holm corrections for each family of 150.

## Limits

This checks calculations against the supplied records. It cannot verify the accuracy of missing quotes or conclusively establish original publication times. The simulation and audit use common underlying price, membership, valuation and filing archives. The auditor validates the output of the trained models without independently retraining every model. The audit reconstructs the permitted stock baskets and examines recorded orders. Some position weights, trigger decisions and combinations still depend on the registered strategy implementation. No amount of replay makes previously studied market history an unseen test set.
