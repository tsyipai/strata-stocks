# Strata | Forecasts and the 2027 paper test

**December 27, 2026** · Open **Forecasts** in Strata.html, or visit `/#targets`. Select a year to inspect all 12 picks. Expand a stock to see its dated sources. Change capital, dates and costs under **Run simulation**. The **Latest five years** comparison includes 2026 through December 24.

## What the test showed

The combined strategy finished behind SPY in four of five full years. Only 16 of its 60 selections beat SPY before costs. Annual refitting hurt relative to keeping the initial model fixed. The evidence does not support putting real money behind the combined strategy.

| Account | 2021–2025 return | Annualized | Worst drawdown | End of $10,000 |
|---|---:|---:|---:|---:|
| Combined, annual refit | +45.23% | +7.75% | −30.22% | $14,523 |
| Combined, December 2020 fit held fixed | +77.19% | +12.12% | −24.77% | $17,719 |
| Outperformance probability alone | +90.81% | +13.80% | −29.08% | $19,081 |
| Upside alone | +91.20% | +13.84% | −36.68% | $19,120 |
| Smallest expected drawdown | +51.96% | +8.73% | −19.19% | $15,196 |
| Earlier annual ensemble | +32.23% | +5.75% | −34.17% | $13,223 |
| Previous year's ten leaders | +74.11% | +11.73% | −21.69% | $17,411 |
| SPY | +95.39% | +14.34% | −24.50% | $19,539 |
| QQQ | +101.77% | +15.07% | −35.12% | $20,177 |

The separate [trailing five-year window](results/targets/trailing.csv) ran from December 23, 2021 through December 24, 2026. It returned **+31.66%** for the combined model, **+68.13%** for SPY and **+76.82%** for QQQ. The earlier endpoint is the last session on or before the anniversary. The upside-only result in this window was +145.66%. That sharp change across two overlapping windows shows how much depends on the particular years. The study did not switch to a winning variant after evaluating the returns.

| Year | Combined | SPY | QQQ | Picks beating SPY |
|---|---:|---:|---:|---:|
| 2021 | +18.61% | +28.73% | +27.42% | 5 |
| 2022 | −15.84% | −18.18% | −32.58% | 4 |
| 2023 | +9.52% | +26.18% | +54.86% | 1 |
| 2024 | +15.77% | +24.89% | +25.58% | 3 |
| 2025 | +14.74% | +17.72% | +20.77% | 3 |
| 2026 through Dec 24 | +5.48% | +9.76% | +11.40% | Pending |

Apple, Microsoft and Nvidia appear in the [complete comparison](results/targets/summary.csv) as high performers chosen with hindsight. SPY and QQQ are buy-and-hold ETF benchmarks. The previous year's ten leaders and earlier annual ensemble are preserved from the preceding study.

## Three supervised learning tasks

Each annual fit uses 105 inputs from prices, markets, dated SEC reports, sampled GDELT coverage and vintage economic releases. X posts and recent sentiment signals remain research-only. No reliable 15-year point-in-time social archive was used. The [protocol](target_protocol.json) fixes the tree settings, the portfolio rules and the weights.

- A LightGBM classifier predicts whether the next 12-month return exceeds SPY. When available, regularized logistic calibration uses the last three annual prediction sets with completed results. The 2021 calibration uses 2017–2019. The 2020 outcome was still open on the decision date.
- A separate quantile regression predicts the 80th percentile of one-year return. The intended exceedance rate is 20%. This estimate can be negative.
- A third regression predicts the expected magnitude of the largest decline from a running peak over that year. Loss magnitudes are positive fractions in CSVs and negative returns in the dashboard. Training requires the entire daily path.

Monthly signals start in December 2010. The first annual validation fit uses 48 completed cohorts. The window grows to 108 and then rolls forward, discarding older cohorts. An outcome must end and be available strictly before the decision. The 2016–2020 forecasts establish the early validation history. The 2021–2025 comparison uses later annual fits, including earlier test years only once fully mature. Research on these historical years predated this protocol. They cannot be called untouched. The prospective 2027 account is the independent test.

Within each signal date, combined ranks weight outperformance probability 50%, upside 25% and smaller expected drawdown 25%. There are 12 equal slots, one per issuer, up to two per historical industry group, with a hard ceiling of 20. Controls are separate hypothetical comparisons. A single combined list is eligible for the paper account.

Signals use the penultimate December session. Execution uses the next close. Adjusted USD prices proxy for total returns. Rebalancing costs 10 basis points on each dollar bought or sold, net of carried positions. Cash proceeds earn zero and merger shares convert into successor holdings. The final valuation assumes no liquidation. Benchmark ETFs and individual stocks exclude trading costs. Taxes, market impact and real fill quality are outside this simulation.

## Accuracy across the eligible universe

| 2021–2025 forecast | Observed / 2,483 | Model error | Training-only baseline | Error reduction |
|---|---:|---:|---:|---:|
| Beat SPY, Brier score | 2,467 | 0.23087 | 0.24068 | 4.08% |
| Optimistic return, 80% quantile loss | 2,467 | 0.09455 | 0.09725 | 2.78% |
| Maximum drawdown, root mean square error | 2,465 | 12.98 pp | 13.11 pp | 1.03% |

Each baseline predicts its training window's observed beat rate, unconditional 80th percentile or mean drawdown. The scores pool measured annual candidates, including unselected names. Monthly labels overlap and all stocks in a given year share market conditions. There are only five annual portfolio decisions. Small improvements can be noise.

Probability calibration actually raised error from 0.22982 to 0.23087. The top fifth by probability averaged 46.81% predicted versus 41.30% observed, below the next group's 48.99% observed. The upside estimate covered 77.54% of realized returns. Average drawdown was estimated at 28.02% versus 25.72% observed. Better average forecast scores did not translate into better high-ranked portfolios.

See [forecast errors](results/targets/validation.csv), [calibration groups](results/targets/calibration.csv), [annual candidates](results/targets/forecasts.csv), [combined picks](results/targets/combined.csv), [trades](results/targets/ledger.csv) and [account paths](results/targets/daily.csv).


## Historical data coverage

The [issuer archive](IDENTITY.md) maps all 102,592 monthly roster entries to an SEC registrant or a dated FDIC certificate and a local share-class key. These keys can follow ticker changes. A reorganization can create a new issuer, and the keys lack independent permanent-security verification. Historical industry assignments cover 102,443 entries. An unknown industry stays explicit. The sector limits use broad SIC-based groups, with a two-day lag for SEC disclosures and an assumed 90-day reporting lag for the two FDIC cases.

[41 new exit records](EXITS.md) join the previous eight transactions. Market prices and conversion proceeds are kept separate. The [symbol checks](results/targets/continuity.csv) require a matching CIK and overlapping prices. Other missing endpoints remain unknown. A confirmed settlement or up to two missing interior closes can support a terminal return when endpoints are reliable. Neither qualifies for drawdown training with a missing path.

| First test fit | Earlier study | New study |
|---|---:|---:|
| Eligible stock-months | 52,400 | 52,413 |
| Missing one-year returns | 1,189 | 627 |
| Missing among stocks leaving the index during the outcome year | 35.93% | 15.36% |
| Missing among stocks staying in the index | 0.89% | 0.61% |

On the 52,400 shared rows the first fit [recovered 562 returns](results/targets/recovered.csv), including 404 through documented settlements, 150 with verified endpoints and a short gap, and eight with restored price histories. All previously measured rows remain measurable. The first fit uses 51,786 returns and 51,613 full paths. Missing exits remain concentrated among former members, so survivor bias is still possible. Membership and price archives include retrospective reconstructions and vendor adjustments.

After the predictions were saved, the evaluation recovered four comparison histories. [DISH and Paramount closes](data/valuation/SOURCES.md) replace stale prices. [Duke Realty and Warner Bros. Discovery](data/valuation/MERGERS.md) use documented terms. These extra records only affect scoring and valuation. They do not feed back into training or pick selection. The Duke series omits at least one $0.28 dividend. The upside comparison assumes a full loss on Silicon Valley Bank for the account. Unverified failure recoveries are excluded from forecast scoring. The combined portfolio had no missing daily marks across the five full years.

## Prospective test and reproduction

The 2027 fit used 52,551 completed return examples and 52,388 full paths through November 30, 2026. The signal still requires prices through December 30. The [paper runner](PAPER.md) and [December 27 seal](results/targets/paper/manifest.json) reserve a single opportunity to record the orders before the next open. Earlier workflows cannot record a competing basket while the seal is present. The snapshot contains no live picks. A missed window must remain missed. Local hashes detect changes relative to a trusted copy. They do not independently attest to when an action occurred.

From the project directory use [the lab environment](README.md), Python 3.12.14 and the pinned dependencies on Linux. Run the following checks offline. The original feature database is regenerated for tests of the earlier studies.

```sh
python -m lab.target_paper check
python -m lab.target_report
python bundle.py
python -m lab.features
python -m unittest discover -s tests -v
```

To reproduce all fits without modifying the sealed project, copy only the source and inputs to a separate directory. From the project root with the same environment active, run the following commands. Keep the sealed working copy for the actual prospective run.

```sh
study=$(mktemp -d)
mkdir -p "$study/lab/paper" "$study/lab/results"
cp strategy.py prices.py "$study/"
cp lab/*.py lab/*.json "$study/lab/"
cp -R lab/data "$study/lab/"
cp -R lab/paper/inputs "$study/lab/paper/"
cp -R lab/results/walk "$study/lab/results/"
mkdir -p "$study/web"
(cd "$study" && python -m lab.targets && python -m lab.target_report)
cmp lab/results/targets/manifest.json "$study/lab/results/targets/manifest.json"
cmp lab/results/targets/daily.csv "$study/lab/results/targets/daily.csv"
```

Serialization can vary by library or CPU. Review [fit dates and model hashes](results/targets/fits.csv) and compare rankings and paths if retraining on another platform. Keep raw observations and reference digests separate from future downloads.

