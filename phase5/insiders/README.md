# Form 4 disclosure signals for Phase 5

The [feature panel](panel.parquet) contains 88,090 dated security observations from the 180 monthly signals between December 2010 and November 2025. It joins the original study one-to-one on date and ticker. Every feature uses the historical issuer CIK and the SEC **filing date**, with two complete intervening calendar days. An insider's purchase on Monday filed on Thursday can first enter a Sunday or later signal. The portfolio engine determines the actual next trading session.

## Sources and limits

The [SEC insider transaction datasets](https://www.sec.gov/data-research/sec-markets-data/insider-transactions-data-sets) supplied all 64 quarterly archives from 2010 Q1 through 2025 Q4. The [quarter index](quarters.csv) records direct public URLs, SHA-256 digests, file sizes, and record counts from the December 28, 2026 download. These are retrospective extracts of public disclosures. Filing dates support historical eligibility. Archive revisions, transcription errors and exact intraday dissemination remain unobservable in these extracts. The quarterly ZIPs themselves would have arrived after the daily filings.

- The [compact ledger](transactions.parquet) retains 414,325 transaction rows from 181,974 original Form 4 filings across 756 issuers. It records filing accession, issuer and reporter CIKs, transaction identifier, filing date, reported trade date, direction, ownership type, officer and director flags, shares and price. It omits names, addresses and free text. The [run audit](verification.json) found 136,491 distinct retained filings actually matched at least one eligible monthly observation within 180 days. The other rows include filings outside the eligible dates or issuer membership windows.
- The issuer list used for storage is the union of historical sample issuers. Every monthly join uses only the eligible roster on that signal date. Public disclosures about the same issuer can precede its index membership. All eligible share classes receive the issuer-level signal. The 61 records with FDIC-only identifiers receive zero and an availability flag of zero. An SEC identifier permits a lookup. A missing match for that issuer does not prove that there were no transactions.
- Restrict to original Form 4 submissions containing nonderivative P (purchase) and S (sale) rows with matching acquisition or disposition status. The SEC codes include both open-market and private transactions. Retain one named reporting party per filing to avoid multiplying jointly reported trades. Restrict to titles matching common stock, capital stock or ordinary shares and exclude swaps, units, options and other noncomparable titles. Omit amendments instead of rewriting the original evidence. Grants, exercises, gifts and tax-withholding transfers are outside this screen. We cannot reliably separate scheduled 10b5-1 sales across the full period.
- The raw issuer numbers and amounts are self-reported and can contain errors. For instance, accession 0000947871-17-000614 lists a price of 525,600,000. The dollar feature excludes 154 rows with unit prices outside $0.01–$10,000 or amounts above $10 billion. This also excludes some legitimate high-priced stock. The count indicators still use the reported buy or sell direction. Among the retained ledger entries, 2,783 show reported dates more than 30 days before filing. One appears to have the year 0015. The clock always uses the disclosure date, so a late or misstated trade date cannot create an early signal.

## What the fields mean

Replace N by 30, 90 or 180. A filing is included when its age in calendar days is between 3 and N + 2 inclusive. For example, the 30-day window covers ages 3–32. Windows overlap across signals. The last signal is November 26, 2025. Later filings in the full quarterly source archive cannot enter that decision.

| Field | Meaning |
|---|---|
| i_buyN, i_sellN | Number of distinct reporters on each side. The same reporter can count once on each side. |
| i_netN | Buyers less sellers, divided by one plus buyers plus sellers |
| i_officerN | Same balance restricted to filings reporting an officer relationship |
| i_directN | Same balance restricted to rows marked direct ownership |
| i_clusterN | One if at least two distinct reporters bought, otherwise zero |
| i_dollarN | Reported purchase value less sale value, divided by gross value after the plausibility filter. Zero with no usable values. |
| i_availableN | One for SEC-linked issuer ID, zero for an unmatched FDIC identifier |

The [monthly counts](coverage.csv) are security-months, so activity can repeat across dates and share classes. The sales sample is much larger than the purchase sample. Ties at zero matter for cross-sectional scoring.

| Window | Any included disclosure | At least one buyer | At least one seller | At least two buyers |
|---|---:|---:|---:|---:|
| 30 days | 41,259 | 5,115 | 38,348 | 1,170 |
| 90 days | 69,248 | 13,278 | 64,519 | 3,589 |
| 180 days | 80,182 | 22,145 | 76,053 | 7,334 |

## Verification and reproduction

Run from the project root in the supplied Python environment.

```sh
.venv/bin/python -B -m phase5.insiders.check
.venv/bin/python -B -m unittest phase5.insiders.test_insiders
```

The offline audit independently reconstructs all 2,114,160 numeric fields using date bisection and distinct reporter sets. The largest absolute difference was below 5 × 10⁻¹⁶. All four tests passed, including the precise lag and window boundaries, future submissions, owner deduplication, role filters and extreme dollar amounts. The [manifest](manifest.json) links the original study input to the generated evidence.

For an optional source replay, set SEC_USER_AGENT with your contact information for SEC fair access and use the commands below. These require the SEC downloads or the corresponding cached ZIPs. The 689 MB of source archives are excluded from the distributed project. A later archive revision can legitimately change the source hashes. Do not replace the locked original in that case.

```sh
.venv/bin/python -B -m phase5.insiders.fetch
.venv/bin/python -B -m phase5.insiders.check --archives
.venv/bin/python -B -m phase5.insiders.build
```

The full archive check matched each of the 414,325 retained transaction identifiers, directions, amounts, issuer identities and publication dates to its source. A second extraction and feature build reproduced the locked bytes. The offline check reports zero raw source checks when the optional ZIPs are omitted. No account simulation, future outcome, or paper portfolio enters the feature pipeline.
