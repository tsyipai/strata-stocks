# Phase 2 valuation audit

From the project root, run `.venv/bin/python -B -m phase2.quality.check`. The audit replays the 113 unresolved holdings in the single 2011–25 window of `frequency/results/positions.csv` against their actual end dates. Repeated exposures across strategies count separately. The check compares old returns against the saved results, verifies the price panel and all observed marks are unchanged, checks idempotency and missing-entry handling, and recreates [impact.csv](impact.csv). The table reports gross holding-period returns before fees.

| Full-year holding | Original | Revised | Unresolved records resolved across all horizons |
|---|---:|---:|---:|
| HES 2023 | 0.00% | +2.90% | 8 |
| SE 2017 | +0.04% | −1.87% | 21 |
| SWN 2017 | −28.74% | −48.50% | 18 |
| FTR 2017 | −39.61% | −84.07% | 2 |

The overlay adds 2,060 daily marks. All 49 repaired records have complete paths. **64 remain unresolved**. This is a check of historical exposure coverage. It does not measure the new model’s performance.

## Evidence and treatment

Call `phase2.quality.overlay.apply(market)` once before evaluating holdings. It preserves entry eligibility, fills only verified gaps and registers the Spectra exchange. Adjusted close ratios include the vendor's dividend and split adjustments. No interpolation, cash substitutes or extrapolation enter the overlay. These later-vintage extracts support economic valuation only. Their original publication times and revision history are unknown. Keep them out of selection, feature engineering and historical information sets.

* For AVB, HES, MRO, PXD, TECH and WRK use [S&P 500 Stocks version 777](https://www.kaggle.com/datasets/andrewmvd/sp-500-stocks/versions/777), archived April 20, 2024. Apply adjusted returns since December 30, 2022 through December 29, 2023 on each existing December 30 price scale. The six annual ratios agree with `recovery/evidence.csv`.
* For [SWN](https://www.kaggle.com/api/v1/datasets/download/jacksoncrow/stock-market-dataset/stocks%2FSWN.csv) and [FTR](https://www.kaggle.com/api/v1/datasets/download/jacksoncrow/stock-market-dataset/stocks%2FFTR.csv) use Jackson Crow's April 2020 Yahoo archive. Apply adjusted returns from April 25 through December 29, 2017. The SWN anchor differs by one cent across vendors ($7.71 versus $7.72), so preserve the original anchor and chain relative returns. FTR’s archived close of $29.40 equals 15 times the original $1.96. Ratios on a single split-adjusted series avoid a spurious 15-fold jump.
* The [February 27, 2017 Spectra Energy 8-K](https://www.sec.gov/Archives/edgar/data/1373835/000119312517057856/d338638d8k.htm) specifies 0.984 Enbridge shares per SE. Filing SHA-256 is `e37acc6c039aa6b7fcf2ca2e058750a124cc01640cd39494a76988f65891ef47`. Both nominal and adjusted February 24 closes were $40.68 in [Quandl WIKI](https://www.kaggle.com/datasets/marketneutral/quandl-wiki-prices-us-equites) (ZIP SHA-256 `adfd226694c6f3ec2c56b585d973764180a39a3ec516601721e90096dc1de94f`). Value fractional shares at [ENB's NYSE USD close](https://query1.finance.yahoo.com/v8/finance/chart/ENB?range=20y&interval=1d) of $41.59 on February 27, then use ENB adjusted returns through December 29, 2017. Ignore fractional cash rounding, taxes and settlement delay. Later quotes under SE cannot prove continuation.

## Limits and reproduction

ARNC (22) requires both the Howmet continuation and the separately distributed Arconic stake. The ARNC/HWM price ratio also changes abruptly on March 27, 2020. Holding HWM alone or using ARNC after ticker reuse would misvalue the position. TEG (4) needs [WEC merger](https://www.sec.gov/Archives/edgar/data/783325/000110465915048374/a15-14883_18k.htm) stub-dividend reconciliation. FRX (17), LO (9), SWY (8), EMC (3) and disputed DHR (1) remain open. Keep unresolved-price sensitivity visible.

`daily.csv` is the only quote input to the overlay. Source and extract hashes are pinned in `extract.py` and `overlay.py`. From this directory run `python3 -B extract.py /path/to/sp777.zip enb.raw.gz FTR.raw.gz SWN.raw.gz` to recreate it. The original compressed feeds are audit inputs only. The live Yahoo endpoint can revise its history. The script requires the pinned snapshots.
