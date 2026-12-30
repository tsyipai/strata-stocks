# Phase 9 · Financial statements and annual selection

[Interactive report](Results.html) · [Protocol](DESIGN.md) · [250 tests](Trials.csv) · [Six decisions](results/assessment.csv) · [Uncertainty](results/inference.csv)

**No strategy qualified.** From 2021 through 2025, 45 of 230 tested policies grew faster than SPY. None met all three economic targets of 16% annual growth, at most 20% drawdown and a Sharpe ratio of at least 0.90. No policy established an advantage against SPY after accounting for the 230 comparisons. All ten 2027 paper portfolios remain separate.

| Preselected rule or reference | Annual growth | Max loss from peak | Excess Sharpe | 2022 | Stress growth | Transfer wins vs SPY |
|---|---:|---:|---:|---:|---:|---:|
| E039 · Acceleration and cash flow with low volatility | 10.02% | 13.09% | 0.545 | −0.75% | 9.14% | 0/4 |
| Q024 · Profitability with ROA | 6.62% | 32.49% | 0.259 | −21.14% | 5.77% | 1/4 |
| V040 · Cash flow / public float with low volatility | 16.23% | 14.49% | 0.893 | +11.52% | 15.32% | 1/4 |
| R030 · Sector-relative momentum with low volatility | 10.77% | 22.91% | 0.543 | −12.60% | 9.90% | 1/4 |
| C007 · Ten profitable companies, equal weight | 7.74% | 30.55% | 0.315 | −18.75% | 6.88% | 2/4 |
| M015 · Financial random forest | 14.14% | 27.00% | 0.624 | −15.32% | 13.23% | — |
| SPY | 14.34% | 24.50% | 0.680 | −18.18% | — | — |
| Aligned J | 21.02% | 29.56% | 0.785 | −8.43% | — | — |
| Staged 139 on aligned J | 21.33% | 23.80% | 0.866 | −7.22% | — | — |

## What to take from V040

V040 ranked stocks using two parts operating cash flow relative to reported public float and one part low trailing volatility. It selected 20 at equal weight. Growth exceeded SPY by 1.90 percentage points per year with a smaller drawdown, but the paired 95% interval on annual log growth relative to SPY ran from −6.18 to +11.32 percentage points. The 230-way adjusted p-value was 0.9979. The four separate issuer groups returned 8.75%, 11.13%, 15.04% and 9.22% annually. SPY returned 14.34%.

Two of its 100 orders lacked executable prices. GPS in 2021 and MRO in 2024 each left 5% idle that year. As an additional, deliberately extreme sensitivity after scoring, subtract each affected year's idle weight from its annual net return and compound again. Growth falls to 14.35%. This describes exposure to missing information. It is not an estimate of either company's outcome.

E015 had the highest retrospective growth at 33.31%, alongside a 27.29% drawdown. It was outside the six locked finalists. Selecting it from the evaluation window would reuse the evidence. The selected ML model had a five-year mean annual outperformance AUC of 0.478. None of the 30 ML portfolios beat SPY. See the [models](ml/README.md), [training windows](results/folds.csv) and [diagnostics](results/forecasts.csv).

## Research trail

* [Financial pipeline](finance/README.md) and [monthly coverage](finance/coverage.csv). Membership changes with time. Match by dated identity and filing accession. Check the availability of comparative figures and amendments before replay. Delay each confirmed filing by two calendar days. Of 91,021 membership rows, 89,513 had a confirmed filing, and only 51,447 had all 15 ratios. Public float had median age 420 days. These ratios cannot establish intrinsic value.
* [Price pipeline](prices/README.md). Of 8,045 December member observations, 196 had no executable entry, 37 filled positions ended with uncertain values and three required a prior-close proxy. Reconstructed archives can contain revisions. Full price paths and unresolved exits are significant limitations. In the main 2021–25 comparison, 128 of 17,375 selection slots stayed idle because of missing entries. No invested position there required a stress write-off.
* [Development](results/development.csv), [validation](results/validation.csv) and [locked decisions](results/locked.json). Select on about 60% of issuers. Keep the other four groups out of model training and the selection process. Each transfer re-ranks within one withheld group. Shared economic events, earlier research on US stocks and reconstructed issuer IDs limit independence.
* [Execution](sim.py) and [annual results](results/annual.csv). Entry budgets include commissions, with 10 basis points each way on purchases and liquidation of remaining equity. Stress uses 50 basis points each way and zero terminal value for unresolved invested positions. Annual fees are fractions of opening capital. Unfilled entries accrue no fees or yield. The first January return consists only of the entry charge. The reference series use the full year with their original execution assumptions. J and staged 139 invest in a different basket and have access to the wider universe.
* [Inference](inference.py). Reuse the same 10,000 paired 12-month circular block draws for all policies. Report pointwise intervals and one-sided maximum-adjusted p-values separately for each reference. Only five test years are available. The bootstrap conditions on observed strategies and cannot account for earlier phases or undiscovered data errors.
* [Ranking audit](test_policies.py). A post-run check identified an exact percentile tie resolved incorrectly by floating-point noise. We now round final scores to 13 decimals before ticker order. Replaying the protocol retained the exact pre-2021 lock. Only E036 changed among the 250 evaluation paths.

## Offline replay

The private Phase 9 archive contains the dated inputs, [input hashes](inputs.json), picks, daily returns and controls. GitHub omits licensed market inputs, the filing archive, model matrices and individual holdings. For a clean replay from the directory containing the complete phase9 package, use Python 3.12 with [these versions](requirements.txt) and one BLAS thread.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -B phase9/finance/build.py --replay
python -B -m phase9.run freeze
python -B -m phase9.run assess
python -B -m phase9.report
python -B -m unittest discover -s phase9 -t .
```

The freeze step refuses changed choices. The assessment repeats selection before reading the final period into the scoring engine. Daily controls come from the Phase 8 snapshots using [controls()](website.py). The public dashboard uses the separate read-only status exporter in the full Strata workspace. The research replay requires neither the paper ledgers nor the network.
