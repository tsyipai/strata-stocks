# US market and cash history

[Daily returns](daily.csv) · [Monthly returns](monthly.csv) · [Frequency audit](reconciliation.csv) · [Hashes and evidence](manifest.json)

The daily archive contains 26,151 observations from July 1, 1926 through December 31, 2025. The 1980–2025 study period contains **11,595 sessions in 552 consecutive months**. Earlier dates support initialization and training. The two return columns are **simple decimal returns**. A value of −0.1741 on October 19, 1987 means the broad market lost 17.41%.

## Evidence and limitations

The [Kenneth R. French Data Library](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html) provides the US Fama/French three-factor files. The [daily ZIP](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Research_Data_Factors_daily_CSV.zip) and [monthly ZIP](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Research_Data_Factors_CSV.zip) were retrieved from Dartmouth on December 29, 2026. Both headers identify the October 2026 CRSP vintage. Both servers reported a December 8, 2026 modification date. The manifest records the SHA-256 of each downloaded ZIP and each retained return file. Retrieval timestamps have one-second precision. The build excludes observations after the study cutoff.

* **Market.** Add the published market excess return and the Treasury bill return in basis points before dividing by 10,000. The [construction notes](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/Data_Library/f-f_factors.html) describe a value-weighted portfolio of eligible US common stocks listed on the NYSE, AMEX and Nasdaq with valid returns. It provides broad US equity exposure including distributions. It differs from SPY in membership, weighting and costs. The series is a research benchmark, and no claim is made that these exact returns were tradable.
* **Cash.** Convert the published RF column to decimals. The source spreads the one-month Treasury bill return across the trading sessions of the month. It uses Ibbotson through May 2024 and the ICE BofA US 1-Month Treasury Bill Index from June 2024. The daily values are rounded to the nearest basis point. Use them to measure cash returns after allocation. Treat the monthly figures as available only after the measurement month. Neither accruals nor calendar counts establish an investable overnight rate that was known in advance.
* **Timing.** The historical portfolio avoids applying today's constituent list to previous decades. Data revisions, differences in delisting treatment, source changes and rounding remain possible. This retrospective edition cannot establish contemporaneous public availability or a publication timestamp for every observation. Daily prices and returns become available only after the close for research timing. The actual publication lag of the French archive can be much longer. A live implementation would require observable tradable proxies.
* **Use.** The upstream files carry © 2026 Eugene F. Fama and Kenneth R. French. Public download access does not establish permission for commercial use or redistribution. The source ZIPs remain in a private cache. Recheck provider terms before sharing or publishing derivative files.

## Reconciliation

The calendar check reconstructs weekdays minus recurring market holidays from 1980 onward. It applies Martin Luther King Jr. Day from 1998 and Juneteenth from 2022. It covers 13 other full-day closures including Election Day in 1980, Hurricane Gloria, days of mourning, the September 2001 shutdown and Hurricane Sandy. All study dates agree. The calendar is a retrospective audit and must not act as a predictor of unscheduled closures. Earlier history includes Saturday trading. Before 1980 the checks cover month continuity, sorted unique dates and unusual gaps. The March 1933 bank holiday explains the 12-day interval between market observations. No returns are inserted for closed sessions.

Over 1980–2025, compounded daily observations and the source's separately published monthly observations agree within the ranges below. The files share an upstream database. Daily rounding, calculation frequency and timing conventions can produce differences. The audit preserves the discrepancies without changing any return.

| Series | Mean absolute monthly difference | Largest absolute monthly difference | CAGR from daily file | CAGR from monthly file |
|---|---:|---:|---:|---:|
| Market | 4.29 bp | 18.07 bp, May 1989 | 12.1512% | 12.1686% |
| Cash | 3.97 bp | 11.02 bp, August 2004 | 4.0045% | 4.0243% |

A separate comparison with [SPY adjusted closes](../../lab/data/quotes.parquet) found exactly matching market sessions from January 2, 2008 through December 31, 2025. The 4,528 paired daily returns had correlation 0.99170 and mean absolute difference 10.03 basis points. The largest gap was 315.98 basis points on October 13, 2008. This is a broad consistency check. Narrow strategy performance differences warrant caution given these proxy and measurement limits.

## Replay

From the project root, the offline commands below verify the preserved inputs, date sequence, frequency audit, SPY alignment, file hashes and parser behavior. The checks refuse to replace conflicting outputs.

```sh
.venv/bin/python -B -m phase6.market.check
.venv/bin/python -B -m unittest phase6.market.test_market
```

To parse the original source ZIPs again, run `.venv/bin/python -B -m phase6.market.source build` with the original raw cache. The optional `.venv/bin/python -B -m phase6.market.source fetch` retrieves missing ZIPs only when the response exactly matches the pinned hash. Dartmouth updates these URLs periodically. A newer vintage requires a separate study version. Keep the archived decimal returns for offline reproducibility.
