# Earnings surprises

[Primary signals](panel.parquet) · [Monthly coverage](coverage.csv) · [Calendar sensitivity](calendar.parquet) · [Calendar source inventory](sources.csv) · [File hashes](manifest.json)

## Evidence

**The dated sample covers 11,574 of 88,090 security-months** across 375 tickers. The first usable signal is November 29, 2017. Coverage from December 2020 through November 2025 is 7,964 of 29,798 security-months (26.7%). This is a selective retrospective research sample. No signal or trading rule enters a frozen portfolio.

| Filter | Count |
|---|---:|
| Nasdaq calendar dates collected and retained for the study | 324 |
| Calendar entries on those dates across all issuers | 61,111 |
| Entries passing format and arithmetic checks | 53,214 |
| Distinct ticker, SEC issuer and accession combinations qualifying for a monthly decision | 10,451 |
| Of those, with a separate prior estimate observation | 6,603 |
| Prior consensus exactly agrees with the calendar forecast | 4,267 |
| Positive / zero / negative surprises among those 4,267 | 3,385 / 214 / 668 |

A surprise can persist into several decisions. The repeated rows do not constitute independent experiments. The 1,001 December observations with a prior estimate should be compared with the same eligible cohort and calendar dates.

## How to reproduce the fields

1. Start with the [historical SEC event study](../../enrichment/events/README.md). To bound data collection, select dates with Item 2.02 filings from at least 30 distinct issuers in the **prior** monthly roster. This sampling threshold was chosen for available download capacity, before testing any returns. It favors busy reporting days and firms with standard financial calendars. Use only qualifying dates between September 2010 and November 23, 2025.
2. Read Nasdaq's free [earnings calendar](https://api.nasdaq.com/api/calendar/earnings?date=2025-07-31) for each date. Verify the returned date and forecast field. Keep unique ticker-day pairs with numeric actual EPS and consensus, at least one analyst, a nonzero estimate and a fiscal month ending 1–120 days before the report. Check the displayed surprise percentage against the difference divided by the absolute forecast, allowing 0.011 percentage points for rounding. Accept missing percentages only for an exact EPS tie. Ignore market capitalization and current company names.
3. Require the exact ticker, current historical CIK and the latest available Item 2.02 8-K accession with a filing date equal to the calendar report date. Enforce membership by that date. The SEC filings and acceptance times were reconciled to EDGAR indexes in the event study. The SEC corroborates announcement timing. It does not certify the vendor's EPS or forecasts. A more recent 8-K without a matching surprise invalidates the older one.
4. Treat the later of filing and UTC acceptance day, plus three calendar days, as the event's first usable date. Wait also for the 30th issuer to clear this lag. Expire observations 90 calendar days after the event's first usable day. The date fields are `surprise_asof` for filing/report day and `surprise_available` for the final eligibility date.
5. For the primary sample, independently look up the latest eligible **Current Quarter** consensus dated 3–35 days before the announcement from the [pinned estimate archive](https://huggingface.co/datasets/siddharthmb/stocks-earnings-eps_estimate/tree/ca2ee315ce1cf7f9743cb36b7e849e031a084b0a), described in [the revisions project](../revisions/). Match exact ticker and fiscal year-month, the resolution Nasdaq provides. Require a positive contributor count, a unique observation per ticker, date and period, and exact agreement with Nasdaq's forecast. This tests whether the forecast was recorded before the announcement and reduces the risk of combining two EPS definitions or two split bases. The primary panel includes `estimate_date`. A full-panel check confirms every retained prior estimate falls within membership.
6. Calculate `surprise_sign` as −1, 0 or 1 from actual EPS minus the prior consensus. Calculate `surprise_scaled` as that difference divided by the sum of their absolute values. Both are unchanged by a common positive split factor. They cannot correct a split applied to one side only. Scores near ±1 can occur for small EPS or a sign reversal. Missing observations stay null.

For example, [Apple’s July 31, 2025 8-K](https://www.sec.gov/Archives/edgar/data/320193/000032019325000071/0000320193-25-000071-index.htm) was accepted at 20:30 UTC. Its July 27 estimate of $1.42 agreed with Nasdaq. Reported EPS of $1.57 produces a sign of +1 and a scaled value of 0.0502, available from August 3.

## Limits and replay

Both free archives were obtained retrospectively in December 2026. The separate observation dates do not guarantee independence of upstream providers, contemporaneous capture, or immunity to later corrections. Forecast changes within three days of earnings, share splits, adjusted versus GAAP EPS, fiscal date conventions and ticker changes can all explain disagreement. The strict filter rejects 2,336 paired events. It may select more stable forecasts. The 28,186 observations in `calendar.parquet` use only the retrospective calendar forecast and SEC confirmation, with no independently dated consensus requirement. Keep them separate from the primary model. They cannot establish 15 years of point-in-time consensus.

From the project root, run `python -B -m unittest alternatives.surprise.test_surprise` and `python -B -m alternatives.surprise.check` for offline tests. Both passed. The private archive replay also passed using `python -B -m alternatives.surprise.check --sources`. This rechecks source hashes and recreates each panel. The raw calendar cache, estimate CSV and limited event quotes in `evidence.parquet` are for internal audit. Check redistribution rights before sharing source records or using a feed commercially.

To rebuild locally, use the revisions project's pinned fetch and the archived calendar files, then run `python -B -m alternatives.surprise.build`. The optional `python -B -m alternatives.surprise.fetch` requests missing files from the exact date list and fails if a response hash has changed. Updated metadata such as market capitalization alone can change that hash. Preserve the historical evidence in that case.
