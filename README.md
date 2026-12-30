# Strata Stocks

Strata is a research project for testing stock selection, portfolio construction and selling rules against market benchmarks. This repository contains the research code, tests, methodology, historical simulations and interactive reports through Phase 9. It places no trades.

[Open Strata Stocks](https://strata-stocks.deepgibbon512.chatgpt.site) · [Phase 9 report](https://strata-stocks.deepgibbon512.chatgpt.site/phase9/Results.html) · [2027 tracker](https://strata-stocks.deepgibbon512.chatgpt.site/#portfolios)

**For offline use**, download the [repository ZIP](https://github.com/tsyipai/strata-stocks/archive/refs/heads/main.zip), extract it and open `index.html` in a modern browser. The eleven reports run locally. No sign-in, Python installation or network connection is needed to view them.

## Latest results

[Phase 9 findings](phase9/README.md) · [Decision protocol](phase9/DESIGN.md) · [250 experiments](phase9/Trials.csv) · [Finalists](phase9/results/assessment.csv)

Phase 9 tested 230 annual stock policies and 20 transfers to separate groups of companies. The cash-flow and low-volatility finalist grew 16.23% annually in 2021–25, versus 14.34% for SPY. Its 0.893 Sharpe ratio fell short of 0.90. It beat SPY in one of four transfer tests. None of the six finalists met the full advancement criteria.

## Earlier results

[Phase 8 findings](phase8/README.md) · [Decision protocol](phase8/DESIGN.md) · [200 experiments](phase8/Trials.csv) · [Finalists](phase8/results/assessment.csv)

Phase 8 compared 170 policies and 30 transfer tests across five country ETFs. None of the eight finalists cleared the full criteria after accounting for costs and multiple comparisons. The historical stock basket used a January entry so annual purchases stayed within the 20-name limit. See the [stock replay](phase8/stocks/README.md) and [model assessment](phase8/ml/README.md).

| Study | Interactive report | Data |
| --- | --- | --- |
| [9 · Financial statements and stock selection](phase9/README.md) | [Interactive report](https://strata-stocks.deepgibbon512.chatgpt.site/phase9/Results.html) | [250 experiments](phase9/Trials.csv) |
| [8 · Recovery and position sizing](phase8/README.md) | [Open after download](phase8/Results.html) | [200 experiments](phase8/Trials.csv) |
| [7 · Selling frequency](phase7/README.md) | [Open after download](phase7/Results.html) | [78 configurations across markets](phase7/Trials.csv) |
| [6 · Market regimes and probability calibration](phase6/README.md) | [Open after download](phase6/Results.html) | [300 trials](phase6/Trials.csv) |
| [5 · Additional signals and portfolio tests](phase5/REPORT.md) | [Open after download](Phase5.html) | [250 trials](phase5/summary.csv) |
| [4 · Selling and buying back](phase4/REPORT.md) | [Open after download](Phase4.html) | [200 trials](phase4/summary.csv) |
| [3 · Portfolio design](phase3/REPORT.md) | [Open after download](Phase3.html) | [150 trials](phase3/summary.csv) |
| [2 · Selling and data quality](phase2/REPORT.md) | [Open after download](Phase2.html) | [100 trials](phase2/summary.csv) |

Additional studies include [trading frequency](Trading-frequency.html), [alternative data](alternatives/Results.html), [forecasting downside risk](regime/Results.html) and the [original model lab](lab/REPORT.md). GitHub displays HTML as source or a download. The index opens the interactive versions locally.

## Code and reproducibility

The published comparison tables and reports can be checked without external data. From the extracted directory run the following with Python 3.12.

```sh
python -B verify_release.py
```

The check verifies file hashes, Python syntax, local dashboard links and Phase 8–9 experiment counts. It also checks the schema of the changing [paper status](dashboard/status.json), the sole data file excluded from the static checksum list. Run `node dashboard/test.cjs` for dashboard interaction checks. These checks do not retrain models.

The hosted dashboard reads a small status file from this repository at page load and falls back to its dated, embedded snapshot if unavailable. Each entry contains only a mark date, return since funding and status in A–J order. No selections, holdings or ledger files are published. The website has no authority to change portfolios or place orders.

The [original project guide](PROJECT.md) and individual phase notes describe the full research workspace. Some links and commands in those notes depend on local inputs or generated snapshots. This public copy intentionally omits raw vendor archives, news and social captures, logos, local model caches, account snapshots, mandates, ledgers and scheduling state. The original combined Strata dashboard embeds those assets and is omitted. The public starting page is the root `index.html`. The `web/` directory contains source for the original application.

Full training and simulation require the corresponding data archives and phase-specific dependencies. For example, [Phase 8](phase8/README.md) uses the exact source vintages described by the [input manifest](phase8/inputs.json) and [stock provenance](phase8/stocks/provenance.json). A fresh download of market history may contain later revisions. The repository does not activate any paper account or scheduled task.

Historical results reflect previously studied data, model choices and simulated execution. They do not demonstrate future returns. See [source notes](SOURCES.md) and the [Inter font license](web/OFL.txt).
