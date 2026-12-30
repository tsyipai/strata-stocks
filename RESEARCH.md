# What the 15-year study found

**The model trailed both index funds and a simple momentum portfolio over the five complete test years.** It experienced smaller losses from peak to trough. That trade-off is worth tracking, but these results give little evidence of superior stock selection. This is a hypothetical research exercise. It provides no personalized investment advice.

## Five complete years, 2021–2025

The simulation starts at the December 31, 2020 close and ends at the December 31, 2025 close. Drawdown measures the largest loss from a previous daily closing peak. Annualized return measures compound growth.

| Portfolio | Total return | Annualized return | Worst drawdown | Final value of $10,000 |
|---|---:|---:|---:|---:|
| Model | +64.54% | +10.47% | −18.60% | $16,454 |
| Prior top 10 Dow stocks | +74.11% | +11.73% | −21.69% | $17,411 |
| SPY, S&P 500 ETF | +95.39% | +14.34% | −24.50% | $19,539 |
| QQQ, Nasdaq-100 ETF | +101.77% | +15.07% | −35.12% | $20,177 |
| Apple | +110.47% | +16.05% | −33.36% | $21,047 |
| Microsoft | +126.60% | +17.78% | −37.15% | $22,660 |
| Nvidia | +1,332.59% | +70.31% | −66.34% | $143,259 |

The prior top 10 portfolio selected the previous 252 trading days’ strongest eligible Dow stocks each year. This rule could have been followed at the time. The three individual stocks are hindsight comparisons. Their inclusion here says nothing about whether an investor would have picked them in advance.

- **Downside and recovery.** The model beat SPY in only one calendar year, 2022, losing 7.61% while SPY lost 18.18%. In 2023, the model gained 7.72% while SPY gained 26.18%.
- **Random rankings.** Across 2,000 simulations with the same annual candidates, size, sector limits and costs, the median five-year return was 67.31%. The model beat 44.45% of those simulations. They share one market history, so this fraction cannot estimate the probability of beating the market in future years.
- **Sensitivity to dates.** For the five years ending December 24, 2026, existing simulated accounts gained 69.43% for the model, 62.34% for the prior top 10, 68.13% for SPY and 76.82% for QQQ. December 23, 2021 was the last available trading close on or before the start date. This window overlaps the first test and includes partial 2026 results. It offers no independent confirmation.

## What the model learned

Each December, the model compares 30 [historical Dow members](UNIVERSE.md) and nine sector ETFs using 253 adjusted closing prices through the second-to-last trading day. A score of 80 means the weighted average of the five percentile ranks was 80. The score does not estimate the probability of a gain.

| Signal | Fitted weight | Why test it? |
|---|---:|---|
| 12-month momentum | 20.60% | [Jegadeesh and Titman](https://doi.org/10.1111/j.1540-6261.1993.tb04702.x) documented persistence in intermediate-term winners. This measure skips the most recent 21 trading days. |
| 6-month momentum | 19.89% | The shorter window checks whether strength persisted more recently. It also skips the last 21 days and overlaps the longer measure. |
| One-month reversal | 20.35% | A weaker recent month scores higher. [Kenneth French’s reversal factor](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/Data_Library/det_st_rev_factor.html) tests a monthly effect. Its relevance to an annual holding period is uncertain. |
| Low volatility | 18.91% | Lower daily return variability scores higher. [Baker, Bradley and Wurgler](https://doi.org/10.2469/faj.v67.n1.4) studied the historical performance of lower-risk stocks. |
| Near 52-week high | 20.25% | Prices closer to the highest adjusted close score higher, following the idea studied by [George and Hwang](https://doi.org/10.1111/j.1540-6261.2004.00695.x). |

The studies motivate hypotheses. Their markets, trading frequencies and methods differ from this implementation.

**Training covered 2011–2020.** A regression fit nonnegative weights to predict each investment’s rank by subsequent return. Training returns ended one session before year-end, keeping the final label available before the first test trade. The fit used 388 investment-year observations across just ten annual decisions. Short histories excluded DowDuPont in 2018 and Dow Inc. in 2020.

For each year from 2015 through 2020, the model trained on earlier years and compared predicted ranks with realized ranks. Of four settings, the one that most strongly favored balanced weights produced the highest mean rank correlation. Its mean Spearman rank correlation was only 0.104 and varied from −0.55 to +0.43. The model kept those fitted weights fixed throughout the test. [News and social posts](SOURCES.md) stay separate because today's archive cannot establish what was available before each historical trade.

## How to interpret the simulation

The model buys 12 equal positions at the final December close, permits at most two per sector, and holds for a year. The code enforces a ceiling of 20 picks. Both annual portfolios pay 0.10% per dollar bought or sold, including initial purchases. Buy-and-hold comparisons use adjusted closes without trading costs. The simulation assumes reinvested distributions and fractional shares. It omits taxes, additional execution costs and a final liquidation.

Historical rosters reduce [survivorship bias](https://doi.org/10.1093/rfs/5.4.553). Remaining concerns include reconstructed sector labels, provider adjustments around corporate actions, overlap between individual companies and ETF holdings, and limited coverage outside US large companies. A sector cap cannot rule out concentrated exposure to one company.

[Backtest overfitting](https://scholarworks.wmich.edu/math_pubs/42/) becomes a concern if rules are changed after seeing these results. Archive the model, dated picks and benchmark rules before the next trade. Assess any revised version on newly arriving data and keep the original results visible.

Inspect the [five-year results](results/holdout.csv), [annual returns](results/annual.csv), [daily balances](results/daily.csv), [picks](results/picks.csv) and [training diagnostics](results/training.json).
