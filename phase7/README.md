# Strata Phase 7 · Selling and recovery

[Interactive comparison](Results.html) · [All results](Trials.csv) · [Test plan](DESIGN.md) · [Selection record](results/selection.json) · [Final assessment](results/assessment.json)

**Keep monthly 139 and 140 as research benchmarks.** Daily decisions lost to monthly on net annual growth in all 24 matched US comparisons. Weekly decisions won 12 of 24. No modification met the full advancement test on both the US market and historical J. None of the ten frozen 2027 portfolios or their schedules changed. This study only resizes existing equity and bill positions. The annual stock limit stays intact.

## Cost of reacting sooner

Each row changes **only the decision frequency** for the indicated parent. Returns include bill interest and 0.10% charged on the equity dollars changed. The US series is the value-weighted Fama/French research benchmark. Drawdown is the greatest daily loss from an earlier high. The growth rate is geometric.

| US, 2011–25 | Net annual growth | Drawdown | Excess Sharpe | Turnover / year | $10,000 became | Missed rallies |
|---|---:|---:|---:|---:|---:|---:|
| Fully invested | 13.93% | −34.20% | 0.742 | 0.00× | $70,701 | 0 / 26 |
| 139 monthly | 14.31% | −20.31% | 0.906 | 0.54× | $74,340 | 6 |
| 139 weekly | 11.55% | −19.19% | 0.818 | 1.10× | $51,507 | 9 |
| 139 daily | 10.61% | −18.47% | 0.763 | 2.02× | $45,392 | 10 |
| 140 monthly | 14.19% | −25.58% | 0.841 | 0.28× | $73,141 | 6 |
| 140 weekly | 12.84% | −25.99% | 0.807 | 0.59× | $61,198 | 9 |
| 140 daily | 12.40% | −25.79% | 0.785 | 1.11× | $57,744 | 9 |

A missed rally means the underlying gained at least 5% in a month and average daily equity exposure was at most 75%. A rule still participates partially. The underlying defines its own rallies. Excess Sharpe uses daily returns less bill accruals, multiplied by the square root of 252 after dividing by sample standard deviation.

[Attribution](results/attribution.csv) explains why. Relative to monthly 139, daily 139 lost 10.90 annual log percentage points when stocks matched or beat bills, saved 7.76 points when stocks lagged bills and lost 0.15 more to fees. Fees explain about 4.5% of the net log-growth gap. Equity averaged 84.2% versus 91.1% monthly. At 0.50% fees the daily CAGR fell to 9.72%. A one-session additional delay reduced it to 10.10% at ordinary fees. Rebalancing only on target changes produced 10.50%. The decomposition is descriptive, calculated after selection. Its log units add exactly and differ from CAGR differences.

## What partial sales and faster buying changed

[Matched effects](results/effects.csv) hold the other choices constant. The 24 comparisons per sale type are two parents × three frequencies × four recoveries. They share a single market history.

* Both partial and staged sales improved annual growth in 22 of 24 US comparisons each. For 139, staging saved 0.73 percentage points of average drawdown and gained 0.52 points of annual growth versus direct sales. For 140, the respective changes were 0.13 and 0.25 points. This includes daily and weekly strategies with weak starting returns.
* **Monthly 139 with staged sales** was the only tested overlay to meet all three goals relative to fully invested J. Historical J grew 15.08% annually with a 23.84% maximum loss, versus 14.95% and 29.82% unscaled. Its relative loss reduction was 20.04%, barely clearing 20%. It slightly worsened the original J drawdown of 23.80% and lowered US annual growth to 14.05% from 14.31%. This is an exploratory result discovered during review. The adjusted search test gave p = 0.838 on J. Retain it for future independent evaluation only.
* The short trend rule improved daily 139 from 10.61% growth to 12.47% but increased drawdown from 18.47% to 25.00%. The five-day rebound rule missed only two strong months, with a 32.53% drawdown. Weekly 140 with staged selling and short recovery grew 14.12% with 25.99% drawdown, close to its monthly parent's 14.19% and 25.58%.
* The [machine learning test](LEARNING.md) used 92 annual logistic fits and separate fast and slow targets. Fast forecast error increased 4.52% versus historical rates. Slow error decreased 0.18%. Both were worse in 2020. Adding the two-risk filter to direct daily 139 produced 11.03% growth and 23.13% drawdown. The two monthly ML controls exactly matched their originals during 2011–25.

### Sudden shocks and prolonged declines

[Stress windows](results/crises.csv) use the continuous US history, with daily peaks rebased for each window. The last two columns count sessions after the underlying's deepest drawdown until the target first returned to 100%. A strategy may subsequently sell again. A trough is visible only in hindsight.

| Window | Full market return | Monthly 139 | Daily 139 | Daily 139 fast | Daily wait | Fast wait |
|---|---:|---:|---:|---:|---:|---:|
| 1987 | +1.55% | +2.78% | +24.38% | −1.31% | 31 | 5 |
| 2000–02 | −37.64% | −33.72% | −29.34% | −40.61% | 20 | 4 |
| 2007–09 | −13.64% | +14.39% | +10.75% | −2.78% | 28 | 7 |
| 2020 | +24.32% | +20.70% | +21.19% | +33.59% | 47 | 12 |
| 2022 | −19.96% | −7.85% | −16.27% | −29.05% | 41 | 3 |

In 2020 faster recovery captured a 6.72% return in the first 21 sessions after the low versus 4.85% under daily 139 and 25.13% fully invested. In 2022 it captured 7.48% versus 2.19% and 10.20%, yet lost much more over the entire year. A good result after the true low can hide costly earlier false starts.

## How broadly did the results hold?

| Annual growth | Full equity | Monthly 139 | Weekly 139 | Daily 139 | Monthly 140 | Weekly 140 | Daily 140 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Historical J | 14.95% | 14.84% | 11.94% | 11.44% | 14.97% | 13.53% | 13.30% |
| SPY | 13.95% | 14.29% | 11.50% | 10.49% | 14.18% | 12.82% | 12.34% |
| EFA | 6.56% | 6.19% | 3.79% | 2.37% | 6.44% | 5.26% | 4.57% |
| EEM | 3.15% | 2.94% | 0.43% | 0.08% | 3.17% | 1.92% | 1.80% |
| US 1980–2025 | 12.15% | 11.95% | 9.94% | 11.22% | 12.11% | 11.15% | 11.83% |
| [US 2021–25](results/last-five.csv) | 13.28% | 16.50% | 13.26% | 10.54% | 14.97% | 13.39% | 12.04% |

The first four comparisons cover 2011–25. SPY and historical J share the US signals. International ETFs supply separate price histories and use their own local signals. Risks are correlated, both funds survived the period and choosing them today can introduce bias. Over the full US history no variant met the three economic goals. The last five years are a subset of the final test.

## Selection and inference

The [test plan](DESIGN.md) was saved before computing strategy returns. It specifies 72 rules including two originals plus six ML variants excluded from selection. The [registry](results/registry.json) records all 78 rules. All 78 scheduled US policies were distinct over 1980–2025. There are 76 distinct overlay return histories in the final US period. The fully invested control is separate.

1. [Development](results/development.csv) covered 1980–99. None of the changes passed all three economic targets. The predefined fallback nominated the highest-Sharpe variant in each frequency and trial group. The [nominees](results/proposals.json) for both trials were monthly partial with split re-entry, weekly staged with split re-entry and daily direct with original recovery.
2. In [validation](results/validation.csv) over 2000–10 the daily variant alone in each trio met all three targets. Those two variants were saved before scoring any 2011–25 strategy performance.
3. The economic requirements were growth at least equal to the unscaled portfolio, at least 20% relative reduction in maximum daily loss from peak and higher annualized excess Sharpe on both US and J. A change also needed higher growth with no worse loss than its monthly parent. [Neither finalist passed](results/assessment.json). Trials 139 and 140 were chosen after reviewing prior Phase 6 results on these same years. The test cannot establish an unbiased out-of-sample advantage.
4. The [intervals](results/intervals.csv) use 10,000 paired circular 12-month blocks. The daily-minus-monthly US CAGR differences were −3.70 and −1.79 percentage points. The respective 97.5% intervals were [−6.50, −1.14] and [−3.22, −0.48] points. Drawdown relief intervals include zero for both. The adjustment covers two finalists within a metric and sleeve. The [centered maximum-mean test](results/search.json) compares 70 log-growth differences with their own parents, giving p = 0.888 in the US. These methods retain original trading paths, condition on fitted models and do not repeat earlier searches. Few independent crises and changing regimes limit precision.

## Execution, data and reproduction

The [rules](rules.py) update target equity shares. An active exit overrides any recovery. Scheduled rebalancing can still trade to correct drift at an unchanged target. For example, after a price decline an unchanged 60% target may require buying shares. The [accounting engine](engine.py) executes a signal observed at close t at close t+1. The first affected daily return at t+2 includes the fee. Weekly signals skip closed Thursdays. Monthly signals use the actual penultimate session, with some uncertainty around unscheduled closures. Every evaluation starts at $10,000 in equity with a charge to resize to the carried target. No tax, liquidation or extra slippage beyond the stated fees. Dollar fees cumulate along each path. The cost, one-session delay and target-change-only scenarios are separate sensitivities.

* [Daily returns](data/daily.csv) and [source receipts](data/market.json) come from the October 2026 vintage of the [French Data Library](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html) retained in Phase 6. The US market adds the published excess market return and bill rate. Only market history feeds the signals. Rounded bill accruals apply after allocation. The study period covers 11,595 trading sessions. Daily data back to 1926 provide training history. The index is retrospective and its live publication lag may exceed one session. A tradable proxy would require a separate forward test.
* [SPY and historical J](data/reference.json) contain 3,772 paired daily returns. J is the Phase 4 trial 76 reconstruction with underlying trading costs retained. Resizing the basket as a single asset approximates execution. This is separate from the actual 2027 book. [Original replay](results/replay.json) verifies monthly returns from Phase 6 on each available sleeve. Daily SPY ratios match the [archived prices](data/spy.csv).
* [International prices and dividend checks](international/README.md) cover 5,535 sessions per fund, with no missing-session fills. EFA and EEM use 2010 for state initialization and prior prices for indicators. Historical adjustments can change. Free research access does not establish redistribution or commercial rights.
* The [input manifest](inputs.json) includes all primary inputs, the design and archived controls. [Daily forecasts](results/forecasts.csv), [training windows](results/folds.csv), [probability scores](results/forecast-scores.csv) and [outputs](results/checksums.json) are retained. Orders CSV dates identify the first affected return. Blank cells mean no scheduled trade. A repeated weight means a scheduled rebalance. Daily Parquet and monthly CSV values are simple decimal returns. Positive drawdown columns record loss magnitudes. In the effects file a negative drawdown change is an improvement.
* A single-column test revealed a pandas read-only array during verification. Explicitly copying the trade mask fixed it. A deprecated weekday attribute was updated too. Rerunning left the original selections and all numerical output files byte-identical. The source and selection digests reflect those code edits.

Open **Results.html** directly in a browser. To reproduce the full run from the extracted **folio** directory with Python 3.12 and [pinned dependencies](requirements.txt), run the following command.

```sh
python -B -m phase7.pipeline
```

All 18 tests and the calculations run offline with dependencies installed. The pipeline refuses to overwrite conflicting archives. For a new build on a different platform, use a fresh copy containing the source, design, inputs and subdirectories data and international, leaving out results, Trials.csv and Results.html. Small floating-point or Parquet version differences can change byte hashes. No live credentials or paper modules are required.
