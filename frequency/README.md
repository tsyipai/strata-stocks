# Reproduce the trading schedule study

Read [the research report](REPORT.md) and [strategy descriptions](STRATEGIES.md). Open `Trading-frequency.html` offline in a current browser, or choose **Trading frequency** in `Strata.html`. The source website route is `/#frequency`.

The project includes the original observations, the SEC confirmation overlay, historical model outputs and all new research results. There is no dependence on market data downloads. Python 3.12 and the original lab environment are sufficient for the replay and export. If starting from a clean project, follow the [dependency installation steps](../study/README.md) and work from `folio/`. Install from `lab/requirements.txt`. No Node build or campaign cache is required for this new study.

To audit the supplied snapshot before regenerating it, run the following with the lab environment active.

```sh
python -B -m lab.target_paper check
python -B -m frequency.verify
```

Reproduction replaces generated research files in `frequency/results`, `web/frequency.js`, `Strata.html` and `Trading-frequency.html`. Use a separate project copy to retain the original for comparison.

```sh
export OPENBLAS_NUM_THREADS=1
python -B -m frequency.run
python -B -m frequency.verify
python -B -m frequency.diagnostics
python -B frequency/export.py
python -B -m lab.target_paper check
```

The optional browser test needs Playwright and a Chromium executable. Run `python frequency/browser_check.py bundle standalone` in a compatible environment. Browser exports include all 288 account summaries and the selected account's complete review log. Prices are in US dollars, return and weight fields are fractions, and annualized Sharpe uses 252 sessions and zero cash yield.

## How to read the registry

- [protocol.json](protocol.json) fixes nine stock ranking rules, eight review policies, 20 distinct names per portfolio year, windows, trading costs and comparisons. [selection.py](selection.py) handles the signal clock and eligibility. [market.py](market.py) handles prices, settlement, cash and fees. [run.py](run.py) joins the two and records the complete grid.
- [Results](results/summary.csv) use the keys `window`, `rule`, `mode`, `freq`. Frequency is reviews per year. `rotate` is the primary schedule. `immediate`, `buffer`, `reset` and `exit` are the four monthly alternatives. The 15-year series carries positions and wealth across year-end. Each five-year series starts from $10,000 in cash. The 2021–25 series therefore has the same starting assumptions as the earlier campaign.
- In [ledger.csv](results/ledger.csv), `used` is the higher of distinct security and ticker counts selected so far and `reserved` also counts slots excluded by trend filters. The latter is constrained by `budget`. Additions and removals show changes in filled target lists by security ID, excluding weight changes. They can reflect corporate actions. Turnover includes all traded dollars on both sides. Unavailable entries remain cash. A position with a stale terminal price is valued at the last available mark. The `zero` return instead assumes a total loss on stale or disputed positions. The `free` scenario waives trading fees. The `stress` scenario charges 50 basis points.
- [positions.csv](results/positions.csv) gives per-position returns, signal ranks, issuer IDs, statement dates, accession numbers and marks. Join to the ledger using all four account keys plus `year` and `entry`. SEC fields can be blank when irrelevant or missing. Coverage and benchmark tables are in the same directory.
- [manifest.json](results/manifest.json) records source and result digests. [verify.py](verify.py) checks the original simulator results independently, including the reference annual selections, fees, price paths and paired statistics. [diagnostics.py](diagnostics.py) generates the two subsequent descriptive checks in [attribution.csv](results/attribution.csv) and [cash_comparison.csv](results/cash_comparison.csv). It checks the accounting identity for each annual contribution and reproduces the monthly exit and weight-reset paths before comparing cash exposures. These checks do not resolve uncertainty in the underlying quotes.
- No research script alters the paper model, frozen inputs or scheduled decisions. The [original paper procedure](../lab/PAPER.md) is independent of research.

