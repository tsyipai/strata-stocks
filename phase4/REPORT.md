# Strata Phase 4 · What did selling and buying back add?

**Buying back recovered much of the return lost by selling.** Every one of the 30 re-entry rules beat its counterpart that sold and kept the proceeds in cash until year-end. All 30 had smaller peak-to-trough losses than a monthly reset of the original basket. None beat that reset on annualized return. The strongest recovery rule gave up just 0.05 percentage points per year and reduced the maximum loss by 10.43 points.

**Keep all seven 2027 portfolios unchanged.** None of the 200 strategies met all five targets. None demonstrated a statistically significant advantage over SPY or its matched control after correcting for the number of tests. The most useful follow-up is to test whether sampled news adds information beyond the returns of companies receiving coverage. We registered one candidate for research. This study places no orders and creates no new paper accounts.

[Interactive leaderboard](../Phase4.html) · [All 200 results](summary.csv) · [Yearly returns](annual.csv) · [Methods](README.md) · [Audit](AUDIT.md)

## The main comparisons

These are simulations from the last close of 2010 through the last close of 2025. The trading strategies pay 0.10% per dollar bought or sold. SPY and QQQ use adjusted closes before trading costs. The last five years overlap the full sample. The highest number in each column can come from a different portfolio.

| Portfolio | Annualized return | Worst decline | Sharpe | 2021–25 total |
|---|---:|---:|---:|---:|
| SPY | 13.95% | −33.72% | 0.85 | +95.39% |
| QQQ | 18.56% | −35.12% | 0.93 | +101.77% |
| Equal-weight momentum with monthly resets | 15.00% | −40.24% | 0.70 | +160.73% |
| 76 · Sell on a shock and return on relative strength | 14.95% | −29.82% | 0.80 | +151.76% |
| 144 · Recovery with gold | 18.05% | −32.67% | 0.88 | +233.62% |
| 163 · News tone and recent price strength | 17.75% | −37.68% | 0.84 | +137.78% |
| 194 · Defensive breadth and gold | 14.82% | −28.22% | 0.91 | +143.97% |

The median annualized return was 13.22%. At the standard cost, **75 of 200** beat SPY, **zero** beat QQQ and **120** beat their named controls. Over 2021–25, 147 beat SPY and 136 beat QQQ. This difference illustrates how much the date range matters. Of the 200, only one returned at least 18% per year, 13 lost less than 25% at worst, 11 beat SPY in at least ten years and none had a Sharpe above one. Higher trading costs left 33 ahead of SPY.

## Re-entry under a microscope

Trial 76 begins with the top 12 eligible momentum stocks at equal weights. At a monthly review it sells a position if the last 21 sessions lost more than 6% and short volatility exceeds 1.2 times the 126-session rate. Once that condition clears, it buys back only after beating both SPY and the industry median over 21 sessions. Trades execute at the next close. The industry constraint limits a basket to two stocks per historical industry.

| Same initial stock selection | Annualized return | Worst decline |
|---|---:|---:|
| Sell on the shock and stay out through year-end | 10.58% | −29.50% |
| Restore eligible positions on recovery | 14.95% | −29.82% |
| Keep the same total stock exposure as the recovery rule, spread evenly | 13.69% | −30.72% |
| Restore all eligible weights each month | 15.00% | −40.24% |

There were 86 discretionary return signals in trial 76. The trade volume averaged 3.27 times equity per year. At 0.50% per side its annualized return fell to 13.46%. Across the whole group, 28 of 30 beat a comparison that held exactly the same total stock allocation but spread it evenly among the eligible original names. See the [matched comparisons](exposure.csv).

Outside the main simulation, we tested the same 30 rules and controls with a fresh $10,000 start in each period. The [2010 and partial 2026 results](boundary.csv) show disagreement. In 2010 all 30 beat staying out, and zero beat the monthly reset. Through December 24, 2026, ten beat staying out and 15 beat the reset. Trial 76 gained 28.57% in that partial year, versus 29.32% with resets and 44.89% staying out after the shock. Other studies used some of these prices. Neither period counts as fresh prospective evidence.


## The only survivor of the combined stress test

[Trial 163](nomination.json) ranks stocks on momentum over the previous 12 months, excluding the most recent month. For stocks with archived coverage it adds 0.225 times the sum of two centered percentile ranks, one for sampled GDELT news tone and one for the latest 21-session return. It selects 12 names each December and returns eligible slots to equal weights monthly.

| Assumption | Trials ahead of SPY | Trial 163 annualized |
|---|---:|---:|
| Standard 0.10% per side | 75 | 17.75% |
| Higher cost of 0.50% | 33 | 16.58% |
| Zero recovery on flagged holdings | 71 | 16.52% |
| Hold direct NVIDIA and AMD allocations in cash | 7 | 16.30% |
| Omit both and charge 0.50% | 1 | 15.16% |
| Redistribute both weights to the remaining selected stocks | 12 | 16.75% |
| Redistribute both and charge 0.50% | 1 | 15.58% |

The leaderboard uses the worst gap versus SPY across the first five scenarios. The last two address cash drag. SPY retained its holdings throughout. The omitted companies were identified from earlier work. The tests do not establish how future leaders will behave.

Three follow-up checks help interpret that first-place finish.

1. **Source of return.** Keeping coverage and the price tilt while removing tone earned 17.05%. Keeping the tone tilt alone earned 13.58%. Ignoring both earned 15.00%. When we reassigned tone at random within the covered companies of each industry and date, 21 of 199 shuffles matched or beat the full strategy. That is a descriptive placebo check after selection. The news sample covered only 11 of 15 entry dates and fewer companies that subsequently left the index. See the [attribution runs](attribution.csv).
2. **Different dates.** Through December 24, 2026, the full strategy gained 25.97%, behind the 29.32% reset and 35.49% coverage-matched price strategy. In 2010 the archive contained no tone observations and the strategies coincided. These follow-ups increase uncertainty about the incremental value of tone.
3. **Price uncertainty.** Adding a full write-off of unresolved holdings to both exclusions and high costs left trial 163 and SPY at approximately 13.95% each. This deliberately extreme scenario predates a separate reconciliation. Verified endpoints for KSU and TEG later moved the base estimate to 17.79% and the combined omission and fee estimate to 15.20%. These are [separate estimates](reconciliation.csv). They leave the original ranking intact.

## All eight research questions

| Question | Ahead of matched control | Ahead of SPY | Interpretation |
|---|---:|---:|---|
| Data quality and coverage | 5 / 25 | 4 | Screening for data completeness often left profitable names out. |
| Reducing concentration | 25 / 30 | 24 | Alternative sizing often beat equal weights at the same basket size. |
| Selling and re-entry | 30 / 30 | 6 | Buying back helped relative to staying out. |
| Market regimes | 0 / 25 | 1 | All reduced the worst loss, at a cost to annualized growth. |
| Machine learning | 16 / 30 | 12 | Better forecasts did not consistently translate to better portfolio results. |
| Managing reserves | 19 / 20 | 12 | Funding reserves helped against cash earning zero. |
| Sampled news and filings | 5 / 20 | 10 | The most resilient trial came from this group. Coverage differs across companies. |
| Combined policies | 20 / 20 | 6 | The matched controls held idle cash with identical stock trades. |

Trial 144 had the highest growth among new strategies. It combined rank weights, a trend exit, a relative-strength re-entry rule and gold. Its average gold exposure was 23.07%. Gold added 1.16 percentage points of annualized return over cash but deepened the worst loss by 1.47 points. Trial 194 had the highest Sharpe among the 200. QQQ's was still higher.

## What the tests can establish

We fitted [30 forecasting policies](ML.md) across 450 annual cohorts with 90 additional market-state fits. Each fit used only outcomes that were available before that signal. Eleven policies improved forecast loss over their training baselines. The best dedicated ML portfolio returned 15.86% annually. Each of the 200 strategy accounts and 23 control accounts passed a separate reconstruction. The audit checked 841,379 daily balances, 40,140 reviews and 432,143 targets. The largest annual set contained 19 distinct names. A separate [stress audit](stress-verification.json) verified 1,400 annualized estimates and every rank.

The [data audit](quality/README.md) recovered complete price paths for 137 of 140 previously flagged Phase 3 holdings. Repeated positions count separately. The study kept the original selection features and training labels, including four suspect ARNC outcomes. We corrected the subsequent valuation calculations. Among Phase 4 trials there were 20 uncertain intervals and ten unfilled TEG orders. Additional evidence for 18 intervals improved the endpoint estimates. The two Broadcom intervals still need merger election data. The model may overcharge fees where a distributed package was sold and the successor purchased again. Adjusted prices remain subject to revisions. Taxes, bid-ask spreads that vary over time and execution delays are not modeled. Social-media history was too incomplete for a defensible test.

The two families of 200 paired annual comparisons failed the 5% Holm-adjusted significance threshold. With only 15 yearly observations and multiple earlier searches, an apparent winner could be a chance result. See the [evaluation contract](PROTOCOL.md) and [prospective test](PROSPECTIVE.md). No annual result in 2027 is known or assumed.
