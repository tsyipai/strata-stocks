# Which strategies merit more frequent reviews?

**Momentum is the clearest test of faster trading.** Price rankings change daily. Sales growth deserves a separate comparison around quarterly filings. Low volatility is useful for judging whether a strategy reduces losses enough to justify slower growth.

## What annual trading showed

These are cumulative returns from the [first campaign’s confirmed-filing replay](../study/confirmed.csv) for 2021–2025. The six stock strategies held 12 equal positions at each annual reset and paid 0.10% per dollar traded. [ETF benchmarks](../study/references.csv) use adjusted prices without trading fees. Drawdown measures the largest daily decline from a prior peak.

| Annual strategy | Return | Worst drawdown | What to watch |
|---|---:|---:|---|
| Sales growth | +182.96% | −23.79% | Beat SPY in only three of five years |
| Momentum | +167.06% | −33.31% | Large losses when leadership reverses |
| Momentum with a market trend switch | +158.12% | −33.31% | Changed the annual selection only once |
| Low volatility | +70.50% | −15.39% | Smallest drawdown here, at a cost in returns |
| Value | +70.69% | −28.64% | A cheap company may be deteriorating |
| Profitability | +21.17% | −43.34% | A profitable company can still be overpriced |
| SPY | +95.39% | −24.50% | Broad US large-cap benchmark |
| QQQ | +101.77% | −35.12% | Nasdaq-100 benchmark |

The [earlier 2016–2020 check](../checks/EARLIER.md) changes the picture. Sales growth earned 29.33%, momentum 96.60% and SPY 101.99%. Some earlier exit prices were unresolved. The earlier years contributed to later research. Neither period provides fresh confirmation. No result in the original 50 tests passed the [multiple-testing adjustment](../study/REPORT.md).

## How the rules work

**Relative momentum** ranks stocks by their price performance over approximately a year, skipping the latest month. That delay lets a short-lived bounce fade, but can also delay an exit. [Jegadeesh and Titman (1993)](https://doi.org/10.1111/j.1540-6261.1993.tb04702.x) studied buying winners and selling losers. Strata holds only the long side.

**Trend and cash rules** answer two different questions. The market switch favors quieter stocks when SPY fails its 200-session trend test. The stock-level rule combines relative momentum with a test of each stock’s own trailing return and can leave money in cash. These adaptations draw on the distinction between relative strength and [time-series momentum](https://doi.org/10.1016/j.jfineco.2011.11.003). Both can miss a rapid rebound.

**Sales growth** compares the latest published quarter with the same quarter a year earlier. A small denominator can dominate the ranking. [Carnival](../checks/SALES_GROWTH.md) reported sales rising from $31 million to $546 million before its 2022 selection, then lost roughly 60% that year. Combining growth with momentum asks whether prices also support the business trend.

**Value and profitability** use [book equity relative to historical public float and trailing net income relative to assets](../lab/FUNDAMENTALS.md). Float can be stale. These proxies differ from [Fama and French’s book-to-market measure](https://doi.org/10.1111/j.1540-6261.1992.tb04398.x) and [Novy-Marx’s gross profitability](https://doi.org/10.1016/j.jfineco.2013.01.003). Pairing value with momentum tests whether cheap stocks also show improving prices, an adaptation of [Asness, Moskowitz and Pedersen (2013)](https://doi.org/10.1111/jofi.12021).

**Low volatility** ranks individual stocks by the variability of their last 126 daily returns. Stocks that look quiet individually may still fall together.

## How to judge extra trading

Compare each schedule with the annual version of the same rule. Check fees, drawdowns, time in cash and the number of distinct stocks purchased. With a 20-stock annual cap, adding eight new names to an initial 12 uses the entire allowance. An early surge of trading can leave few options when stronger opportunities arrive later.
