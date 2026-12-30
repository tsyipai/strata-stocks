# What the 250 experiments showed

**Keep the ten paper accounts as designed.** News and momentum led this search, but the apparent benefit of news weakened in the most recent five years. Of 250 strategies, 34 beat SPY over the full period, 15 beat it at higher costs, and none beat QQQ. No strategy cleared the registered risk and statistical requirements. The existing H versus I comparison is the most useful way to learn whether news tone adds value on new observations.

[Interactive results](../Phase5.html) · [Every trial](summary.csv) · [Five-year comparisons](periods.csv) · [Rules](PROTOCOL.md) · [Audit](AUDIT.md) · [Paper accounts](../next27/README.md)

## Where the returns came from

These are **simulated annualized returns** from the last close of 2010 through the last close of 2025. The five-year columns also show annualized returns. The drawdown column measures the largest daily peak-to-trough loss over 15 years. Equity strategies pay 0.10% of dollars traded on each side. Passive funds use adjusted returns before trading fees.

| Policy | 2011–15 | 2016–20 | 2021–25 | Full period | Drawdown |
|---|---:|---:|---:|---:|---:|
| #41 · momentum, one-month strength and tone | 14.61% | 21.11% | 18.50% | **18.05%** | −37.68% |
| Same coverage and prices without tone | 13.15% | 14.69% | **20.99%** | 16.23% | −37.74% |
| #79 · industry-relative strength and confirming tone | 16.81% | 21.10% | 16.76% | **18.21%** | −37.68% |
| Same industry signal without tone | 14.96% | 16.69% | **18.08%** | 16.57% | −37.08% |
| SPY | 12.43% | 15.10% | 14.34% | 13.95% | −33.72% |
| QQQ | 16.85% | 23.96% | 15.07% | 18.56% | −35.12% |

**#41 had the strongest result under stress.** It ranked a stock by its price momentum from roughly 12 months ago to one month ago. For covered stocks it added 0.18 times the centered rank of the latest 21-session return and 0.26 times the centered tone rank. Twelve equal target slots were reviewed monthly. On $10,000 it ended at $120,438, including $1,452 in trading costs. It finished ahead of SPY in 11 of 15 years. Raising costs to 0.50% per side reduced annualized growth to 16.88%. Raising costs and leaving direct allocations to NVIDIA and AMD in cash reduced it to 15.47%, still 1.52 percentage points above SPY. Its Sharpe ratio of 0.85 was close to SPY's 0.85, with a deeper decline.

**#79 produced the highest return.** It used a stock's one-month advantage over its industry median and applied the tone adjustment only when tone and longer momentum ranks agreed on direction. The return fell to 17.02% at higher costs. Both leaders trailed their no-tone counterparts over 2021–25. Their five-year returns beat SPY and QQQ during this period, but that comparison alone cannot identify the benefit of tone.

The [coverage record](news-coverage.csv) shows why a 15-year headline can mislead. Just 3,440 of 7,325 eligible formation observations had sampled GDELT tone. The first four December formations had none. #41 and its matched control made identical picks during those years. Later coverage is sampled on individual dates and can miss relevant stories or match the wrong issuer. The present-day RSS and Stocktwits collection has no role in these historical results.

## What helped in each group

A win here means higher compound growth than the group's own comparator. All the experiments share much of the same data. Win counts are descriptive. The median difference is in annual percentage points over 2011–25.

| Test | Trials | Wins over 15 years | Wins in 2021–25 | Median difference |
|---|---:|---:|---:|---:|
| Earnings plus insider reports | 40 | 7 | 12 | −1.82 |
| Sampled news tone | 40 | 22 | 7 | +0.27 |
| Machine learning and ensembles | 40 | 11 | 11 | −1.10 |
| Selling and buying back | 35 | 34 | 29 | +1.61 |
| Diversification and weighting | 30 | 24 | 17 | +0.49 |
| Market warning rules | 25 | 1 | 7 | −1.70 |
| ETF reserves by economic conditions | 20 | 16 | 14 | +0.28 |
| Removing, reducing or delaying inputs | 20 | 19 | 20 | +2.35 |

[All three five-year blocks by group](group-comparison.csv) · [Control returns](controls.csv) · [Annual returns](annual.csv)

**Selling.** Allowing repurchases beat leaving an exited position in cash in 34 of 35 cases. But only four beat holding the original composite at its regular monthly weights. The best, #146, earned 9.45% annually versus 8.55% for the composite and 13.95% for SPY. In a separate check, 31 beat distributing the same stock exposure uniformly across eligible holdings. The median selection advantage was 0.93 percentage points. Part of the apparent benefit came from restoring market exposure. [Matched exposure results](exposure.csv)

**Machine learning.** The system actually trained 360 logistic regression and boosted tree models in historical annual windows, with 240 additional forecasts from model combinations. Predictors included timed price, financial, news and [SEC Form 4](insiders/README.md) data. Labels had to be available before training. Fifteen of 40 forecasting policies improved probability error relative to their training-only event rates, including all ten downside models. Adding disclosures to the base logistic model worsened forecast error on all eight tasks. None of the ten downside trading rules beat equal-weight momentum. Their median drawdown improved by 9.75 points, while growth fell by 6.44 points per year. Predicting risk and deciding when to sell require separate evaluation. [Training details and calibration](ML.md)

**Combining signals.** The composite assigned fixed weights to momentum, earnings growth, cash profitability, tone and insider balance. It earned only 8.55% per year against simple momentum at 15.00%. A better result relative to that weak starting point is a low bar. The only adjusted result below 5% against its own comparator came from removing the two financial inputs at 16 stocks. Trial #234 gained 4.78 points versus its control (adjusted p = 0.0381) and earned 13.73%, still below SPY. This finding is specific to the tested combination.

## How much confidence to place in this

- All 250 unique policies and 27 controls were fixed before pricing. A duplicate screening step replaced a redundant news cutoff with a ten-day half-life before any trial results were calculated. All losses and 25 reviews remain available. The same history informed earlier research. Testing new rules on it introduces selection bias even with correct model clocks.
- No paired comparison against SPY passed at 5%. #41 had an unadjusted one-sided p-value of 0.0879 versus SPY and 0.1230 versus the no-tone comparator. Both adjusted values were 1.00. The adjustment covers 250 trials per comparison, with no correction for earlier studies. Fifteen annual observations provide limited power.
- The annual cap was 20 selected names including ETFs. The maximum observed was 19. A ticker change can make this higher than the initial number of slots. Inherited corporate distributions can create holdings between reviews. No taxes, whole-share constraint, execution delays or market impact were modeled beyond trading costs.
- The locked ledger leaves 49 unavailable entries in cash and flags 77 unresolved holding periods across repeated positions. [Separate settlement evidence](reconciliation.csv) resolves 72 end values for TEG and KSU. Five repeated intervals remain across BRCM and VTR. The largest change to any full-period annualized return was under 0.045 percentage points. The alternative endpoints cannot establish daily drawdowns. [Flagged positions](flags.csv)
- Evaluate H and I on identical dates with identical fees, and compare J with SPY and the existing momentum portfolios. H and J use the earlier Phase 4 rules. None of these 250 historical policies replaced a paper account. One future year will still offer limited evidence.
