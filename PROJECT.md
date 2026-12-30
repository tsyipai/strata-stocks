# Strata · annual US equity research

**New source assessment** · [Findings and data](enrichment/README.md) · [Downside forecast comparison](enrichment/comparison/results.csv) · Use Market desk → Sources for ticker-tagged releases, direct market indicators and FINRA data.

**Market desk** · [Ten paper accounts](MarketDesk.html) or `/#desk` · [Operating guide](desk/README.md) · [H–J rules](next27/README.md) · [Public market archives](observatory/README.md). These are $10,000 simulations. The original seven mandates are unchanged.

**250 trials** · [Explore the latest study](Phase5.html) or `/#phase5` · [Findings](phase5/REPORT.md) · [All results](phase5/summary.csv) · [Audit and replay](phase5/README.md). No strategy qualified for promotion.

**Paper 2027 · original A–G** · [Offline snapshot](Paper2027.html) and [schedule, policies and limitations](forward27/README.md). The source website route is `/#paper`. The original annual portfolio remains independently sealed. B–E are additional stock strategies and F/G track SPY and QQQ. All use simulated capital.

**Leaderboard · 200 trials** · [Interactive explorer](Phase4.html) or `/#phase4` on the source site. Read [the findings](phase4/REPORT.md), [study protocol](phase4/PROTOCOL.md), [audit](phase4/AUDIT.md) and [replay guide](phase4/README.md).

**150 trials** · [Interactive explorer](Phase3.html) or `/#phase3` on the source site. See [the findings](phase3/REPORT.md), [results](phase3/summary.csv), [independent verification](phase3/AUDIT.md) and [replay instructions](phase3/README.md). None of these historical variants was added to the paper experiment.

**100 trials** · Open [Phase2.html](Phase2.html) or choose **100 trials** in Strata. Inspect the 2011–2025 simulations, the selling and replacement comparisons, 20 trained forecasting models and all ten reviews. See [the findings](phase2/REPORT.md), [all results](phase2/summary.csv), [strategy references](phase2/STRATEGIES.md) and [reproduction guide](phase2/README.md). No strategy met the full set of risk and return goals. The 2027 paper experiment remains sealed.

**Trading frequency** · Open `Trading-frequency.html` for the 2011–2025 study or choose **Trading frequency** in `Strata.html`. Compare annual, twice-yearly, quarterly and monthly buying and selling under the 20-stock annual limit. View [research findings](frequency/REPORT.md), [established strategies](frequency/STRATEGIES.md) and [reproduction steps](frequency/README.md). The 2027 paper account remains unchanged.

**50 trials** · Open `Strata.html` and choose **50 trials** or visit `/#campaign`. Read the [evaluation](study/REPORT.md), [five reviews](study/REVIEWS.md) and [reproduction guide](study/README.md). Four original simulations beat SPY. No result survived the multiple-testing correction. The [filing audit](evidence/REFIT.md) materially changed the ML results. The 2027 paper experiment and its schedules remain frozen.

**Forecasts** · Open `/#targets` or choose Forecasts in Strata.html to inspect the three predictions, rolling tests and 2027 paper account. Read [the results and verification steps](lab/TARGETS.md) and [the paper procedure](lab/PAPER.md). The combined model trailed SPY. The prior studies remain accessible.

**Earlier training audit** · Select **Training** or open `/#training` for the annual retraining study. See [the audit report and reproduction steps](lab/TRAINING.md) for reviewed prices, completed return labels, actual acquisition terms and sensitivity to missing data. The earlier figures below remain available for comparison.

Open **Strata.html** in a modern browser. It contains the dashboard, charts, example research and price paths. It can run offline. The source version lives in **web/**. No account, API key, paid subscription or brokerage connection is needed for the included study.

## Model lab · expanded S&P 500 study

Select **Model lab** in the navigation or append `#lab` to the site URL. The new study uses historical S&P 500 membership, lagged financial statements, archived economic data and sampled news. Explore 12 portfolios, compare them against the market, inspect annual picks and export CSVs. See the [new findings](lab/REPORT.md) and [reproduction and 2027 paper workflow](lab/README.md). The dashboard opens to the earlier study by default. The Model lab keeps its own picks, simulations and training records.

## Original Dow study

The five full test years turned $10,000 into **$16,454** in the model, versus **$19,539** in SPY. The model had smaller drawdowns. The evidence supports further paper testing only. Read [the research report](RESEARCH.md) for the comparison, 2,000 random rankings, limitations and references.

## Use the dashboard

- **Overview** starts on the 2021–2025 holdout. Select the date range for 2026 through December 24, individual years, or the entire simulated history. **Run simulation** changes capital, annual date range and fees. Each independent run starts in cash. This can give a slightly different first year than taking a slice of a portfolio already invested.
- **Compare** adds a stock or the prior top 10 Dow portfolio. The chart uses adjusted daily prices. Hover or use arrow keys to see each session. The market comparison table includes retrospective stock leaders. Their selection uses knowledge of the period’s results.
- **Annual picks** shows the original order, entry and ending weights, price trends and gross returns. Open a holding to see the factor percentiles and coverage in the current feed. The overview’s top five are sorted by realized return among the 12 original selections. Every year is capped at 20 stocks and ETFs combined.
- **Research feed** shows 12 company news items and 15 finance snapshots. Add personal text, an X export with cashtags, or a JSON file produced by the importer. Browser imports are stored locally where supported. Deleting local storage or moving the file can lose these additions. Avoid importing sensitive content. The Python importer also supports CSV, news RSS/Atom and finance HTML. See [source instructions](SOURCES.md).
- **Export** downloads the simulation’s daily values, annual results or pick history as CSV. The picks page also has a single-year export.

The program never places orders. It has no scheduled tasks. Data is a snapshot until an operator refreshes it. Do not interpret the demo as live trading.

## Reproduce the study without network access

The bundled snapshot contains 4,776 sessions from January 2008 through December 24, 2026. Extra early data supports lookbacks. Training uses 2011–2020, including forward-only validation during 2015–2020. Testing uses 2021–2025. There is also a separate 2026 replay using unchanged weights. No social or news feature is fitted on later observations.

Use Python 3.12 with the packages in requirements.txt. From this folder, the first line below installs dependencies if needed. All following commands run offline.

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -p 'test_[aps]*.py' -v
python build.py
python bundle.py
python -m http.server 3000 --bind 127.0.0.1 --directory web
```

The last command serves the site locally on port 3000. Alternatively, open the newly built Strata.html. Optional browser tests require Playwright for Python and a local Chromium executable. Run `python tests/browser_check.py bundle` for the standalone HTML and `python tests/browser_check.py http://127.0.0.1:3000/` while serving the site. The bundled test supplies the file as an isolated HTTP response and blocks other requests.

## What is in the files

| File | Purpose |
|---|---|
| strategy.py | Historical eligibility, ranked signals, nonnegative ridge training, annual orders and trading costs |
| data/frozen.json | Original weights and dated stock and benchmark selections. A changed fit or list stops the dashboard build |
| data/adjusted.csv.gz | Compressed daily USD adjusted closes. Only within-ticker ratios are meaningful |
| data/dow.csv, UNIVERSE.md | Historical annual Dow rosters, ticker changes, sectors and sources |
| results/holdout.csv | Five fixed calendar years, 2021–2025, including three individual hindsight stocks |
| results/trailing.csv | Overlapping five-year period to the latest close, based on existing accounts |
| results/annual.csv, results/daily.csv | Continuous yearly returns and daily balances on a $10,000 start. The final 2026 row is partial |
| results/picks.csv | All 72 selections for 2021–2026. Factor columns are percentiles from 0 to 100 |
| results/training.json | Cross-validation correlations, fitted weights, exclusions and random simulation statistics |

Returns and weights in the Python CSVs are decimals. The dashboard CSVs show percentage strings. Daily balances are USD. Annualized volatility uses the sample standard deviation of daily returns times the square root of 252. Annualized growth uses actual elapsed days divided by 365.2425. Net returns include 10 basis points per dollar bought or sold by default and no liquidation. Weights drift between December rebalances. Strategy drawdowns are measured at daily closes.

## Refresh and paper tracking

For personal research, run the following after a completed market session. The example uses the most recently completed close that the provider has made available. Inspect the printed endpoint and any missing-price warnings. Never treat stale prices as a live quote.

```sh
python prices.py && python assemble.py && python build.py && python bundle.py
```

The download uses the public Yahoo Finance chart endpoint. This unofficial endpoint may change, throttle or stop working. The downloader chains new adjusted returns to the last stored close and keeps prior observations in place. A failure can require a trusted replacement feed with the same symbols and trading dates. The assembler checks duplicate dates, known session counts, missing prices and the annual roster before atomically promoting a candidate. It cannot guarantee correctness of every vendor adjustment or identify every future unscheduled closure. Archive the working folder before replacing data manually. The chart displays the updated dates after reloading. To refresh the research feed separately, see [SOURCES.md](SOURCES.md) and rerun the bundler.

The Dow runner is inactive for 2027. The sole prospective selection uses the [sealed forecast model](lab/PAPER.md). Keep the sealed copy separate from experiments and data refreshes.

## Data provenance and reuse

The main snapshot was obtained on December 27, 2026 from Yahoo Finance. The original Alcoa, pre-merger DuPont and Walgreens series have separate archived inputs. The optional legacy.py documents the exact sources, adjustments and chaining points. Run it only in a separate scratch folder if rebuilding those historical inputs. See [UNIVERSE.md](UNIVERSE.md) for corporate action caveats.

The Inter font is distributed under the included [OFL](web/OFL.txt). Company identifiers use ticker images from [nvstly/icons](https://github.com/nvstly/icons) for identification. Trademarks belong to their owners. This is a private research prototype. Verify data, news and icon rights before public or commercial redistribution.
