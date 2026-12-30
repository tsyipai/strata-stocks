# When did more chances to buy and sell help?

**Use annual selection as the research baseline.** Over 2011–2025, none of nine strategies improved its compounded return by rotating monthly or quarterly on a schedule that spread new names across the year. Two improved with a midyear review. Neither improvement survived higher costs. The strongest reason to keep monitoring monthly was to manage the size of losses.

For the interactive results, open **Trading-frequency.html**, or choose **Trading frequency** in Strata. The [strategy guide](STRATEGIES.md) explains each rule and its investment rationale.

## The last five complete years

The figures are cumulative simulated returns after charging 0.10% on each dollar bought or sold. Each column uses the same stock ranking rule and a different review schedule. SPY gained **95.39%** and QQQ gained **101.77%** before trading fees.

| Strategy | Annual | Twice a year | Quarterly | Monthly |
|---|---:|---:|---:|---:|
| Sales growth | 182.96% | 110.02% | 99.65% | 68.69% |
| Momentum | 167.06% | 123.34% | 134.21% | 131.58% |
| Dual momentum | 167.06% | 116.61% | 119.98% | 135.83% |
| Momentum with market trend switch | 158.12% | 115.58% | 114.45% | 98.58% |
| Value and momentum | 138.47% | 146.49% | 123.41% | 140.55% |
| Growth and momentum | 102.55% | 132.46% | 109.08% | 90.67% |
| Book value relative to public float | 70.69% | 74.30% | 81.63% | 81.32% |
| Low volatility | 70.50% | 57.82% | 43.86% | 51.51% |
| Return on assets | 21.17% | 37.45% | 45.17% | 36.99% |

The extra opportunities helped three of nine strategies at monthly frequency, three quarterly and four twice a year. Monthly value and profitability improved but still trailed both ETFs. The dual momentum rule requires positive trailing returns on top of the relative ranking. It made the same annual selections as ordinary momentum, so these rows are not independent evidence.

**Value plus momentum** was a notable recent alternative. Twice-yearly reviews produced 146.49% with a 24.04% drawdown, versus 138.47% and 24.00% annually. Its longer history was weaker. Over 15 years it returned 301.76% twice yearly versus 365.41% annually. Growth plus momentum also improved with a midyear review, but one 2023 price history for Hess was incomplete. Marking that holding down to zero reduced the recent twice-yearly result to 112.24%.

## Why the results changed

Costs explain only some of the difference. Monthly momentum averaged trading volume equal to 415% of account value per year, versus 170% annually, counting both sides of trades. The $10,000 accounts incurred $301 and $124 in fees, respectively, over the five years. Even at zero fees monthly momentum earned 136.44% versus 169.34% annually. Across 15 years, only the book-value strategy improved on its annual equivalent with monthly rotation at zero cost.

The positions tell a more specific story. In 2025, the annual sales-growth strategy held Micron all year. Its gain contributed about **20.0 percentage points** to the account's return. The monthly strategy trimmed or added to maintain equal weights and sold Micron on September 30. Micron contributed **7.6 points** there. In 2024 the monthly rule added Super Micro Computer on March 28 and removed it on October 31. Its losses cost 10.18 points of the year's opening account value. The annual rule never bought it that year. These are realized contribution differences. A specific sale's impact cannot be isolated without specifying how the proceeds are reinvested. See [individual contributions and fees](results/attribution.csv).

## Different ways to use a monthly review

For momentum, an annual account and five monthly policies produced these results. The 15-year interval is continuous. The five-year account starts afresh at the end of 2020.

| Policy | 2021–25 total | 2021–25 at 0.50% cost | 2011–25 annualized | 15-year worst drawdown |
|---|---:|---:|---:|---:|
| Annual selection | 167.06% | 158.13% | 16.28% | −39.13% |
| Monthly, pace new names | 131.58% | 113.13% | 13.65% | −36.39% |
| Monthly, allow all eight new names immediately | 153.78% | 126.49% | 15.93% | −36.82% |
| Monthly, favor holdings still in the top 24 | 171.80% | 150.69% | 14.08% | −36.81% |
| Monthly, restore weights on the original list | 160.93% | 148.16% | 14.98% | −40.24% |
| Monthly, move weak names to cash | 134.46% | 119.11% | 12.52% | −29.44% |
| SPY, buy and hold | 95.39% | — | 13.95% | −33.72% |
| QQQ, buy and hold | 101.77% | — | 18.56% | −35.12% |

The top-24 approach earned an extra $474 per $10,000 in 2021–2025, but lagged annual momentum in 11 of 15 years. At 0.50% cost it also trailed in the recent five years. In the full period, annual momentum beat SPY in total return but had a deeper drawdown and a lower zero-rate Sharpe ratio of 0.74 versus 0.85. QQQ outperformed all tested stock accounts over 15 years.

**Exits changed the risk profile.** Each month the exit rule held slots from the annual list in cash when the stock was at or below its own 200-session average, with reentry allowed. It reduced the worst drawdown for all nine strategies over 15 years. It also cut total returns for all nine. Momentum held about 28.8% of capital in cash on average at review dates. Cash earned zero.

A separate [cash comparison](results/cash_comparison.csv) held the same target cash each month and spread the remaining capital equally across eligible stocks on the original list. Its 15-year momentum drawdown was 29.89%, close to the exit rule's 29.44%. The similar declines suggest that reducing market exposure accounted for most of the protection. Choosing which stocks to exit still helped returns in this comparison, with 486.74% cumulative growth versus 344.52% at matched exposure. This follow-up was exploratory.

## What the study can support

Nine strategies and eight policies produced 72 configurations. The same configurations were measured on 2011–2015, 2016–2020 and 2021–2025, plus the continuous 15 years. That yields 288 account windows. These share data and decisions. The evaluation compared each of 63 changes to its annual baseline using all 32,768 sign flips of the 15 paired annual differences. The smallest raw one-sided p-value was 0.2103. All Holm-adjusted p-values were 1.00. Sign symmetry and independence across years are assumptions. The sign test targets average annual gaps, whereas the tables show compounds. See the [paired comparisons](results/paired.csv).

The backtest used historical S&P 500 membership, 253 trailing closes, dated industry groups and the [confirmed SEC filing policy](../evidence/README.md). It covered 88,090 eligible security-months. Signals were calculated on the second-to-last trading day of the review month, with executions at the next close. A December order starts the ensuing portfolio year. The portfolio holds at most twelve equal slots and two companies per historical industry. Each new name consumes part of the annual limit of 20. Repeat trades are permitted. To be conservative, the engine tracks both tickers and security identifiers, including reserved slots later filtered to cash. An involuntary merger receipt is not a selection. The default releases eight new openings evenly over the remaining reviews. See the [fixed protocol](protocol.json).

Stock prices proxy total returns. Corporate actions are credited separately and turnover nets carried positions. An unfilled entry stays in cash. Some exit prices are stale or disputed. The base case treats carried marks as realizable, which may overstate proceeds. The zero-recovery scenario writes those positions off. Three such positions affected annual momentum over 15 years, reducing its cumulative return from 860.43% to 719.32% under that stress. Neither recent annual nor paced monthly momentum or sales growth had unresolved prices. Missing pre-selection histories, especially for delisted companies, remain an important source of possible bias. Taxes, spreads beyond the cost allowance, interest on cash and liquidity constraints are omitted.

The study uses deterministic rules and existing data. No new ML model was trained. No archived social posts were added. The 2027 paper experiment, model, inputs and schedules were left unchanged. These results do not establish an investable advantage. The next defensible prospective comparison is annual momentum versus a monthly risk review with a cash-matched control, measured through an untouched period. No new account has been opened.

[All results](results/summary.csv) · [Annual returns](results/annual.csv) · [Review and trade log](results/ledger.csv) · [Positions](results/positions.csv) · [Reproduction](README.md)
