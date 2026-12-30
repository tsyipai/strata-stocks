# Reproducing Phase 3

Start with the [research report](REPORT.md), [all results](summary.csv), [annual returns](annual.csv), [15 reviews](REVIEWS.md) and [independent audit](AUDIT.md). The pending 2027 [paper accounts](../forward27/README.md) are separate. No Phase 3 trial is part of their decisions.

## View the results

From the extracted project, open **Phase3.html** for the historical experiment explorer or **Paper2027.html** for the dated paper snapshot. The integrated **Strata.html** has both views. The website routes are `/#phase3` and `/#paper`. The site in `web/` loads each large historical study on demand. The paper page checks for newly published closes while visible. A downloaded copy has no live scheduler.

## Verify without changing any decision

Use Python 3.12 on Linux x86-64 and run from `folio/`. Use the original lab environment when available. The existing [dependency file](../lab/requirements.txt) pins the original runtime packages. Some checks validate exact runtime versions. Data downloads and broker accounts are unnecessary.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r lab/requirements.txt numba==0.68.1
export OPENBLAS_NUM_THREADS=1
python -B -m lab.target_paper check
python -B -m forward27.run check
python -B -m unittest forward27.test_signals forward27.test_prices forward27.test_run phase3.test_ml
python -B -m phase3.etf.check
python -B -m phase3.check
python -B -m phase3.check_omissions
```

Compare the audit with [verification.json](verification.json). The two paper check commands only read existing records. Never rebuild a seal or move the system clock to fill a missed decision. The project archive is for analysis and does not install scheduled jobs.

## Replay and resume

Use a separate copy for regeneration. The forecasts, portfolios and diagnostics are deterministic in the supplied runtime. A different estimator library, CPU or archive encoding may change output bytes. The lock halts a divergent run. Keep the delivered records for comparison.

```sh
export OPENBLAS_NUM_THREADS=1
python -B -m phase3.ml
python -B -m phase3.run --replay
python -B -m phase3.check
python -B -m phase3.stress
python -B -m phase3.analysis
python -B -m phase3.reserve
python -B -m phase3.export
```

The [runner](run.py) uses exclusive creation for all registry records. To resume a separate partial run, use `python -B -m phase3.run --folder ./trial-copy --through 20`, then `python -B -m phase3.run --folder ./trial-copy`. The replay flag recomputes all scheduled purchases and account balances and compares existing bytes. Each ten-trial checkpoint identifies its underlying files. The [manifest](runs/manifest.json) lists the checksums. Processing exceptions generate failure logs. Every poor result stays registered.

The [browser test](browser_check.py) uses Playwright and Chromium for both portable pages and the integrated bundle. Run `python -B phase3/browser_check.py` in a browser-enabled Python environment. An optional local service URL as an argument tests the served version.

## What the 150 trials test

| IDs | Group | Comparison |
|---|---|---|
| 1–30 | Partial sales, full exits and recoveries | Monthly resets of original momentum basket |
| 31–55 | Momentum and financial statements | Quarterly momentum |
| 56–75 | Market risk | Monthly resets with no cash overlay |
| 76–95 | Dynamic sizing | Monthly equal weights |
| 96–120 | Forecasts for buying, holding, sizing and trimming | Matching annual, quarterly or monthly controls |
| 121–135 | Treasury and gold allocations | Same stock decisions with reserve held in cash |
| 136–150 | Combinations | Named controls in each specification |

[Plan](plan.json) fixes the control, question, settings and complete target-order fingerprint of each strategy before account evaluation. The study excludes identical trading histories from the previous 100-trial campaign. Previous work already examined the same years, so these tests are exploratory. All rules and relative thresholds are explicit in [plan.py](plan.py) and [engine.py](engine.py).


## Data, execution and interpretation

- Every portfolio spans 15 portfolio years, from the December 31, 2010 close to the December 31, 2025 close. A December reselection counts toward the following portfolio year. The signal occurs one exchange session before execution. There are 12 stock slots, one per issuer and at most two per historical industry. Quarterly rotation can use up to 12, 14, 17 and 20 names over successive decisions. Monthly reviews reconsider the eligible original basket. Temporary exits may return, subject to the specified conditions. The simulator checks the annual ceiling independently for both symbols and security IDs including ETFs.
- [Candidate preparation](../phase2/inputs.py) supplies historical membership, complete 253-close windows, dated identifiers, confirmed SEC observations, sample news and vintage macroeconomic data. Forecast columns are [trained separately](ML.md) with outcomes known strictly before each annual fit. Repaired [valuation-only prices](../phase2/quality/README.md) enter accounting after order selection. [Five ETF series](etf/README.md) accrue distributions through each date. No later outcome, 2026 return or paper result enters historical selection.
- [Accounting](../phase2/accounts.py) uses initial capital of $10,000, fractional long-only exposures and reinvested adjusted-price changes. It nets trades against the existing book and solves for post-fee weights. Idle cash earns zero. Fees apply on purchases and sales, including ETF reserves. Each 0, 10 and 50 basis point simulation has a separate account. A further scenario uses 10 basis points and zero recovery on unresolved holdings. The last day values remaining positions without forced liquidation. The model excludes taxes, broker execution constraints, variable spreads and intraday triggers. The cash/ETF choices in the reserve follow-up were evaluated after the principal tests.
- Summary rates and weights are decimal fractions. The early, middle and recent fields represent cumulative returns in the three consecutive five-year segments. Drawdown is negative. Turnover sums both buys and sales relative to opening account value at each review and averages the sum per year. The [account files](runs/) preserve daily NAV, signal dates, targets, weight reductions, costs and positions. The [flags](flags.csv) retain uncertain valuations. The browser rounds displayed balances, while the downloadable records retain full precision.
- [Exposure controls](exposure.csv), [issuer omissions](STRESS.md) and [reserve attribution](reserve.csv) are diagnostics. Do not combine them with registered performance claims or treat the last five years as an untouched validation period.

