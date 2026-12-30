# International equity test data

[Daily adjusted closes](prices.csv) · [Corporate action checks](checks.csv) · [Source URLs and SHA-256 digests](manifest.json)

Two US-listed iShares ETFs provide geographically distinct checks on a US equity timing rule. **EFA** tracks developed equities outside the US and Canada. **EEM** tracks emerging markets. Both trade in USD on NYSE Arca. They share a vendor and systemic equity risks, so their histories offer two exposure tests with correlated outcomes. Choosing funds that survive to the present can introduce selection bias.

Both series cover every one of the **5,535 US trading sessions** from January 2, 2004 through December 31, 2025. Each yields 5,534 adjacent closing returns. The first observation sets a starting value. Neither series uses fills or interpolation. The ordered dates match the archived Phase 6 US daily reference and its [Phase 7 copy](../data/daily.csv). The verifier compares exact dates, checks immutable file hashes and verifies a separate hash of the date column in ISO format with one newline per date.

## Price treatment

We captured the Yahoo Finance daily chart responses on December 29, 2026 at 06:56:41 UTC. The [manifest](manifest.json) records request URLs, raw response digests, retained data hashes and reconciliation results. The parser converts the exchange timestamps to New York session dates and checks the instrument type, symbol, currency, exchange and granularity. The retained numbers in `prices.csv` are the vendor's adjusted closes in USD, preserving floating-point precision. Compute returns from their ratios. Reapplying distributions or splits would double count them.

The [audit data](checks.csv) record split-adjusted closes, per-share distributions in USD on the ex-date and split ratios. A dividend of zero or a split ratio of one indicates no corresponding event in that session. The audit compares each adjusted close ratio with the current close divided by the previous close less the current dividend. This checks consistency with the vendor's backward adjustment convention using a second field and the reported events from the same response.

| ETF | In-window dividend events | Three-for-one split dates | Largest absolute error per daily ratio |
|---|---:|---|---:|
| EFA | 41 | June 9, 2005 | 0.00808166 bp |
| EEM | 44 | June 9, 2005 and July 24, 2008 | 0.01007238 bp |

Yahoo grouped an additional EEM dividend of $0.013444 from December 31, 2003 under the January 2, 2004 key. The parser uses the embedded ex-date to exclude this one earlier distribution. It rejects other mismatched event dates. This exclusion leaves the retained prices unchanged.

These data are retrospective. A later dividend or correction can rescale the historical adjusted levels, so use returns or scale-invariant signals after the session closes. A decision based on a closing price needs a later execution time. The archive cannot establish which revisions were available in real time. Returns reflect the US trading session, underlying foreign assets, exchange rates and possible differences between ETF prices and net asset value. A local market can be closed during a US trading session.

## Offline verification

Run from the directory containing the `phase7` package.

```sh
.venv/bin/python -B -m phase7.international.source check
.venv/bin/python -B -m unittest phase7.international.test_international
```

The checks require no network or raw data. On the original workspace, `.venv/bin/python -B -m phase7.international.source build` also verifies the pinned raw responses in `../scratch/phase7/international/{EFA,EEM}.json` and reconstructs the outputs. It refuses conflicting files. Raw vendor responses stay outside the portable bundle. The URLs may yield different data on a later download. Treat another vintage as a separate study. Check vendor terms before sharing or publishing any price history.
