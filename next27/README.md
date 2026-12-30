# Strata 2027 · paper accounts H, I and J

**Sealed December 28, 2026 at 13:11:30 UTC** · [Mandate](ledger/mandate.json) · [Snapshot](snapshot.json) · [Research protocol](../phase4/PROSPECTIVE.md)

The opening state has no holdings, orders or returns. The three independent $10,000 simulations have no brokerage connection. Existing accounts A–G retain their own records and schedules. The mandate checksum is `b8114c8bf7406de9f4ee845e2e1c45eacbba8ed44049cab2eef75792a3310124`.

## What is being tested?

The primary comparison is H versus I after identical trading costs. The only difference is whether observed news tone contributes to the score. A higher score improves a stock's relative rank. It may exceed one and is not a probability. Phase 5 research cannot change the sealed rules.

| Account | Formation | Reviews |
|---|---|---|
| H · #163 | Momentum, recent price and sampled news tone | Reset eligible slots to equal weights monthly |
| I · Comparison | Same coverage and recent prices, with the tone contribution fixed at zero | Same monthly reset |
| J · #76 | Momentum alone | Sell on shocks and require relative strength for re-entry |

All use the fixed December 27 roster of 503 stocks, dated issuer identifiers and historical industries. The 2027 roster does not refresh. Historical trials with changing membership can differ. At least 450 stocks must have 253 valid consecutive adjusted closes.

* Use average percentile ranks for ties. Momentum is the return from 252 to 21 sessions before the signal. The recent price factor is the latest 21-session return. Tone percentiles use eligible covered companies only.
* H adds 0.225 × (recent price percentile + tone percentile − 1) to momentum rank. I adds 0.225 × (recent price percentile − 0.5). Missing tone means no adjustment in either account. J uses momentum rank alone.
* The [GDELT archive](source/20261216.zip) covers December 16. Its [modification timestamp](source/20261216.json) is December 17 at 07:01:04 UTC. The 48-hour delay ended December 19. Reprocessing the raw archive reproduces all 503 rows and 206 nonmissing tone observations. One predates LNG's December 21 membership and is excluded, leaving 205 before quote screening. A single day can miss important events. Name matching may misattribute coverage.
* Select 12 names by decreasing score with ticker ties alphabetical. Limit one per issuer and two per industry. Restore each eligible slot to one twelfth after trading. During 2027 only original names can return. This respects the 20-name annual limit. Empty slots earn zero.
* J sells if the latest 21-session return is below −6% and 21-session volatility exceeds 1.2 times 126-session volatility. Return only after the shock clears and the stock's 21-session return beats both SPY and the median eligible member of its industry. Volatility is the annualized sample standard deviation of daily returns.

This mandate covers only the first annual cohort of the proposed three-year study. A single year cannot establish repeatability. Subsequent cohorts require separate contemporaneous records. Benchmarks SPY and QQQ retain their own accounts.

## Dates and prices

Record the opening signal after December 30, 2026 and enter at the December 31 close. From January through November 2027 review at the penultimate session of each month and trade at the last close. The window opens at 4:15 p.m. New York time on the signal day and closes strictly before 9:30 a.m. on the entry day. End at the December 31, 2027 close. Unscheduled market closures, provider outages or missing data can block decisions.

Missing the opening window leaves the accounts unstarted. A missed review carries prior positions. Late marks may catch up completed sessions using previously recorded decisions. Never reconstruct missed decisions. The [public price connector](../forward27/PRICES.md) archives evidence separately here. Adjusted close ratios use two closes from the same quote vintage. A missing entry price leaves a cash slot. An existing holding with no current mark is carried at its prior price and blocks that account's rebalance. Review all warnings, especially on delistings, ticker changes and mergers.

Trades are fractional. Fees apply to net purchases and sales at 0.10% per dollar. A separate calculation applies 0.50% to the same orders. There is no forced sale at year-end. The simulator excludes taxes, market impact and variable spreads.

- BUY, HOLD and SELL describe desired positions relative to prior holdings. HOLD may require a weight reset. Orders can be skipped. Before entry the selected names have target weights and no dollar values.
- Attribution shows gross dollar gains by stock, including closed positions. Subtract fees to reconcile net growth. Monthly returns include fees. December 2026 captures opening costs.
- The stress value is the high-fee scenario. Zero recovery subtracts currently stale holdings at that mark. This is a snapshot sensitivity.

## Verification

Run from the project root with the recorded runtime.

```sh
.venv/bin/python -B -m next27.run check
.venv/bin/python -B -m next27.verify
.venv/bin/python -B -m unittest next27.test_run
```

The first command checks frozen source data, timing, integrity and full ledger reconstruction. The second rebuilds the GDELT sample, checks archived raw responses, re-ranks stocks and uses a separate funding calculation. Eight synthetic tests include a full year in temporary directories, missing reviews, clock checks, tampering, position limits, fees and recovery signals.

Only in the source workspace, run `.venv/bin/python -B -m next27.run sync` for scheduled decisions and completed marks. The `publish` command updates the snapshot from existing records. Never reseal or shift the clock. The runner rejects duplicate writes and links each stream to its predecessor. Local checksums cannot independently certify capture times or detect deletion of the last record without an external copy. The downloadable archive does not install the scheduler.
