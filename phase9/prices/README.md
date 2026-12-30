# Annual stock prices and holding returns

Each December from 2009 through 2024 contributes every historical S&P 500 member, including stocks with missing histories. **8,045 stock-years** enter the files. Of these, 7,772 have all 253 signal closes. The archives reconstruct historical observations with later vendor versions. They cannot establish the exact feeds available at each close. Missing records for removed companies can bias comparisons even when their rows remain.

| Holding outcome, 2010–25 | Stock-years |
|---|---:|
| Resolved under the valuation rules | 7,812 |
| Invested with uncertain terminal value | 37 |
| Unfilled and held in cash | 196 |
| Total | 8,045 |

Of 7,849 simulated purchases, 7,846 have an observed opening close and three use a proxy. 77 holdings have at least one missing daily mark, totaling 4,342 security-days after entry. For 41 of those holdings a closing value is supportable despite interior gaps. Carrying missing prices understates intraperiod volatility and can hide drawdowns. The [exceptions](exceptions.csv) contain each gap, conversion or special holding outcome. Data quality varies by cohort. In 2010 alone, 51 entries are unavailable.

## Timing

[Signals](features.parquet) use only the [input windows](windows.parquet) ending on the penultimate December session. Holding year is the next calendar year. The gain over N sessions is the last adjusted close divided by the close N sessions earlier, less one. Volatility is the sample standard deviation of daily simple returns times √252. The skip-month gain uses the close 21 sessions ago divided by the close 252 sessions ago, less one. Drawdown is the last price divided by the maximum of 253 closes, less one. Require every price in the respective window, including a full window for the skip-month signal. No forward filling or settlement marks enter these statistics.

The entry is the first January close. The first earned return runs from that close to session two. The last mark is the final December close. The study covers 4,008 such return sessions. SPY uses the same period, compounding Phase 8 reference returns after the first session. In 2010 it uses the adjusted SPY close ratio. No 2026 prices enter. The [session register](source/calendar.csv) includes the prior daily SPY observations for clock checks. The availability field includes later evidence dates such as the 2024 shareholder tables filed in February 2025. The expanding annual training window ends in holding year minus two and excludes all 233 unresolved or unfilled records.

## Reading the offline results

From the directory containing Phase 9, import the following function. In a standalone Phase 9 directory use `from prices.paths import load_year`.

```python
from phase9.prices.paths import load_year
returns, missing = load_year(2023)
downside, _ = load_year(2023, stress=True)
```

Both matrices have an ISO session index and ticker columns. Returns are daily fractional changes before fees. The flag records a missing mark or an idle unfilled slot. [Outcomes](outcomes.parquet) use the same year and ticker keys. The field `net` gives the annual gross stock return and `spy` the aligned benchmark. At the end, `cash_ratio` dollars per original dollar are cash. Equity subject to liquidation is `1 + net - cash_ratio` in the primary case. An empty `successor` means no equity is left. Security IDs trace the starting issue and explicit conversions. Ordinary ticker histories can span reorganizations and their IDs need further review for use outside annual liquidation.

* An unavailable entry remains idle for the entire year with zero yield and zero transaction volume. A later acquisition payment cannot create an entry. For instance, the 2017 BCR conversion supplies value to a prior owner only.
* Where only the immediately prior December close is available, assume execution at that price. The `entry_proxy` flag identifies all three cases. Xerox in 2017 has a disputed distribution at entry. FRC and SBNY in 2023 have no subsequent verified quotes. Each proxy is the starting accounting mark. The daily missing count begins at session two. This may be pessimistic and does not establish actual tradability.
* Mark an interior gap at the last available price until the next observation. Keep unresolved final marks flat in the primary run. Write off SIVB, SBNY and FRC on March 10, March 13 and May 1, 2023 respectively. The [failure records](source/recovery_evidence.csv) do not establish common equity recovery.
* The downside run writes off each remaining unresolved investment at the final close. All three failed banks are already zero. No extra loss is imposed on idle slots. This is a severe zero-recovery bound for the flagged long positions only. Other data errors or interim losses can remain. Fractions, distributions and merger terms ignore taxes and settlement delays.

## Economic evidence

The original [vendor register](source/lab_data_quote_sources.csv), reviewed price changes, historical issuer links and archived [acquisition](source/lab_data_acquisitions.csv), [exit](source/lab_data_exit_terms.csv) and [supplemental](source/lab_data_valuation_acquisitions.csv) terms feed the economic marks. Adjusted returns include distributions to the extent captured by each vendor. Cash earns zero. In a mixed payout, the stock leg follows adjusted successor returns from its nominal conversion price and the fixed cash leg stays separate.

* Phase 2 contributes Spectra's ENB conversion, SWN and FTR, and six 2023 histories from [Larxel 777](https://www.kaggle.com/datasets/andrewmvd/sp-500-stocks/versions/777). Its six verified January closes and the DISH history support January execution. Phase 4 [evidence](source/phase4_quality_sources.json) covers FRX, LO, TWC, BHI, RAI, the HWM plus quarter-share ARNC package, LEG and TIF. For [Integrys](source/phase4_quality_audit_sources.json) the first reconciled post-conversion mark uses the June 30, 2015 WEC close of $44.97 times 1.128 plus $18.58 cash and a $0.21702 stub dividend.
* The [additional bridges](bridges.csv) cover 41 symbols and 6,574 observations after their anchors. They use [the June 2021 archive](https://www.kaggle.com/datasets/tsaustin/us-historical-stock-prices-with-earnings-data), positive trading volume, unit split coefficients and nominal closes plus reinvested ex-date dividends. Prior overlap has at least 52 closes, correlation above 0.96 and an anchor within 1.1 cents. HBI and JWN use the continuous April–December 2020 archive block across their gaps. Stop MYL at November 13 before conversion. A partial extension can still leave the exit uncertain.
* [Larxel 240](https://www.kaggle.com/datasets/andrewmvd/sp-500-stocks/versions/240) supplies NLSN and FBHS and [305](https://www.kaggle.com/datasets/andrewmvd/sp-500-stocks/versions/305) supplies ABMD. The [recovery table](source/recovery_evidence.csv) records cash terms, PBCT's MTB conversion and dividend, and the 2024 ANSS and DFS rounded total-return indices. Transform each December reference basis to a January purchase basis. Value ABMD and WBA contingent rights at zero. FBHS is a price-only FBIN plus MBC proxy. Its dividends are omitted. The archived DRE bridge also omits at least one dividend.
* Keep IR's original issuer on the TT adjusted series, flagged as a proxy because the separation package is uncertain. Carry the last reliable mark across disputed EXPE, VTR, DHR and XRX distributions. Also quarantine DF after the May 23, 2013 close because the next price fell about 51% on removal and no verified distribution bridge was available. There are 27 other stale exits. Vendor adjustments may themselves contain unverified components. Historical continuity does not establish complete total-return coverage.

## Reproduction

The independent checks replay all signal fields, compare every daily path with the archived unfilled marks, verify the calendar, settlement and proxy handling, and reconcile both terminal scenarios. Run from the project root.

```sh
.venv/bin/python -B -m unittest phase9.prices.test_prices
```

In the standalone package use `python -B -m unittest prices.test_prices`. The modules `prices.signals` and `prices.paths` regenerate the derived tables from the retained inputs. The [manifest](manifest.json) records SHA-256 values for the older project inputs, retained files and three optional original ZIP archives. To re-extract from the full Strata tree with those exact files, use the following commands. The first step can be skipped when using the included bridges. Preserve the manifest for comparison.

```sh
.venv/bin/python -B -m phase9.prices.bridges /path/to/tsaustin.zip /path/to/sp240.zip /path/to/sp305.zip
.venv/bin/python -B -m phase9.prices.extract
.venv/bin/python -B -m phase9.prices.paths
.venv/bin/python -B -m unittest phase9.prices.test_prices
```

The optional `phase9.prices.archive` utility prepares the source registers and writes a fresh manifest when assembling an archive. No network or live portfolio access is needed for replay.
