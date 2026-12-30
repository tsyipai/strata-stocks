# US industry breadth

The [Kenneth R. French Data Library](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/Data_Library/det_12_ind_port.html) publishes [daily](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/12_Industry_Portfolios_daily_CSV.zip) and [monthly](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/12_Industry_Portfolios_CSV.zip) returns on 12 US industry portfolios. The provider assigns NYSE, AMEX and Nasdaq stocks by four-digit SIC code each June, with returns calculated from July through the next June. This analysis uses the **value-weighted** total returns with dividends. A positive industry counts once regardless of its size. Breadth here measures participation across industries. It does not count individual advancing stocks.

## Inputs and timing

[Daily returns](daily.csv) span January 4, 1960 through December 31, 2025. All 16,610 session dates match the project's US market history. Each row has an ISO date followed by 12 simple returns in decimal units. A daily source value of −1.50 becomes −0.0150. Missing sentinels, noncanonical dates, duplicate rows, and missing market sessions stop the build. No missing values were filled.

| Field | Industry | Field | Industry |
|---|---|---|---|
| NoDur | Consumer nondurables | Telcm | Telecommunications |
| Durbl | Consumer durables | Utils | Utilities |
| Manuf | Manufacturing | Shops | Wholesale, retail and some services |
| Enrgy | Energy | Hlth | Healthcare |
| Chems | Chemicals | Money | Finance |
| BusEq | Business equipment | Other | Remaining industries |

Use trailing compounded daily returns only through the study's information cutoff. The [monthly file](monthly.csv) serves as a separate consistency check. The current source files describe the October 2026 CRSP vintage. Later revisions and classification corrections can affect this historical reconstruction. These archives do not prove when particular returns were originally available. [Manifest](manifest.json) records the acquisition times, archive URLs, digests and extraction hashes. The source identifies Eugene F. Fama and Kenneth R. French as copyright holders. Use the data for private research and check terms before redistribution.

## Verification

The [audit](audit.json) compares daily compounds with monthly value-weighted returns for 9,504 industry-months. The lowest within-industry correlation is 0.99967. Median absolute discrepancy is 1.07 basis points. There are [43 discrepancies](differences.csv) above 20 basis points, with a maximum of 314.91 basis points in telecommunications in December 1973. Rounding alone cannot explain the largest gaps. The daily observations remain unchanged. Both files come from the same provider and share underlying data.

As a sensitivity check, the positive-industry count based on compounded daily returns differs from the count based on published monthly returns for nine of 790 trailing three-calendar-month windows and 18 of 787 trailing six-calendar-month windows. The largest differences are one and two industries, respectively. These diagnostics use calendar windows. The research system makes its own trading-session calculations.

Run from the folio directory with the study's Python environment active. The first two commands check the delivered data offline.

```sh
python -B -m phase6.breadth.check
python -B -m unittest phase6.breadth.test_breadth
```

To replay the underlying downloads, use the commands below. The fetcher first uses the local cache when present. A source refresh with different bytes will stop at the pinned archive digest. Keep existing results intact and use a separate project version if a newer vintage is desired.

```sh
python -B -m phase6.breadth.source fetch
python -B -m phase6.breadth.source build
python -B -m phase6.breadth.check --raw
```
