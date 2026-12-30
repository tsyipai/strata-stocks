# Strata Model lab

**Forecasts** · Open `/#targets` or choose Forecasts in Strata.html to inspect the three predictions, rolling tests and 2027 paper account. Read [the results and verification steps](TARGETS.md) and [the paper procedure](PAPER.md). The combined model trailed SPY. The prior studies remain accessible.

**Earlier training audit** · Select **Training** or open `/#training` for the annual retraining study. See [the audit report and reproduction steps](TRAINING.md) for reviewed prices, completed return labels, actual acquisition terms and sensitivity to missing data. The earlier figures below remain available for comparison.

Open **Strata.html** and select **Model lab**. The interactive study runs locally with the included data. The original Dow model remains available under Overview. The two studies are separate accounts. See [the findings and limitations](REPORT.md).

## Rebuild the lab offline

Start in the directory containing `bundle.py`. The commands below use Python 3.12 on Linux. Downloading the dependencies once needs network access. Subsequent runs use local inputs. On Windows or macOS use the platform's matching XGBoost distribution in place of the Linux CPU wheel. Load serialized models only from trusted sources.

```sh
python3.12 -m venv .labenv
. .labenv/bin/activate
python -m pip install -r lab/requirements.txt
python -m lab.features
python -m lab.replay
python -m lab.audit
python bundle.py
python -m unittest discover -s tests -v
python -m lab.forward check
```

- `lab.features` builds **lab/data/research.duckdb** from the bundled inputs. Tables are panel, roster, filings, vintages and news. The training view enforces the fit cutoff. The larger database is generated locally to keep the download small.
- `lab.replay` uses the included monthly predictions without refitting. `lab.audit` adds the coverage controls, stress tests, VectorBT reconciliation, trailing five-year returns and 5,000 simulation results. Run it after every replay to update the website.
- For a full retrain, run **`python -m lab.learn`** between features and replay. Run it in a working copy to preserve the original fitted estimator, rankings and results. The study uses a fixed seed, deterministic tree settings and limited CPU parallelism. Different libraries, hardware or floating-point rounding may affect close rankings. Training metadata includes measured runtime.
- `python -m http.server 3000 --bind 127.0.0.1 --directory web` serves the app locally. The route is `/#lab`. To run the optional browser suite, install Playwright and Chromium, then run `python lab/browser_check.py http://127.0.0.1:3000/ bundle` and `python tests/browser_check.py http://127.0.0.1:3000/ bundle`. The standalone check serves the HTML in isolation and blocks additional resources.
- The folder **lab/results** contains predictions, test statistics, annual positions, turnover-adjusted daily accounts, quote incidents and diagnostic CSVs. Returns are decimal fractions. The **score** column in picks is a rank on a 0–100 scale. It is neither a probability nor a return forecast. The extra factor ranks describe inputs at selection. They are not attributions of how the model arrived at a score.

## Prospective 2027 paper account

The current run is documented in [PAPER.md](PAPER.md). The earlier five-model ensemble remains available in `lab/paper/model.joblib` for comparison. Recording a second basket is disabled while the Forecasts account is sealed.

## Data lineage and optional re-collection

All standard simulations use the included extracts. The downloads below are optional. Work on a copy, check source terms, respect rate limits and retain the original snapshot. Availability and corrections can change the historical result.

- **Membership** comes from [fja05680/sp500](https://github.com/fja05680/sp500) under the [included MIT license](data/roster-license.txt). Historical Components, Ticker Intervals and Current Components map to history.csv, intervals.csv and current.csv. `python -m lab.universe` reconstructs the monthly rows against the original adjusted SPY calendar, with the latest incomplete month omitted. Reconcile every roster change and update SEC issuer mappings before extending the history.
- **Prices** use Yahoo Finance daily adjusted closes, [Stock Analysis](https://stockanalysis.com/), [Nasdaq/Quandl WIKI](https://www.kaggle.com/datasets/marketneutral/quandl-wiki-prices-us-equites), [Jackson Crow](https://www.kaggle.com/datasets/jacksoncrow/stock-market-dataset) and [Larxel](https://www.kaggle.com/datasets/andrewmvd/sp-500-stocks) archive versions 70, 315 and 1023. See [per-symbol sources](data/quote_sources.csv), `quotes.py` for exclusions and links, and `supplement.py` for later bridges. The original Dow study supplies SPY, QQQ and specific predecessor histories. `collect.py` implements cached collection. A full price refresh requires the WIKI ZIP and legacy data, both Yahoo and Stock Analysis caches, and reviewed mappings. With these in place, run `lab.archive`, `lab.bridge`, `lab.quotes` and `lab.supplement` in order. These archives lack authoritative delisting returns.
- **Financial statements** use [SEC EDGAR](https://www.sec.gov/search-filings/edgar-application-programming-interfaces). [FUNDAMENTALS.md](FUNDAMENTALS.md) covers the issuer crosswalk, the compact accession archive, financial formulas, lags, collection and known limitations. `python -m lab.fundamentals` rebuilds the financial panel offline.
- **Economic observations** use [Philadelphia Fed real-time data](https://www.philadelphiafed.org/surveys-and-data/real-time-data-research/real-time-data-set-for-macroeconomists) as a free vintage archive. `python -m lab.vintages ../fed-cache` loads the archived workbooks. A monthly or quarterly vintage waits through the full reference month or quarter and seven more days. Archived values, observation periods, vintage columns and delayed screen dates are in [vintages.csv](data/vintages.csv).
- **News and social posts** follow [NEWS.md](NEWS.md). `python -m lab.news build` reconstructs historical features from archived aggregates. The pilot audit can use the separate SEC CSV one directory above this project via `python -m lab.news audit --pilot ../SEC-archive-pilot.csv`. FinBERT weights and raw GDELT ZIPs are unnecessary to run the historical study. Keep private social archives outside the web directory. Review licensing before republishing any third-party data.
- **Paper inputs** come from `lab.prepare_paper`. The bundled files are the snapshot of record. A reconstruction in a separate directory uses the archived GDELT and Fed caches via `python -m lab.prepare_paper ../paper-rebuild ../gdelt-cache ../fed-cache`. Compare source hashes before using a new snapshot.
