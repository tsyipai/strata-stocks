# Phase 9 decision protocol · 30 December 2026

The question is whether point-in-time company information improves an annual portfolio of at most 20 stock selections. This research cannot change A–J. No trades. No 2026 results. US history and the benchmark portfolios have already been studied. This is retrospective evidence.

## Data and separation

Use December signal snapshots and the then-current S&P 500 universe. Allow two calendar days for an SEC filing. Observe price through the penultimate close and submit a single list per year before January. Rank within each December and issuer partition. No availability, subsequent listing status or forward return may enter a ranking. Reserve issuers with SHA256(issuer_id) interpreted as an integer modulo 10 in 0,1,2,3 for four separate transfer groups. Fit and select only on groups 4–9 combined. Unconfirmed identity changes remain a risk. Sectors come from dated evidence. Use a global fallback if fewer than three observations in a known sector. Unavailable observations contribute neutral ranks in composites. Require an observed core signal for each two-part rule. Ties use ticker ascending and only one class per issuer.

## Fixed register

E, Q, V, R use two parts core and one part confirmation. For each core, pair separately with 12–1 momentum, return on assets, low accruals, sales growth or low 126-day volatility, at 10 and 20 names. Higher percentile wins. For composites average available component ranks with neutral fills and require at least one observed input.

* E001–050. Earnings acceleration, year-over-year earnings change, mean of those two, acceleration with cash flow/assets, earnings change with margin.
* Q001–040. Revenue growth, revenue acceleration, profitability (ROA, margin, cash flow/assets), balance sheet (low leverage, high cash/assets, conservative asset growth).
* V001–040. Book, earnings, sales, operating cash flow relative to reported public float. These are stale valuation proxies, not current market capitalization or intrinsic value.
* R001–040. 12–1 momentum, six-month return, sector-relative 12–1 momentum, 12–1 sector median combined with own six-month momentum.
* C001–030. Each of earnings trend, profitability, value (average four ratios), 12–1 momentum and their equal mix. Equal weight at 10, 15 and 20, inverse 126-day volatility at 10 and 20 (floor 10%, missing 30%), equal 20 capped at four names per sector.
* M001–030. Each of ridge, logistic, random forest, histogram boosting and mean percentile ensemble with prices, financials and both at 10 and 20. Expanding training from 2010 through holding year minus two. Exclude unresolved labels.
* T001–020. Reapply each frozen E/Q/V/R/C winner to each of the four withheld issuer groups. Compare with SPY and prior controls. Shared dates and macro shocks limit independence.

## Execution and decisions

Buy at first January close. Carry dividends, settlement cash and inherited positions with no replacement picks. Unfilled slots remain idle. Liquidate at the last December close. Cash earns zero. Charge 10 bp per side on filled equity and repeat at 50 bp with unresolved exits written to zero. No taxes. Comparators are Phase 8 SPY, January-aligned J and staged 139 on aligned J with their own original execution and cost assumptions. Sharpe uses daily excess returns over the archived bill series and 252 sessions. Drawdown includes starting wealth.

Screen 2015–17 for the best five per family, suppressing exactly identical paths within family. Lock one per family on 2018–20. Both rounds prefer meeting all three base targets, then higher minimum of base and stress Sharpe, then higher base CAGR, then ascending ID. Save the choices before evaluating 2021–25. Report all tests including 2022. Require ≥16% net annual growth, ≤20% daily peak-to-trough loss and ≥0.90 Sharpe, stressed growth above SPY, base growth above all controls and positive lower 95% paired log-growth bounds with adjusted p < .05 against each control. Use 10,000 paired circular 12-month block samples and the centered maximum across 230 policies. For non-ML finalists require higher growth than SPY in at least three of four transfer partitions. ML remains exploratory without issuer transfer. No automatic deployment. Five years gives low statistical power.
