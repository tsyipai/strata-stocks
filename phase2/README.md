# Strata Phase 2 • Reproduce the study

Open **Phase2.html** offline in a modern browser. The combined dashboard is **Strata.html** → **100 trials**. The website uses the route `/#phase2`. The **Selling decisions** tab links paired strategies and compares exit decisions at equal exposure. **Export results** downloads all 100 summary rows. The standalone file includes all trial charts, target lists, signal dates and trade outcomes.

Start with the [report](REPORT.md), [strategy guide](STRATEGIES.md), [data repairs](quality/README.md), [model definitions](ML.md), [random portfolio methods](RANDOM.md) and [ten research reviews](REVIEWS.md).

## Audit the delivered archive

Run commands from the extracted `folio/` directory. The saved study requires no online data source, brokerage access or API key. Use Python 3.12 on Linux x86-64. If the previous Strata environment is available, activate it. For a new environment, install the open source dependencies.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r lab/requirements.txt numba==0.68.1
export OPENBLAS_NUM_THREADS=1
```

The independent checker can run without generating a new model or touching any paper account. It rebuilds the feature and truth tables from the archive, validates training clocks, prediction ranks and forecast errors, checks the selection limits and price statuses, then calculates account balances using a separate fee solver. It verifies all locked orders and paired tests. It shares the historical data and the valuation sources. It does not independently select new stocks or refit every estimator. The tests include a separate fit of one model, date and eligibility checks, sell thresholds, replacement limits, delayed exits and future-price perturbations.

```sh
python -B -m lab.target_paper check
python -B -m unittest phase2.test_ml phase2.test_sells
python -B -m phase2.check
```

Compare the output to [verification.json](verification.json). The paper seal is `492028de37c7ed401199e13256672f23d140ee06853f924d8087b864e4c71564`. The archive contains the existing paper protocol and its sealed historical references. Extraction does not create jobs or grant access to the original workspace.

## Regenerate and resume

For full reproduction, work in a separate copy. The first three commands regenerate inputs, prediction files and random controls. The runner refuses drift in the [plan](plan.json), decision fingerprints, model scores, data and valuation hashes. A different architecture, dependency or numerical library can change bytes. Preserve the original lock and compare any differing rebuild separately.

```sh
export OPENBLAS_NUM_THREADS=1
python -B -m phase2.inputs
python -B -m phase2.ml
python -B -m phase2.randoms
python -B -m phase2.run --replay
python -B -m phase2.check
python -B -m phase2.analysis
python -B -m phase2.export
python -B -m lab.target_paper check
```

The [reproduction log](reproduction.log) records the clean run in the research environment. The replay flag recomputes every account and checks it against the existing records byte for byte. To start a second run from the saved inputs and scores without altering the published registry, choose a new output folder. The second command resumes where the first left off.

```sh
python -B -m phase2.run --folder ./trial-copy --through 10
python -B -m phase2.run --folder ./trial-copy
```

The runner records results and conclusions using exclusive file creation. Each group of ten produces a checkpoint with the ten individual hashes, cost and control comparisons, worst-price coverage, and the next planned action. Execution failures create dated logs. Underperforming trials remain in the sample. The full run adds the [journal](runs/journal.json), [paired tests](runs/family.json) and [result digests](runs/manifest.json). The [review notes](notes.json) interpret checkpoints separately after running the study. No results modify a later trial.

To audit the earlier valuation coverage, run `python -B -m phase2.quality.check`. To test offline pages, install Playwright and Chromium and run `python -B phase2/browser_check.py` using an environment with access to the browser. The charts use balances rounded to cents. The account JSON files and analysis retain numerical precision.


## Portfolio conventions and files

- [Inputs](inputs.py) span December 2009 through November 2025. Training begins with the earlier data. The 15 portfolio years run from the December 2010 closing auction to December 2025. The December rebalance counts toward the coming portfolio year. Every signal precedes its execution by a trading session. The system never uses a 2026 or 2027 return. [Coverage](coverage.csv) counts signals and usable labels. [Survival](survival.csv) separately compares eligibility and outcomes for membership spells that ended by the cutoff.
- [Decisions](engine.py) use eligible constituents with a mapped issuer and 253 valid closes. Ranks are relative to that month's cross-section, with missing values neutral for rank blends. A missing raw fundamental cannot trigger a comparison. The historical industry cap is two and the issuer limit is one per basket. Both reserved symbols and reserved security IDs count toward the 20 annual limit. Corporate-action proceeds are valued as inherited property.
- Annual momentum ranks the earlier 231 sessions of the 252-session window. Monthly resets can restore eligible original names, except after a deliberate sale. A signal-based sale prohibits re-entry for that portfolio year. Stops observe monthly signals and original fills. The volatility stop uses twice the estimated one-month standard deviation, floored at 8%. It does not use intraday high-low ranges. Replacements retain eligible incumbents before seeking new leaders. They can exhaust the annual budget early or leave slots empty. [Definitions](plan.py) include the primary control for each trial.
- [Accounts](accounts.py) start at $10,000. Positions are fractional and long only. The engine nets existing positions and charges on both purchases and sales using post-cost capital. Cash earns zero. The base rate is 10 basis points, with separate 50-basis-point and no-cost books, plus a 10-basis-point book with unresolved positions written off. Daily values include dividends through adjusted prices, subject to vendor coverage. There are no taxes, explicit liquidity or borrowing costs, intraday stops or closing-auction slippage beyond these assumptions. Prior marks can be stale, as reported in [flags](flags.csv).
- [Summary](summary.csv) uses fractions for returns and weights. The percentile is 0–100. The main CAGR and Sharpe use net returns. Drawdowns are negative. Stress, zero and free are cumulative alternative-account returns. Early, middle and recent are five-year cumulative returns. Turnover is annual dollars bought and sold divided by opening capital at each rebalance, summed and averaged over 15 years. Exposure is the mean invested fraction at reviews. [Annual](annual.csv) pairs each result with its control and both ETFs. All transactions, outcomes and daily balances are in the corresponding JSON file in [runs](runs/).
- The [supplementary analysis](analysis.py) reconstructs exposure-matched cash controls for all 35 permanent sell-to-cash policies. It also leaves each issuer out of the highest-return portfolio and its reference in turn. These retrospective diagnostics are separate from the 100 locked tests.

