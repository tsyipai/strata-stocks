# Independent portfolio accounting

From the project root, use the lab Python environment and run the following offline checks.

```sh
python -m lab.ledger
python -m unittest discover -s tests -p 'test_lab_ledger.py' -v
```

The ledger starts with the annual orders in `lab/results/picks.csv` and the adjusted closes in `lab/data/quotes.parquet`. It reconstructs holdings independently of the model and replay code. Only after calculating account values does it compare them with `lab/results/daily.csv`. A difference above $0.000001 or a missing reference session aborts the rebuild.

For this snapshot, all 18,036 daily balances across 12 models matched within $0.0000005, the rounding precision of the saved daily file. The 72 annual portfolios contain 864 selections from 2021 through December 24, 2026. The comparison covers every model in the orders file. The seven benchmark and individual-stock columns in the daily file have no lab orders and are outside this check.

## Reading the reports

- [Ledger](results/ledger.csv) has one row for each selected ticker and each additional exit. Opening and ending amounts are USD. Positive `traded` means a buy. Negative means a sale. Retained names trade only the difference needed to rebalance. Fractional units use adjusted prices, so they represent reinvested distributions and splits. Actual broker share counts can differ.
- [Reconciliation](results/reconciliation.csv) shows opening and closing account values, dollar fees, cash, and the largest absolute daily difference per model and year. Here `traded` is total dollars bought plus sold. Dividing by opening wealth gives `turnover`, which can approach 2 for a full replacement. `missing_days` counts sessions with any missing selected quote. `missing_quotes` counts all missing ticker-session pairs, including the entry date.

Each model starts with $10,000 cash. A bisection search finds the equal dollar allocation that funds all positions and fees of 0.10% per dollar traded. The entry close shows the balance before the new fees. The next daily mark includes the trades and fees. Units then stay fixed through the calendar year. There is no final liquidation.

## Missing prices and limits

An unavailable entry reserves an equal cash allocation with no buy fee. Interior gaps carry the previous quote. Terminal gaps hold the last mark flat until the rebalance, when the ledger flags an assumed sale at that stale price. Identified failures of SIVB, SBNY and FRC instead receive zero value from the failure date if their series ends early.

Eight selections across ATVI, CERN, CTXS, INFO and TWTR required a last-price assumption. The next rebalance therefore includes eight assumed stale exits. For example, ATVI contributed 53 missing sessions to the 2023 ensemble. Actual merger proceeds and timing could change returns. Agreement checks the arithmetic given these assumptions. It cannot establish data completeness, actual trade execution, or future performance.

## Reuse

```python
from lab.ledger import reconstruct

trades, checks, balances = reconstruct(quotes, picks, daily=None, capital=10000, bps=10)
```

Use a wide adjusted-close DataFrame with ISO dates or a daily DatetimeIndex. Include every trading session through the intended endpoint. Each order needs `model`, `year`, `ticker` and `trade` or `entry` for the previous December’s final session. Supply one to 20 unique tickers each year, with no skipped years within a model. If present, `weight` must be equal and `signal` must precede the trade. An optional wide `daily` DataFrame contains reference USD balances by model. The returned balances use ISO date strings as the index. This function writes no files.
