# Strata Phase 3 • Can we keep momentum returns while reducing losses?

**No trial met all four targets.** The 150 strategies produced one return above 18% annually, one drawdown below 25%, ten strategies beating SPY in over 65% of years, and no Sharpe ratio above 1. No comparison against SPY or a named control survived the correction for multiple testing.

The [seven prospective accounts](../forward27/README.md) were set up before this study. They are independent of these results. The original 2027 portfolio and both of its scheduled tasks remain frozen. The following figures describe historical simulations only.

## Where returns came from

| Portfolio | Annualized | Worst drawdown | Sharpe | Years above SPY | 2021–25 total |
|---|---:|---:|---:|---:|---:|
| 94 • Tilt momentum by profitability and valuation | 18.78% | −43.88% | 0.77 | 10 | +191.33% |
| 80 • Weight by rank and downside risk | 17.84% | −38.38% | 0.78 | 11 | +199.06% |
| 146 • Trend exits, recovery rule and gold | 17.61% | −26.97% | 0.93 | 7 | +183.84% |
| 143 • Minimum variance and short Treasuries | 16.00% | −28.15% | 0.92 | 8 | +136.47% |
| 140 • Persistent lag and breadth | 10.67% | −23.19% | 0.70 | 5 | +122.75% |
| Annual rank-weighted momentum from Phase 2 | 18.88% | −38.80% | 0.78 | 10 | +208.85% |
| Equal-weight momentum with monthly resets | 14.97% | −40.24% | 0.70 | 9 | +160.73% |
| SPY | 13.95% | −33.72% | 0.85 | — | +95.39% |
| QQQ | 18.56% | −35.12% | 0.93 | — | +101.77% |

The full period spans 2011 through 2025. The last five years are part of that period and have been studied previously. The simulations charge 0.10% on each dollar bought or sold. The two ETF benchmarks use adjusted closes before trading costs. The Sharpe calculation assumes zero cash yield. Negative drawdowns indicate peak-to-trough losses.

- **60 of 150** beat SPY, one beat QQQ and 45 beat their assigned controls. The median trial earned 13.49% annually. At 0.50% per dollar traded, just 20 beat SPY and none beat QQQ.
- In the final five years, 121 beat SPY, 116 beat QQQ and 139 beat the [original Strata rank blend](../study/REPORT.md) at +45.23%. The earlier blend used a separate starting account and earlier data conventions.
- Trial 94 led returns among the new strategies. Its higher trading costs, larger drawdown and lower net return compared with the existing annual rank-weighted rule give little reason to replace that simpler comparison.
- Trial 146 led the new strategies on Sharpe. QQQ's own Sharpe was slightly higher at 0.927 versus 0.925. Trial 146 lagged SPY in eight years and had a one-sided unadjusted p-value of 0.145 against SPY.

## Did selling help?

Twenty-four of the 30 dedicated selling policies reduced maximum drawdown. Only trial 18 increased return versus monthly equal-weight rebalancing, by 0.19 percentage points per year. It halved the allocation to companies with high asset growth and weak operating cash flow. The sample is too short to call that a dependable improvement.

In 23 of 30 cases, the sell rule beat a portfolio with the same monthly amount invested but spread evenly across the eligible original names. One example illustrates the distinction. Trial 22 sold underperformers while SPY was below trend. It earned 14.84% annually with a 28.50% worst decline, versus 14.47% and 28.57% at equal exposure. Keeping the usual weights earned 14.97% with a 40.24% drawdown. The biggest reduction in loss came from reducing the amount invested. [All matched exposure calculations](exposure.csv) are follow-up diagnostics.


## How much did gold matter?

Trial 146 started with 12 rank-weighted momentum stocks. At monthly reviews it removed a stock more than 5% below its 200-day mean and restored eligibility only after a recovery to more than 3% above it. It retained 30% of normal stock allocations when SPY was below trend and had no positive 21-session return. It moved released capital into GLD. Its average gold weight was 28.97%. Its annual traded volume was about 4.61 times account equity.

We then [replayed the identical stock orders](reserve.csv) with different reserve assets. These exploratory changes are outside the registered 150 trials.

| Reserve | Annualized | Worst drawdown | Sharpe | Annualized at 0.50% cost |
|---|---:|---:|---:|---:|
| Idle cash | 15.12% | −22.99% | 0.86 | 13.71% |
| BIL • Treasury bills | 15.42% | −22.50% | 0.88 | 13.31% |
| SHY • Short Treasuries | 15.44% | −22.99% | 0.88 | 13.33% |
| IEF • Intermediate Treasuries | 16.36% | −26.48% | 0.92 | 14.24% |
| TLT • Long Treasuries | 17.08% | −35.31% | 0.92 | 14.94% |
| GLD • Gold | 17.61% | −26.97% | 0.93 | 15.46% |

Gold added about 2.49 percentage points of annualized return over cash but deepened the worst loss by 3.98 points. Its timing mattered. For 2011–2015 the gold version returned 33.75% cumulatively and the cash version 54.95%. Over 2016–2020 those figures were 200.05% and 125.91%. Changing the reserve after seeing these results would introduce hindsight.

## Concentration, missing data and training

In the [issuer stress tests](STRESS.md), removing NVIDIA from direct holdings and keeping its allocations in cash reduced the number of SPY winners to nine. Removing AMD as well left just two, trials 89 and 143. Trial 143 still earned 15.58% annualized without both companies but only 12.76% when fees were also raised. SPY retained its original holdings throughout this comparison. The omissions reduce exposure and were chosen after studying the data.

The [25 machine learning policies](ML.md) use 375 annual fits, with 2,159,127 observable prediction outcomes. Eight models improved training-baseline forecast error and eight trading rules beat their controls. These are separate measures. The largest forecast improvement was 7.10% for the lower tail of market-adjusted returns. Trial 107 used that forecast to trim positions, earning 11.20% annually versus 14.97% for its control. The strongest dedicated ML return came from trial 104 at 16.38%, only 0.22 points above its annual control and with a deeper decline.

The [input audit](../phase2/survival.csv) found fewer usable observations for later removals from the S&P 500. The current study had 140 [uncertain intervals](flags.csv) in 255,577 trial selections. A total of 108 involved ARNC, often the same event repeated across portfolios. Base accounts can carry stale marks. Writing off uncertain positions reduced the number beating SPY to 49. Vendor revisions, incomplete merger data, sparse archived news and the inability to observe historical spreads remain material limitations.

## Decision

**Leave all 2027 policies unchanged.** The stronger lead for further investigation is whether the same stock trades can preserve more return when reserve capital is managed conservatively. Trial 143 is also worth following because its result depended less on two particular companies. Neither has earned promotion. Predeclare a future test with fixed rules, trade costs, equal-exposure comparisons and an independent prospective period before collecting results.

The [independent audit](AUDIT.md) replayed the 150 trials and ten controls. It checked 603,680 daily balances, 23,085 reviews, the 20-name limit and all 300 paired comparisons. Each comparison uses 15 annual return gaps and all 32,768 sign changes under a symmetry assumption. Holm correction is applied separately to each family of 150. Even the smallest raw p-value against SPY was 0.0696. These tests cannot remove the effect of previous studies using the same history. The [trial registry](summary.csv), [review journal](REVIEWS.md) and [reproduction guide](README.md) are available for inspection.

