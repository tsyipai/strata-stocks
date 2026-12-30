# Strata • What did we learn from 100 portfolio experiments?

**Keep the 2027 account frozen.** The highest return came from putting more money into the leaders of an annual momentum basket. The best risk-adjusted result came from a model that sold growth stocks with high forecast downside. Neither meets the combined return and risk objectives. No trial demonstrated outperformance after correcting for the 100 comparisons.

The [interactive study](../Phase2.html) shows every trade, exit reason, account curve and review. For the underlying numbers, see [all 100 results](summary.csv), [yearly returns](annual.csv), [controls](controls.csv) and the [strategy guide](STRATEGIES.md).

## What did selling change?

Seventeen of the first 20 rules reduced the worst loss relative to monthly weight resets. **All 20 reduced annualized return.** Each began with the same 12 momentum stocks. An exit left the slot in cash through the portfolio year.

| Approach | Annualized return | Worst drawdown | Average invested at reviews | 2021–25 total |
|---|---:|---:|---:|---:|
| Annual momentum, no interim trading | 16.16% | −39.13% | 100% | +166.84% |
| Original basket, monthly weight resets | 14.97% | −40.24% | 99% | +160.73% |
| 4 • Protect a gain | 13.90% | −40.66% | 89% | +134.63% |
| 6 • Break below 200-day average | 10.91% | −29.44% | 58% | +103.46% |
| 20 • Two warning signals | 9.56% | −26.77% | 54% | +93.54% |
| 39 • Avoid forecast laggards | 3.85% | −17.47% | 22% | +28.80% |
| 84 • Halve exposure on broad market stress | 14.82% | −31.42% | 93% | +163.29% |

**Cash explains much of the protection.** A supplementary calculation kept each rule’s equity exposure at every review but spread that money equally across the original eligible basket. Selling below the 200-day average returned 10.91% versus 9.27% with the same proportion of the account in cash. The worst drawdowns were close at 29.44% and 29.87%. Fourteen of 20 rules beat their [equal-exposure comparisons](matched_cash.csv), and six had shallower drawdowns. This diagnostic was added after the main study.

**Replacements put capital back to work.** In all five pairs with identical entries and exit triggers, filling available slots raised returns and deepened drawdowns. For a drop below median momentum, the sequence was 12.43% with empty slots, 13.86% with replacements and 14.97% without exits. All five pairs lagged their no-exit controls. Only four replacement advantages survived writing off every unresolved holding. See [the paired numbers and publications](STRATEGIES.md).

Trial 90 offers a separate lead. Replacing growth stocks when sales contracted earned 12.44% versus 11.56% for the monthly growth reset. It lost 48.76% at its worst, compared with 45.95% for the control. This comparison changes both the exit and the replacement decision.


## Best return, best risk-adjusted result and benchmarks

Each account spans the 15 portfolio years 2011–2025, from the December 31, 2010 close. Returns include 0.10% per dollar of stock bought or sold. SPY and QQQ are adjusted buy-and-hold references before trading fees. The rightmost column covers five years of the same continuous account. The annualized Sharpe ratios use daily returns and a zero cash rate.

| Portfolio | Annualized return | Worst drawdown | Sharpe | 2021–25 total |
|---|---:|---:|---:|---:|
| 63 • Rank-weighted momentum | 18.88% | −38.80% | 0.78 | +208.85% |
| 56 • Eight momentum stocks | 18.43% | −41.60% | 0.76 | +200.75% |
| 28 • Cash flow yield and low accruals | 17.23% | −44.07% | 0.79 | +144.40% |
| 49 • ML downside exits on growth | 10.63% | −18.96% | 1.10 | +56.86% |
| SPY | 13.95% | −33.72% | 0.85 | +95.39% |
| QQQ | 18.56% | −35.12% | 0.93 | +101.77% |

Over 15 years, 18 trials beat SPY, one beat QQQ, and 15 beat their own controls. With costs at 0.50% per side, 13 beat SPY and none beat QQQ. No trial combined 18% or higher annualized return, less than 25% drawdown, Sharpe above 1 and more than 65% of years ahead of SPY.

Over 2021–2025, 54 beat SPY, 53 beat QQQ, and 81 beat the [original Strata blend](../study/REPORT.md) at +45.23%. The earlier ensemble gained 32.23%, the prior year's ten leaders gained 74.11%, and the original blend refitted on [confirmed filings](../evidence/REFIT.md) gained 20.62%. Those earlier accounts started from cash and used their own historical data policies. These comparisons are descriptive. The last five years have already informed previous research.

### How dependent was trial 63 on a few winners?

The rule selects 12 stocks by trailing 252-session price strength excluding the most recent 21 sessions. It allocates 12/78 to the highest rank, then 11/78, down to 1/78. It trades once per year. It beat SPY in 10 years and QQQ in six. Its simulated $10,000 grew to $133,827 against $94,565 with equal weights. Its annualized return fell to 18.03% at higher costs and to 18.68% in a separate write-off of its unresolved 2020 ARNC mark.

In a [leave-one-issuer-out diagnostic](concentration.csv), we held each omitted issuer's slots in cash, with trading costs recalculated. NVIDIA was the largest influence. Removing its seven years reduced growth to 14.63% against 13.41% for equal weights. Removing AMD instead reduced growth to 16.12%. The weighting advantage persisted in all 141 individual omissions, but the headline return depended on concentrated winners. These checks use hindsight and supply no trading rule.

Among 10,000 [random annual 12-slot portfolios](RANDOM.md), the median grew 10.85% annually. Trial 63 reached the 99.99th percentile. The random comparison matches the opportunity set, review cadence, slot count and trading restrictions. The random portfolios use equal weights and their own purchases. The percentile cannot establish the value of rank weighting.


## What did machine learning add?

Twenty [forecast models](ML.md) produced 297 annual fits from 54 dated predictors. Three models with 12-month targets used momentum for 2011 because they lacked enough completed history. Classifiers, regressions and quantile models learned from up to 108 prior monthly cohorts. A filing, outcome end and outcome availability date must be in the past before an observation can train a December model. The prediction panel updates monthly while fitted parameters stay fixed for a year.

Five forecasts reduced their prediction error relative to a constant calculated on training data. None of the 20 dedicated ML trading rules beat its named control over 15 years. For example, the six-month bottom-quintile classifier cut probability error by 1.54%. Repeatedly excluding the bottom 40% by that forecast left trial 39 invested just 22% on average. It earned 3.85% per year. A comparison with the same cash allocation earned 3.77%.

Trial 49 sold growth holdings with a poor forecast for squared six-month underperformance relative to SPY. Its Sharpe of 1.10 led the study. At 41% average equity exposure it earned 10.63% with a worst loss of 18.96%. An exposure-matched basket earned 9.10% with a worst loss of 21.83%. The ordinary growth reset earned 11.56% with a worst loss of 45.95%. The forecast itself failed to beat its baseline loss. These results justify a closer look at risk management.

## Data quality and uncertainty

- **Membership bias remains measurable.** Of 90,556 historical S&P 500 constituent stock-months on the 180 test dates, 88,090 qualified. [Membership spells that ended by 2025](survival.csv) qualified 92.38% of the time versus 99.08% for the rest. Among mature 12-month outcomes, 96.19% versus 99.87% were usable. Departures include acquisitions, ticker changes and removals. The split is retrospective and never enters a signal.
- **The valuation repair changed real losses.** We added 2,060 daily marks, resolving 49 of 113 previously flagged intervals in the earlier frequency study. One 2017 FTR return moved from −39.61% to −84.07%. [The overlay](quality/README.md) affects only the value of selected positions. The new 100 trials include 77 [unresolved holding intervals](flags.csv) among 108,704 selections, including 41 in ARNC. One CTXS order could not fill. Cash is left idle if an entry is unavailable. The base calculation carries stale values, which may overstate realizable proceeds. An extreme write-off sensitivity illustrates the uncertainty. Both approaches can miss economic losses or recoveries.
- **Historical context is incomplete.** Confirmed filings use a minimum two-day lag and vintage economic releases use conservative dates. Sampled GDELT tone covers 45,449 eligible observations. The news archive begins in 2014, covers one day per month and can misidentify issuers. We used no reconstructed X posts. Retrospective vendor adjustments and missing records can still distort the historical information set.
- **Inference is limited.** Questions and order fingerprints were locked before pricing the trial accounts. We had already examined earlier studies and model error statistics on the same history. Each trial is paired with SPY and its own control across 15 annual net returns. The one-sided tests compare the sum of annual differences under all 32,768 sign assignments. Holm adjustment is applied separately to the two families of 100 tests. Trial 63 had raw p-values of 0.0669 against SPY and 0.0155 against equal weights. Both adjusted values were 1.00. The tests assume sign symmetry and exchangeability under the null. Market dependence, the short series, earlier research on these years and overlapping forecast horizons all constrain inference. No results from 2026 or 2027 were scored.

## Recommendation for a future paper study

Keep annual equal-weight momentum as the reference. For a separate prospective study, predeclare two questions before a new observation arrives. Can rank weighting improve net returns at acceptable drawdown relative to the same equal-weight stocks? Can trial 49 reduce growth-portfolio drawdowns relative to an identical cash allocation while preserving return? Log all orders, rejected trades, prices and exit reasons as they occur. Track both ETFs and realistic cash yield alongside the existing zero-cash convention. Report failures as well as successes and hold the parameters fixed.

**No candidate is promoted.** The [independent replay](verification.json) checked 115 accounts, 13,290 decisions, 122,146 selections and 433,895 daily balances. The largest dollar discrepancy was under $0.000000005. Across controls and trials there were 90 unresolved intervals. A replay checks the accounting against available records. It cannot establish that missing historical data are harmless or that the approach will work in future markets. No account, order, job or schedule was created or changed for 2027.

