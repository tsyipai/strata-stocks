# Strata Phase 6 · Can cash protect a portfolio without reducing growth?

[Interactive explorer](Results.html) · [300-trial table](Trials.csv) · [Study design](DESIGN.md) · [Trial registry](results/registry.json) · [Statistical tests](results/inference.json)

**Keep the current rules.** The finalist reduced broad-market drawdown by 30.30% in the final period. Its annual return fell by 3.82 percentage points. Historical portfolio J saw only 9.94% less drawdown and lost 4.57 points of annual growth. No trial met the three economic targets for J. All ten 2027 paper portfolios remain unchanged.

## What was tested

Each trial adjusts the fraction invested in a portfolio, leaving the rest in Treasury bills. The economic goals require at least a 20% relative reduction in the worst daily peak-to-trough loss, at least the baseline compound annual growth rate (CAGR) and a higher daily excess Sharpe ratio. The research uses 11,595 daily US trading sessions, 552 monthly decisions and 300 distinct exposure histories. The 1980–2025 test uses a broad market proxy. The 2011–2025 comparison uses that market, SPY and a historical stock strategy. It does not reconstruct the 2027 stock roster back to 1980.

The [engine](engine.py) observes a signal at the penultimate close and changes exposure one trading session later at the final close. Equity and bill holdings drift daily between monthly decisions. Each comparison starts with $10,000 already invested. Fees of 0.10% apply to dollars of equity bought or sold, including adjustments for drift. Target weights use post-fee capital. No leverage, borrowing, short selling, taxes or final liquidation. No new stock selections.

| Family | Count | Question | 1980–99 nominee |
|---|---:|---|---:|
| Market regime | 60 | Should price trend, momentum or industry breadth reduce risk? | 51 |
| Warnings | 60 | Do volatility, drawdown, the yield curve, credit or VIX signal trouble? | 91 |
| Recovery | 50 | Which exit and re-entry combinations avoid both selloffs and late returns? | 132 |
| Calibration | 40 | Does scaling exposure with learned loss probabilities help? | 206 |
| Allocation | 50 | Do volatility targets offset the cost of holding cash? | 222 |
| Combinations | 40 | Do blends and slower re-entry reduce timing errors? | 277 |

The [rules](rules.py) specify every threshold. A preliminary duplicate exposure check prompted a 10 percentage point cap on gradual monthly increases before returns were evaluated. All registered full histories are distinct. Rules can still behave similarly or coincide for shorter periods.

## Selection and main results

[1980–1999](results/development.csv) produced no candidate meeting both the growth and drawdown requirements. The predetermined fallback took the highest excess Sharpe ratio in each family. [2000–2010](results/validation.csv) produced two qualifying nominees. [Trial 277](results/finalist.json) had the higher Sharpe. Its identity was locked before the final-period economic comparison. It allocates 20% to a 252-session trend rule that reduces exposure to 70% below the average. The remaining 80% targets 8% volatility using the past 21 sessions, with a 50% floor and 100% ceiling. It can increase exposure immediately.

| 2011–2025 | Net CAGR | Worst drawdown | Sharpe | $10,000 became |
|---|---:|---:|---:|---:|
| [US market](results/us.csv) | 13.93% | −34.20% | 0.742 | $70,701 |
| US market, fixed 80% | 11.51% | −27.90% | 0.740 | $51,251 |
| US market, trial 277 | 10.11% | −23.83% | 0.748 | $42,399 |
| [SPY](results/spy.csv) | 13.95% | −33.72% | 0.763 | $70,887 |
| SPY, trial 277 | 10.13% | −23.46% | 0.772 | $42,496 |
| [Historical J](results/J.csv) | 14.95% | −29.82% | 0.723 | $80,842 |
| Historical J, fixed 80% | 12.38% | −24.25% | 0.719 | $57,567 |
| Historical J, trial 277 | 10.38% | −26.85% | 0.662 | $43,985 |

Trial 277 averaged 73.78% equity exposure. Its broad-market CAGR fell to 9.42% at 0.50% fees or 9.67% with zero interest on cash at ordinary fees. The fully invested benchmark pays no overlay fees. Across the [full historical window](results/history.csv), market growth fell from 12.15% to 10.24% while drawdown fell from 54.57% to 34.33%. This full period includes selection data.

### Five historical stress windows

Each [crisis window](results/crises.csv) starts from a fresh $10,000 peak. The columns show daily maximum drawdown and total return over the window. Windows are descriptive, identified with hindsight and include recovery periods.

| Years | Market drop | Trial 277 drop | Market return | Trial 277 return |
|---|---:|---:|---:|---:|
| 1987 | −33.11% | −20.85% | +1.55% | +9.25% |
| 2000–02 | −49.23% | −28.69% | −37.64% | −19.99% |
| 2007–09 | −54.57% | −34.33% | −13.64% | −3.71% |
| 2020 | −34.20% | −23.83% | +24.32% | +10.19% |
| 2022 | −25.48% | −14.94% | −19.96% | −11.13% |

For the main US market test, target exposure of 75% or less counted as an alert. Trial 277 caught 19 of 25 overlapping decline windows and raised 83 false alerts in 178 scorable decisions. In 22 months the market gained at least 5% while equity exposure was at most 75%. The strategy participated only partially in those gains. The missed-rally counts refer to the underlying portfolio in each table. Warning labels always refer to the broad market. The final two monthly decisions have economic returns but lack complete forecast labels.

### Two recovery rules worth tracking

Trials 139 and 140 were the **only two** to meet the broad market and SPY point targets in the final screen. They were identified by looking across the test results. Neither was the locked finalist. A 21-session loss of at least 6% cuts equity to 20% or 60% respectively. Once that trigger clears, restoration requires positive 63-session momentum and 21-session volatility below 126-session volatility. Both missed six strong US rally months.

| Trial | US CAGR | US drop | Historical J CAGR | J drop |
|---|---:|---:|---:|---:|
| 139 | 14.31% | −20.31% | 14.84% | −23.80% |
| 140 | 14.19% | −25.58% | 14.97% | −24.16% |

Trial 139 fell short on J growth. Trial 140 reduced J drawdown by only 18.97%. Across 1980–2025 both underperformed the full market's CAGR. The centered 300-rule bootstrap gave p = 0.992 for the largest observed market growth advantage. Neither result justifies replacing the existing strategy.

[Follow-up diagnostics](diagnostics.csv) recreated the three rules using SPY prices from the prior project for signal generation. Recovery targets matched the original market-derived targets in all 180 final-period months. Delaying signals one month left both rules with a 34.20% market drawdown and cut CAGR to 12.35% and 13.20%. At trial 277's average weight, a constant allocation returned 10.75% with a 25.89% drawdown. This constant weight uses hindsight. The corresponding historical J allocation returned 11.56% with a 22.47% drawdown. These checks explain sensitivity and cannot change the selection.

## Forecasting and uncertainty

The [forecast test](results/forecast.csv) predicts a daily market close at least 10% below the execution close in the next three months. Five regularized logistic models use price trends, realized volatility, industry breadth, credit conditions and a mixed set. Each has four probability versions, giving 20 distinct forecasts and two sizing rules per forecast. The baseline uses the past training event rate. This market-wide target differs from the earlier individual-stock loss target.

[Annual training logs](results/folds.csv) cover 1970–2025. Each annual fit uses up to 180 earlier months of fully known labels. Calibration uses up to 120 earlier matured walk-forward predictions. The raw probability, intercept adjustment, regularized logistic transformation and isotonic regression are specified in [learn.py](learn.py). Missing predictors use training medians only and constant columns drop out. The forecast table uses a separate 25% probability alert. The sizing rules begin reducing exposure at 10% probability.

The largest observed final-period Brier error reduction was 4.90% for the trend model with isotonic calibration. Its adjusted interval ranged from −7.82% to +17.47%. It improved error during three of five named windows but flagged only six of 25 final-period decline windows at the probability threshold. No forecast passed the adjusted test. A crash spanning multiple months can create multiple positive labels.

[Uncertainty calculations](inference.py) use 10,000 paired circular samples of 12 consecutive months. Each resampled block retains the original daily paths and fees. For trial 277, the broad market's 95% interval for relative drawdown reduction was 24.67% to 41.54%. The interval for the annualized log-growth difference was −5.84 to −1.03 log percentage points. For J these were 1.72% to 37.82% and −6.50 to −1.72 points. These are conditional intervals using existing forecasts. They do not rerun model selection. The centered maximum-growth test covers 300 trials. Brier intervals apply a Bonferroni adjustment for 20 forecasts. Only a few crisis episodes, serial dependence and previous work on these years limit confidence. Fresh forward observations are essential.

## Data, assumptions and verification

* [US market and Treasury bills](market/README.md) come from the free Kenneth French Data Library daily and monthly factors. Market returns add the daily market excess return to the daily risk-free rate. All 11,595 session dates reconcile with the historical exchange calendar. The daily market series had 0.9917 correlation with 4,528 matched SPY returns. Compounded daily values differ from the separately published monthly figures by 4.29 basis points on average. Bill returns are rounded daily accruals. They earn interest after allocation and are excluded as standalone predictive features.
* [Breadth](breadth/README.md) measures the fraction of 12 value-weighted industries with positive trailing performance. Apply 21 additional sessions of lag. Of 9,504 industry-month comparisons, 43 differed by over 20 basis points from the published monthly file. Preserve the daily archive.
* [Yield curve, credit and VIX](context/README.md) come from FRED and Cboe. Pair observations on the same day, then lag them by 7–21 calendar days. The Treasury proxy uses the ten-year yield minus a three-month discount bill rate. Corporate spreads use Baa minus Aaa and enter in February 1986. Use only modern VIX observations from October 2003, first applied in November. Missing standalone warnings keep full exposure.
* [Historical J and SPY](reference.json) use 3,772 paired returns from archived Phase 4 trial 76 and adjusted SPY closes. All 180 review boundaries and 15 annual returns reconcile. J already includes trading fees and has no unresolved or unfilled positions. The synthetic overlay adds only the external resizing cost. Its results do not establish how an actual basket liquidation would execute.
* These archives were obtained retrospectively. The timing rules exclude future returns, but historical adjustments, unrecorded corrections, publication delays and a research index that cannot be purchased directly remain limitations. The French files are from the October 2026 CRSP vintage. The sample ends in December 2025. Free research access does not establish commercial redistribution rights. The private package omits raw downloads, temporary caches, credentials, other account files and schedulers.

## Offline reproduction

Unzip the research package, change into its `folio` directory and use Python 3.12 on Linux x86-64 with the pinned [requirements](requirements.txt). In the original project use the existing virtual environment. To reproduce the full pipeline, run

```sh
python -B -m phase6.pipeline
```

It checks the sources and simulator, retrains models, verifies immutable checkpoints, runs 300 trials, computes the statistical comparisons, checks forecast timing, reruns the extra diagnostics and builds the explorer and trial table. No network access or account update is needed. Optional raw-cache and earlier-project comparisons skip when those inputs are absent. In the full workspace, `python -B -m phase6.references` independently rebuilds the compact J and SPY tape. Market checks use the original price archive when present and the retained SPY series otherwise.

To stop at the registered design or locked candidate in a clean research copy, use `python -B -m phase6.research --through register` or `python -B -m phase6.research --through select`. The next run replays earlier stages and verifies bytes before continuing. Changing a source or an output creates a conflict. Preserve the delivered folder and use a separate copy for new research.

The [primary output inventory](results/checksums.json) covers the frozen run. CSV ratios are fractions except source yields and VIX, which use percentage units. Drawdown fields store positive loss magnitudes. Positive relief means smaller declines. The files with suffix `-returns.parquet` preserve all monthly net returns. Their columns use 0 for full exposure and −1 for the fixed 80% allocation. The explorer uses month-end values for its charts and daily drawdowns for its statistics. The pack does not schedule or initiate future simulations or trading.
