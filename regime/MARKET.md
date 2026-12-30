# Historical market state

The [market table](market.csv) contains one observation for each of 192 monthly signals between December 30, 2009 and November 26, 2025. It uses the previous trading session's SPY adjusted close and older prices. The earliest signal has 503 prior sessions available.

## Reading a row

- `date` is the monthly signal day in [the historical research panel](../phase2/inputs.parquet). `asof` is the immediately preceding SPY session. Both use ISO calendar dates.
- `close` is the adjusted close on that preceding session. `ma200` is the mean of the most recent 200 adjusted closes ending that day. These levels help audit the calculations.
- `trend` is the close divided by that average minus one. `drawdown` is the close divided by the highest adjusted close over the last 252 sessions minus one. A drawdown of −0.10 means SPY is 10% below that peak.
- `vol21` is the sample standard deviation of the last 21 daily log returns multiplied by the square root of 252. `ret63` is the simple return over 63 sessions. All returns, volatility and price ratios are decimal fractions.
- `stress` equals 1 if the close is below the 200-session average, drawdown reaches 10% or worse, or annualized volatility reaches 25% or higher. Otherwise it equals 0. The same thresholds apply to all dates. These conditions describe stress already visible by the signal. A sudden selloff after the signal can still catch the model by surprise.

The rule flagged 35 of the 192 monthly observations. In the 2022 portfolio year it flagged 10 of 12, beginning on January 28, 2022 after the January 27 close fell below the 200-session average. The December 2021 and March 2022 signals were unflagged.

## Source and checks

The project [daily price archive](../lab/data/quotes.parquet) identifies SPY as a Yahoo Finance series in its [source list](../lab/data/quote_sources.csv). These are retrospectively adjusted prices. Multiplying all prices in a trailing window by the same positive factor leaves the ratios, log returns and rule unchanged. Historical corrections within a window can still affect the results.

From the project root in the study environment, run `python -B -m regime.market` to rebuild and verify the saved CSV and [hashes](market.json). Run `python -B -m unittest regime.test_market` to verify all windows with a second implementation and to check price rescaling, rule thresholds, missing history, and changes to prices on and after a signal. The builder reads only the signal date column and SPY. It has no portfolio or order interface.
