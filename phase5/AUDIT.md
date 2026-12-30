# Phase 5 verification

**No strategy passed the registered historical support criteria.** The independent replay agrees with the saved rankings, order streams and account balances. This checks the arithmetic and timing of the 2011–2025 simulations. The same sample has been studied many times, and agreement does not establish a repeatable edge.

[Evaluation contract](PROTOCOL.md) · [Archive checks](verification.json) · [Stress checks](stress-verification.json) · [Published ranking](summary.csv)

## Results

| Scope | Checks and outcomes |
|---|---|
| Frozen 2027 accounts | The A, B–G and H–J mandate checks passed before and after the read-only account audit. |
| Historical inputs | 93,538 security-month rows, 192 signal months including training history, 54 normalized features and 363,563 available horizon labels checked. |
| Classifiers and combinations | 360 fitted classifier folds and 240 ensemble folds. Checked 3,523,600 scored probabilities and ranks, with 3,458,550 mature forecast and outcome pairs. These include multiple models on the same observations. |
| Registration | 63 locked sources and 277 unique order streams. All 250 trial orders differ from the 487 distinct paths in the Phase 2–4 registries. Some of the 27 controls are intentional repeats. All 25 checkpoints matched. |
| Accounts including controls | 49,860 reviews, 558,809 stock orders and 1,200 fund orders. The largest annual tally was 19 including funds. The maximum discrepancy across 1,045,121 daily balances was under $0.000000006. |
| Sales and reserves | 51,168 exits with explanations, 4,533 re-entries and 3,600 ETF reviews with identical stock targets and fills to their cash comparisons. The additional exposure test reproduced the 35 re-entry comparisons with the same target exposure spread across eligible composite slots. |
| Trial stress checks | 45,000 reviews, 1,750 annualized return checks and 250 ranks. The largest numerical difference was below 0.000000000000018 in decimal return. Removing NVIDIA and AMD changed 11,275 reviews. |
| Statistical inference | Recomputed 500 paired tests and separate Holm adjustments. No trial cleared 5% against SPY. Only #234 cleared 5% against its own comparator. |

Trial #41 was first by the smallest annualized gap to SPY across the five registered scenarios. Its annualized return after costs was 18.05% and the smallest gap was +1.52 percentage points. Its 37.68% drawdown and 0.85 Sharpe missed the risk criteria. Both Holm-adjusted probabilities were 1.0. There is no change to the paper mandates.

## What the verification does

1. **Reconstruct timing.** Check historical membership, inputs and label dates. Use the latest required entry, outcome, and availability date. Exclude any missing operand and the affected March 31, 2020 ARNC endpoint. Reconstruct each trailing window of at most 108 months using strictly prior observations.
2. **Check forecasts.** Rebuild the eight targets, baseline frequencies, monthly percentile ranks and paired Brier losses for the full sample and 2021–2025. Check equal-weight predictions directly. For adaptive weights, verify the simplex optimality condition on past, already forecast and resolved observations with equal monthly weight and the declared penalty. Check a cold start with no prior forecasts.
3. **Rebuild holdings.** Sort candidates by score with alphabetical ties. Reapply original-cohort, issuer, industry, symbol and security limits. Check ratings, filing references, economic triggers, exits, re-entry timing, reserve funds and weights. Recompute each order checksum before replay.
4. **Value accounts.** The earlier audit libraries independently reconstruct ETF paths and stock settlements. Each trade is funded after fees, with successor shares available for netting and cash proceeds retained. Rebuild net daily values, annual returns, benchmarks and account statistics. Compare the released annual and exception tables to the locked accounts.
5. **Stress and infer.** Reprice 0, 10 and 50 basis points per dollar traded, zero recovery on unresolved marks, and both omission methods at 10 and 50 basis points. For each benchmark, count all 32,768 subsets of annual gaps whose sums are nonpositive within the registered numerical tolerance. This is the one-sided paired sign-flip count. Correct separately within each family of 250. Interpretation assumes exchangeable annual signs under the null. The adjustment does not account for earlier phases or broader research choices.

## Limits

The raw research sources, corporate-action repairs and Phase 5 signal panel are shared inputs. The verifier independently checks key signal identities, missing news treatment and insider contributions. It does not reimplement every signal, refit each estimator, or independently establish every historical vendor publication time. [Form 4 verification](insiders/README.md) covers the filing archive. File digests provide local tamper detection.

The trial ledger has 49 unavailable entries left in cash and 77 unresolved position intervals. Across trials these repeat the same few events. The locked ledger keeps them visible. [The separate endpoint reconciliation](reconciliation.csv) reports additional evidence for 72 intervals and leaves five outstanding. Endpoint substitutions cannot establish the daily path or drawdown. The audit figures above refer to the locked ledger, which retains the original treatment.

## Run from the project root

Use the source workspace after the run archive and analysis tables have been created. Commands read the evidence and print results. No trading or network calls are required.

```sh
.venv/bin/python -B -m phase5.check
.venv/bin/python -B -m phase5.stress_check
.venv/bin/python -B -m unittest phase5.test_check
```

The first command accepts `--through 0` to check only inputs, training and forecasts. Positive values below 250 add controls and a trial prefix. The full run checks both inference families and all checkpoints. The stress verifier accepts `--self-test` for synthetic settlement, omission and ranking tests. The 12 unit and integration tests include deliberately altered dates, weights, comparisons, positions and ranks. Two table tests require the analysis outputs.
