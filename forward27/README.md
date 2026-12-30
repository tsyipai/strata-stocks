# 2027 forward test • Paper portfolios

[Open the portable snapshot](../Paper2027.html) or select **Paper 2027** in Strata. The hosted route `/#paper` reads the current workspace snapshot and checks for a newer one every minute while visible. **Refresh** checks for published data. These are completed daily closes. The browser cannot record orders or contact a broker. Export CSV downloads the values and timestamps shown.

## Schedule and status

The rules for six new simulated accounts are [sealed](ledger/mandate.json) separately from the original. Their mandate checksum is `467264f6f92cd958eb6dc95dbd4e5ea6ecb56708064d140d3d945f552165e511`. The first signal is December 30, 2026, the entry close is December 31 and the last mark is December 31, 2027. At setup all accounts were pending with **no selections and no observed returns**.

| Account | Starting capital | Decision | Frequency |
|---|---:|---|---|
| A | $10,000 | Original three-forecast ML portfolio | Annual, separate original jobs |
| B | $10,000 | 12 momentum leaders, linear rank weights | Annual |
| C | $10,000 | 8 momentum leaders, equal weights | Annual |
| D | $10,000 | 12 cash-backed value slots | Quarterly |
| E | $10,000 | 12 sales growth slots with ML downside exits | Monthly |
| F | $10,000 | SPY | Buy and hold |
| G | $10,000 | QQQ | Buy and hold |

These are seven comparisons, each with its own capital and limit. Never pool their picks as one portfolio. B–E use the [four Phase 2 policies](SIGNALS.md), with one issuer and at most two stocks per industry in each basket. Neither a Phase 3 winner nor a later data correction can replace them. The new signal clocks use updated prices but a fixed December 27, 2026 universe, sector map, financial statements, economic observations and news. This makes D largely a quarterly weight reset. The model in E uses a fixed pre-2026 training window and new price signals. Do not assume exact equivalence to historical tests with changing filing and membership data.

The **Update Strata paper portfolios B–G** task runs in the source workspace on weekdays at **8:30 p.m. New York time** from December 30, 2026 through December 31, 2027. It checks both seals, runs the B–G sync and verifies the chain. The original A schedule and files are independent. The display reads its official original snapshots only, so A's last value may predate the other accounts. A's holdings show initial weights. The offline files remain snapshots. Extracting this archive does not install automations or grant access to the live workspace.

## Accounting and failure handling

- Signals use the penultimate session of their review month. They can be recorded only from 4:15 p.m. on that date until before 9:30 a.m. on the next session, in New York time. All purchases use the subsequent close. No missed decision can be reconstructed later. If opening selection is missed, B–E stay unstarted and F/G can still run. A missed later review leaves the existing book unchanged.
- D reserves at most 12, 14, 17 and 20 unique stocks across the four decision dates. E liquidates holdings ranked in the bottom 30% by the downside model and leaves the slots in cash through year-end. All strategy accounts charge 10 basis points per dollar traded and use fractional holdings. Cash earns zero and ETF comparisons carry no transaction fee.
- Marking can catch up completed sessions using dated, previously recorded decisions. Observed adjusted close ratios from the same quote vintage drive each holding. The code carries an unpriced holding at its last value and flags the affected account. If an existing holding is unpriced the entire rebalance is skipped. An unpriced new slot stays in cash. Transactions, warnings, fee totals and observations are retained. Unresolved mergers, delistings, symbol changes and vendor revisions may distort results. Verify flagged outcomes before interpreting returns.
- The [free quote feed](PRICES.md), market calendar, automations and workspace availability are dependencies. Timing and performance are not guaranteed. The scheduler is instructed to retry a provider failure once within the valid window. Issued decisions and dated snapshots are created exclusively with evidence hashes and chain links. Local digests cannot independently prove publication time or prevent malicious removal of a last record.

## Commands from the project root

Use the existing project Python runtime. The read-only command is `.venv/bin/python -B -m forward27.run check`. The original A check is `.venv/bin/python -B -m lab.target_paper check`. The B–G `publish` command updates the website JSON, JavaScript and portable tracker from verified records. The scheduled `sync` command is the only one needed for regular B–G operation in the original workspace. It does not modify A. There is no date override and no broker integration.

Test with `.venv/bin/python -B -m unittest forward27.test_signals forward27.test_prices forward27.test_run`. A synthetic full-year lifecycle runs in a temporary directory with fabricated quotes and securities. The [original paper documentation](../lab/PAPER.md) describes account A.

