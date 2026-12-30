# Strata research campaign 01

**December 27, 2026 · Decision — keep the 2027 account frozen.** Four of 50 strategies beat both SPY and QQQ over 2021–2025 after costs. Three still beat SPY when the study was repeated with stricter filing data. None showed sufficiently reliable evidence for live deployment. The strongest ML result lost its advantage after corrections. The best simple strategy struggled in the earlier five years.

The 50 questions and selection rules were fixed before scoring the campaign. These five market years had already been inspected in previous research. This is exploratory historical evidence. The reserved prospective experiment has no results yet.

## Results for a $10,000 account

Each return covers five complete calendar years. The drawdown is the largest daily decline from a prior account high. The Sharpe ratio uses daily arithmetic returns and a zero cash rate. The first four rows are the only trials to beat SPY. The last column is a separate rerun using only SEC accessions with a second historical timestamp and matching issuer.

| Strategy | Return | Ending value | Drawdown | Sharpe | Return at 50 bps | Confirmed filings |
|---|---:|---:|---:|---:|---:|---:|
| 17 · Quarterly sales growth | +182.96% | $28,296 | −23.79% | 1.00 | +173.55% | +182.96% |
| 11 · Momentum excluding the last month | +167.06% | $26,706 | −33.31% | 0.86 | +158.13% | +167.06% |
| 48 · Momentum with a trend switch | +158.12% | $25,812 | −33.31% | 0.85 | +149.59% | +158.12% |
| 04 · Combine forecast levels | +151.18% | $25,118 | −26.40% | 0.94 | +143.21% | +89.63% |
| SPY | +95.39% | $19,539 | −24.50% | 0.87 | — | — |
| QQQ | +101.77% | $20,177 | −35.12% | 0.73 | — | — |
| Original Strata rank blend | +45.23% | $14,523 | −30.22% | 0.47 | +40.15% | +20.62% |
| Earlier Strata ensemble | +32.23% | $13,223 | −34.17% | 0.39 | — | — |
| Prior year's ten leaders | +74.11% | $17,411 | −21.69% | 0.73 | — | — |

The median trial earned 49.93%. At 50 basis points the same four led the ETFs. SPY and QQQ are adjusted buy-and-hold references with no simulated transaction fees. For additional perspective, buying and holding AAPL, MSFT or NVDA over these same dates returned 110.47%, 126.60% and 1,332.59%, respectively. Nvidia also suffered a 66.34% drawdown. These familiar names are hindsight comparisons. No selection rule gets advance knowledge of future leaders.

[Every trial](results.csv) · [Annual returns, fees and cutoffs](annual.csv) · [3,010 positions](holdings.csv) · [All benchmarks](references.csv) · [Filing replay and alternative picks](confirmed.csv) · [Five research reviews](REVIEWS.md)

## How much confidence is warranted?

- The primary comparison flips the signs of the five paired annual differences from SPY and recomputes the mean for all 32 combinations. It assumes independent sign symmetry, an uncertain assumption across market regimes. Trial 04 beat SPY every year. Its unadjusted one-sided p-value was 0.03125, the smallest possible. Across 50 comparisons even this result cannot clear the first 5% Holm threshold of 0.001. All adjusted p-values were 1.00 in both the SPY family and the separately adjusted named-control family.
- Each trial used 10,000 reproducible random five-year paths matched by size, industry limit and weighting method. Seven groups share draws within each group. These random portfolios sample eligible issuers first and choose a share class second. They do not reproduce timing, retention or correlation preferences. In the standard 12-stock group, the median return was 61.00% and the 95th percentile was 114.67%. Only 6, 23, 45 and 61 paths equaled or exceeded trials 17, 11, 48 and 04, respectively. This describes unusually good selections in one market history. Ten thousand random draws do not supply ten thousand independent market histories.
- All four stayed above SPY when [omitting any single year](omit_year.csv) or substituting SPY for the largest single contributor once. None did when substituting SPY for each year's biggest positive contributor. That severe stress test reduced results to 83.18%, 94.04%, 89.16% and 68.64%, respectively. The contributor is selected with hindsight by starting weight times gross excess return, then the engine trades SPY instead at the same weight and recalculates costs. These are diagnostics, never executable signals.
- Only 04 met the [exploratory checklist](SCREEN.md), added after the first batch. Sales growth beat SPY in just three years. Momentum and its timing variant both had lower Sharpe than SPY. The timing strategy changed its orders relative to momentum only in 2023 and gave up 3.66 percentage points that year.

## Why the original blend struggled

The original model predicted the probability of beating SPY, the optimistic 80th percentile of total return and expected worst drawdown. It ranked each independently and placed 50% of the weight on probability and 25% on each remaining rank. This makes a tiny spread in estimated probabilities occupy the same range of ranks as a wide spread. Before the 2021 holding year, the cross-sectional standard deviation of raw probabilities was about 5.4 percentage points. After calibration it was about 0.1 point. Converting those narrow differences to ranks still allocated half of the ranking score to them.

Trial 04 added the calibrated probability and the upside estimate, then subtracted the expected drawdown, all expressed as decimals. This preserves distance and also changes the effective weighting. The score has no interpretation as an expected return. Only 13 of the original 60 positions survived. Using raw probabilities instead earned 83.14% in trial 10. Omitting the probability term from the rank blend earned about 93.1% in trial 03. The old fixed December 2020 fit returned 77.19%. Together these tests implicate both ranking and refitting. They cannot identify a single cause.

The classifier did improve on a baseline that always predicted its training sample's win rate. Pooled Brier error was 0.230866 versus 0.240680 across 2,467 observed forecasts. The improvement remained between 0.009009 and 0.010237 under [all 65,536 possible assignments](../recovery/REPORT.md) of the 16 missing binary outcomes. Average forecast accuracy and top-12 portfolio performance answer different questions.

## What changed when the data changed?

The [15-year audit](../evidence/README.md) covers 180 mature monthly cohorts from December 2010 through November 2025. Of 90,556 security-months, 88,090 had a full trailing price history, 87,143 had a usable annual return and 86,945 had complete drawdown paths. Among eligible issuers, one-year outcomes were missing for 14.78% of those leaving the index versus 0.60% of continuing issuers. Future membership was used only to diagnose attrition. The resulting bias has an unknown direction and size.

**Statement timing matters.** Ten monthly rows preceded a later recorded SEC filing or acceptance date. Six were in the sealed 2027 training sample. None fell on the five annual test signal dates. The corrected policy uses the latest available timestamp plus two days, excludes conflicting issuers and superseded reports, and rebuilds prior-year operands. The confirmed policy also excludes accessions without a second timestamp. These checks change other rows as percentiles are recalculated. The effect cannot be attributed to ten records alone.

Reproducing the original three models first matched all 2,483 annual candidate scores. [Two independent data policies](../evidence/REFIT.md) then reduced trial 04 to 70.60% and 89.63%. They replaced 22 and 17 of its 60 annual positions. The original rank blend fell to 16.39% and 20.62%. Across all 50 rules the confirmed-data rerun changed 741 selections in 38 trials. Six now beat SPY, but only 11, 17 and 48 did so in both versions. New winners in the rerun are also exploratory. No thresholds or rule weights were adjusted. The two data policies are sensitivity checks on the same questions, outside the original registry.

**The sales growth result also needs caution.** All 60 selections were supported by dated quarterly USD amounts with matching concepts in the same filing. The figures had been published 11–91 days earlier. Extreme growth can reflect a depressed denominator. Carnival's sales rose from $31 million to $546 million and its stock subsequently lost about 60%. See the [filing-level audit](../checks/SALES_GROWTH.md).

**Exits remain incomplete.** Of 2,483 forecasts, 2,455 had observed returns and 12 documented settlements. For terminal values the simulator carried 13 stale prices and assumed total losses for three failed banks. Three stale marks reached trial portfolios. Substituting [conditional recovered valuations](../recovery/CAMPAIGN.md) changed trial 18 from 61.86% to 60.86%, trial 20 from 68.43% to 68.84% and trial 25 from 37.11% to 34.14%. None crossed SPY. Of the 10,000 standard random paths, 2,793 included a stale mark. The original sensitivities also apply zero and 150% of stale terminal values. The three bank recoveries and some dividends remain uncertain. A separate research overlay identifies 15 additional mature examples for later research and withholds 12 Duke Realty cases for missing dividends. No supplemental outcome entered an earlier fit.

**Earlier years tell a different story.** In [2016–2020](../checks/EARLIER.md), SPY earned 101.99% and QQQ 192.64%. Sales growth returned 29.33%, momentum 96.60%, forecast levels 100.01% and the trend switch 102.28%. The latter beat SPY by just $29.31 per $10,000 and fell behind at 50 bps. All four had deeper drawdowns than SPY. Those earlier observations contributed to later training or calibration. The forecast model used raw probabilities before 2020. Thirty-four candidate returns were missing. This is a check across periods, not independent confirmation.

## Simulation and training

Annual selection uses the historical S&P 500 roster and dated issuer identities. Each signal uses the penultimate December session, with fills at the next close. The five-year account runs from December 31, 2020 to December 31, 2025. Each trial holds 8–20 securities, usually 12 equal weights, with one security per issuer and typically two per historical industry. All holdings at the horizon are marked to market. The account charges 10 bps per dollar bought or sold, including initial purchases, with no extra liquidation at the end. Dividends and splits use adjusted prices. Cash earns zero. Taxes, bid-ask variation, market impact and fractional-share execution limits are omitted.

Annual fits use up to 108 monthly cohorts of earlier one-year outcomes. Both outcome end and availability must precede the signal. For a 2021 decision, the last eligible end was November 30, 2020. Probability calibration uses the three most recent eligible annual forecast sets. Overlapping monthly outcomes cannot be counted as independent years. The baseline uses 105 features. Price, statement, valuation, news, macro, missingness, sampling and weighting changes were tested with LightGBM. The next ten models used ridge, Huber, logistic regression, random forests, boosted ranks, LambdaRank, conditional quantiles, a top-quintile classifier and a rank ensemble. The remaining trials used existing forecasts, direct rules or different portfolio construction. The 50 trials are distinct portfolios, not 50 unrelated model families.

The independent accounting audit reproduced all 250 decisions and 3,010 positions, with maximum daily account disagreement below $0.000001. The probability-only control netted the FB-to-META rename by security ID. The earlier ticker ledger overstated resulting transaction volume and ended $1.30 lower per $10,000. Original ledger files are preserved.

Archived news is a sparse monthly GDELT sample beginning in 2014, with a 48-hour delay. Only 46,283 security-months have a tone observation. The X feed has no reliable 15-year archive and is excluded from training. Four macro series passed the release check. Historical rosters, prices, merger terms and issuer mappings remain reconstructions. These results cannot establish a bias-free history.

## Next decisions in priority order

1. Preserve the sealed 2027 experiment as a prospective record of the original model. Annotate the six conflicts when interpreting its eventual results. Do not change the picks, training, deadlines, paper balance or scheduled jobs in response to this study.
2. For the next research version, verify the dated original filing headers for ABT, PCLN and CRM and eliminate ambiguous records before training. Check field revisions, original units and stability across random seeds. Complete the [exit repair queue](../evidence/repair_queue.csv), beginning with delisted and reorganized firms. Validate dividends, cash components and bankrupt recoveries.
3. If a future paper comparison is warranted after those repairs, pre-register an independent shadow test of the simple sales growth and momentum rules against both ETFs, keeping the annual cap and costs. Preserve failed variants and predeclare the horizon. Never replace the frozen account or restart the evaluation clock in response to returns. No shadow test was started.
4. Archive source timestamps and first-seen versions prospectively, including article and social identifiers where permitted. Keep unaudited text out of selection. Seek a sufficiently long untouched horizon or independent market sample before drawing performance conclusions.

[Reproduction and resume guide](README.md) · [Original 50 hypotheses](../campaign/plan.json) · [Registry](../campaign/runs/research-01/)
