# What published strategies tell us about the 100 trials

**What happens if a sale opens another buying opportunity?** In the five pairs that start from the same stock ranking and use the same exit rule, buying replacements raised annualized returns in all five base simulations. Every replacement account also suffered a deeper maximum drawdown. None matched the return of its control, which reset the original basket's weights each month without an exit signal.

## Sell and wait, or sell and replace?

Each pair begins with 12 stocks. After a sell signal the security cannot return that year. The first version leaves an empty slot in cash. The second gives priority to remaining holdings, then fills available slots from eligible stocks as the annual budget permits. Both review monthly. Signals use the penultimate trading day's close and trades use the following close. These stops can miss intramonth declines.

The figures are net of 10 basis points per dollar traded over 2011–2025. In each column the exit-only account comes first. Exposure is the average share allocated to stocks at reviews. Drawdown is the largest daily decline from a prior account peak.

| Exit rule | Annualized return | Exposure | Worst drawdown |
|---|---:|---:|---:|
| 15% below peak, [2](runs/trial-002.json) → [86](runs/trial-086.json) | 9.42% → 9.99% | 64% → 85% | −36.79% → −40.23% |
| Below 200-day average, [6](runs/trial-006.json) → [87](runs/trial-087.json) | 10.91% → 12.35% | 58% → 78% | −29.44% → −31.68% |
| Below median momentum, [10](runs/trial-010.json) → [88](runs/trial-088.json) | 12.43% → 13.86% | 76% → 96% | −35.03% → −39.61% |
| Weak six-month rank forecast, [39](runs/trial-039.json) → [91](runs/trial-091.json) | 3.85% → 5.56% | 22% → 32% | −17.47% → −19.78% |
| High six-month loss risk, [47](runs/trial-047.json) → [92](runs/trial-092.json) | 8.48% → 9.38% | 39% → 53% | −19.56% → −21.67% |

The first four pairs start from momentum and compare with the [14.97% momentum control](runs/control-reset.json). The last starts from year-over-year sales growth and compares with the [11.56% sales growth control](runs/control-month_growth_hold.json). Trials 89 and 90 also replace growth stocks. Their apparent exit-only counterparts 20 and 13 start from momentum, so those comparisons change two things at once.

**One apparent gain depends on the treatment of a missing valuation.** Trial 86 includes an unresolved FRX position entered June 30, 2014. Assigning zero to all unresolved positions lowers its annualized return to 9.33%, below trial 2 at 9.42%. The other four replacement versions still lead their exit-only counterparts under that stress. The zero value represents an extreme loss scenario. Actual proceeds remain uncertain.

The replacement accounts had more money invested. To separate stock selection from the effect of putting cash back to work, a useful future test would buy random eligible replacements at the same dates and dollar amounts. The current [random portfolio study](RANDOM.md) matches the opportunity budget and review schedule but allows its own sales.

## How often to review

A different question is whether to re-rank the whole universe more often. The momentum controls below all use 12 equal slots and cap distinct symbols and security IDs at 20 each year. A monthly schedule starts with 12 names and releases at most eight more over the remaining 11 reviews. The 2021–25 figures are annualized, using the last five years of the same accounts.

| Momentum strategy | 2011–25 | 2021–25 | Average annual dollars traded per dollar of capital |
|---|---:|---:|---:|
| [Annual](runs/control-annual.json) | 16.16% | 21.69% | 1.82 |
| [Twice yearly](runs/control-semiannual.json) | 13.40% | 17.42% | 2.94 |
| [Quarterly](runs/control-quarterly.json) | 12.54% | 18.55% | 3.19 |
| [Monthly](runs/control-monthly.json) | 13.64% | 18.28% | 4.22 |

Annual momentum led these schedules. Increasing costs to 50 basis points per dollar traded widened the annual versus monthly gap to 15.32% versus 11.73% annualized. [Barber and Odean (2000)](https://doi.org/10.1111/0022-1082.00226) studied turnover and individual investor returns in actual brokerage accounts. Here a change in frequency also changes which names qualify and how quickly the budget fills, so the return difference cannot be attributed to costs alone.

## Published ideas behind the rules

The [trial plan](plan.py) and [decision engine](engine.py) define all thresholds and comparisons. The cited studies motivate the hypotheses. Their published portfolio returns cannot be transferred to a concentrated, long-only account with this stock universe and these execution rules.

### Selling and replacing stocks · 1–20 and 86–92

- **Stops and profit taking.** [Kaminski and Lo (2014)](https://doi.org/10.1016/j.finmar.2013.07.001) examine when stop-loss rules can add value under different return dynamics. [Shefrin and Statman (1985)](https://doi.org/10.1111/j.1540-6261.1985.tb05002.x) describe investors' tendency to sell winners early and hold losers. Tests 1–5 vary the loss anchor, volatility allowance and treatment of gains. The 15% threshold and 50% profit target are design choices here.
- **Trend failure and fading leadership.** [Moskowitz, Ooi and Pedersen (2012)](https://doi.org/10.1016/j.jfineco.2011.11.003) study an asset's own return history across futures markets. [Jegadeesh and Titman (1993)](https://doi.org/10.1111/j.1540-6261.1993.tb04702.x) study the relative performance of winning and losing stocks. This distinction matters when a stock trades above its own moving average but loses ground to peers. Tests 6–12 include both types of warnings. Trials 13–20 add accounting signals, news and combinations.

### Selecting new stocks · 21–35

- **Highs, reversals and peers.** [George and Hwang (2004)](https://doi.org/10.1111/j.1540-6261.2004.00695.x) motivate proximity to a 52-week high. [Jegadeesh (1990)](https://doi.org/10.1111/j.1540-6261.1990.tb05110.x) studies short-term predictability, and [Moskowitz and Grinblatt (1999)](https://doi.org/10.1111/0022-1082.00146) examine industry momentum. Trials 21–24 contrast proximity to the high, dips, industry-relative reversal and recent strength. Buying an industry laggard is a distinct hypothesis from buying a leading industry.
- **Price, profitability and cash flows.** [Fama and French (1992)](https://doi.org/10.1111/j.1540-6261.1992.tb04398.x), [Novy-Marx (2013)](https://doi.org/10.1016/j.jfineco.2013.01.003) and [Sloan (1996)](https://doi.org/10.2308/tar-9608042309) motivate tests of value, profits and accruals. Trials 25–33 combine these ideas with growth and price behavior. The [filing data](../lab/FUNDAMENTALS.md) use historical public float as a valuation denominator. Float can be stale and excludes affiliate shares. Return on assets and operating margin measure different quantities from gross profitability.
- **News and filings.** [Tetlock (2007)](https://doi.org/10.1111/j.1540-6261.2007.01232.x) studies financial media pessimism. Our [archived news sample](../lab/NEWS.md) covers one day per month, with observed tone in 45,449 of 88,090 Phase 2 candidate rows and none before February 2014. Missing tone gets a neutral rank, so trial 34 reduces to momentum when tone is absent for every candidate. [Bernard and Thomas (1989)](https://doi.org/10.2307/2491062) study post-earnings-announcement drift. Trial 35 combines filing recency, earnings growth and price changes. It lacks a direct measure of unexpected earnings at the announcement.

### Machine learning · 36–55

[Gu, Kelly and Xiu (2020)](https://doi.org/10.1093/rfs/hhaa009) examine machine learning in asset pricing. [Koenker and Bassett (1978)](https://doi.org/10.2307/1913643) provide the basis for quantile regression. The [20 models here](ML.md) include linear forecasts and boosted trees for sale signals, quarterly purchases, downside and holding periods. A forecast of the lower tail estimates a conditional return quantile. It cannot specify the worst possible loss.

Trial 39 illustrates how forecasting and trading can diverge. Its classifier reduced squared probability error by 1.54% relative to the historical training rate. The trading rule sold stocks in the bottom 40% of forecasts and barred re-entry for the year. Repeated screening left only 22% invested on average and produced 3.85% annualized growth.

### Position sizes, market conditions and combinations · 56–85 and 93–100

- **Diversification.** [DeMiguel, Garlappi and Uppal (2009)](https://doi.org/10.1093/rfs/hhm075) compare optimized portfolios with equal weighting. Tests 56–70 vary concentration and use simple weighting rules. Trial 59 changes both the number of slots and the sector limit, so its result cannot isolate either effect. Inverse volatility weights ignore correlations between stocks.
- **Market conditions.** [Moreira and Muir (2017)](https://doi.org/10.1111/jofi.12513) study reducing exposure when variance is high. [Daniel and Moskowitz (2016)](https://doi.org/10.1016/j.jfineco.2015.12.002) examine momentum crashes. Trials 71–85 include trend, volatility, market breadth and macroeconomic screens. Trial 75 scales down using trailing SPY volatility and never borrows. The published evidence does not validate these particular thresholds or the macroeconomic timing rules.
- **Combined signals.** [Asness, Moskowitz and Pedersen (2013)](https://doi.org/10.1111/jofi.12021) study value and momentum across markets. Trials 93–100 combine ranking, sizing and exposure choices within one US stock universe. Some trials change several rules together, limiting what can be learned about a single ingredient.

## Strength of the evidence

[Harvey, Liu and Zhu (2016)](https://doi.org/10.1093/rfs/hhv059) discuss the problem of testing many possible return predictors. Here the [paired tests](runs/family.json) compare 15 annual returns with SPY and with each trial's named control. Neither family of 100 comparisons produced a result significant at 5% after Holm adjustment. The periods have been studied before, and the five-year slice overlaps the full history. The results help prioritize future experiments. They do not establish a repeatable advantage.
