# What each company had disclosed

[The panel](panel.parquet) has one row for every dated member, including those with incomplete accounts. Its 91,021 security-months cover 181 monthly decisions from 30 December 2009 through 30 December 2024. The archive contains 846 ticker strings and 809 issuer IDs. Join on both `date` (ISO string) and `ticker`. Numbers are raw decimals. Nulls remain missing.

| Observed | All monthly decisions | 16 December decisions |
|---|---:|---:|
| Members | 91,021 | 8,045 |
| Confirmed filing | 89,513 | 7,873 |
| Quarterly earnings growth | 88,418 | 7,836 |
| Earnings acceleration | 85,946 | 7,469 |
| Operating margin | 59,068 | 4,986 |
| All 15 financial ratios | 51,447 | 4,347 |

[Counts by month](coverage.csv) include each field. In December 2009, just 35 of 500 members have trailing return on assets as structured filings were still being introduced. Even across the full history, 1,542 rows have zero ratios. Coverage restrictions can shift the mix of companies under study.

## Filing times and prior corrections

Following the confirmed policy of the archived evidence refit and Phase 2, each 10-Q or 10-K, including amendments, needs an independent SEC timestamp for the same accession and issuer. Use the latest CompanyFacts filing, submission filing and acceptance day, then wait two calendar days. A later filing can revise historical comparisons only after its own delay. Replay every operand this way before calculating changes or ranks.

Of 40,980 normalized accessions through 28 December 2024, the replay admitted 40,775, including 53 delayed reports. It omitted 201 without a second record and four overtaken by another report already public by the delayed release. It rejects conflicting CIKs and checks the form family. In 39 cases only the amendment suffix differed. Both labels survive as `form` and `sec_form`, with 51 member rows showing this discrepancy on their latest update. The accession identifies the most recent eligible update. Ratios can draw on earlier filings.

| Policy compared with original archive | Changed rows | December rows changed | Changed any ratio | Lost filing |
|---|---:|---:|---:|---:|
| Corrected, allows missing confirmation | 109 | 7 | 18 | 1 |
| Confirmed, used here | 696 | 61 | 520 | 47 |

These are counts of rows, including changes in missingness. The original archive had ten premature decisions across ABT (1), PCLN (3) and CRM (6). For example, [this CRM accession](https://www.sec.gov/Archives/edgar/data/1108524/0001108524-22-000007.txt) carried a CompanyFacts date of 1 June 2020 but a 24 February 2022 acceptance. For 29 June 2020 the panel retains the 5 March filing. The prior refit showed why corrections must precede training as well as scoring. They can alter training inputs even where a later decision has identical raw data. This package reads no fitted scores or outcomes.

The replay found 62,240 changes to previously recorded period, duration and concept cells across 19,533 filings. These include revised comparative figures, differing tag choices and reporting scope changes. A changed cell alone does not establish a formal restatement. Current copies of historical SEC data may contain retrospective corrections. Publication day and a fixed delay cannot establish the exact historical time a data service first exposed a field.

## Reading the fields

* `f_sales_yoy` compares the latest quarter with a year earlier. `f_earnings_yoy` uses twice the net income change divided by the sum of the absolute earnings figures, allowing losses. Each `_accel` subtracts the preceding quarter’s growth rate.
* `f_roa`, `f_cashflow_assets` and `f_accruals` divide trailing net income, operating cash flow and their difference by ending assets. `f_operating_margin` divides trailing operating income by sales. `f_leverage` divides liabilities by assets, estimating liabilities from assets less equity when necessary. `f_cash_assets` uses cash and equivalents. `f_asset_growth` measures annual asset growth.
* The four `v_*_float` numerators are equity, trailing earnings, sales and cash flow. SEC public float values non-affiliate holdings at an earlier price. Its median age was 420 days. These proxies cannot measure current market capitalization. Float expires after 610 days and statements after 210. `f_filing_age` and `v_float_age` are elapsed calendar days. Median statement age was 89 days and the median gap from latest statement end to latest update was 35 days.
* Historical SIC becomes visible after the same two-day delay and expires after 550 days. Fixed [industry ranges](source/ranges.csv) map it to a broad sector, with Other for unmatched codes. `sector_reliable` indicates dated SEC evidence. Unknown covers 138 missing or expired observations and 67 FDIC rows with only assumed disclosure timing. The panel retains the FDIC identifiers with CIK zero. The dated ACS and JAVA identifiers repair four originally zero CIKs without adding financial observations. Share-class keys and historical issuer mappings are local reconstructions that may miss reorganizations.

[Formulas and magnitude checks](metrics.py) follow the archived lab. Use direct quarterly values when possible, then differences of year-to-date figures. Trailing amounts use a fiscal annual value, the preceding year plus current less prior year-to-date, or four quarters. The source groups durations into 74–111, 161–205, 249–299 and 340–391 days. Matching quarter ends within 17 days accommodates variable fiscal calendars but can misalign transition periods. Custom tags, unusual fiscal years, bank revenue conventions and corporate actions limit comparability.

## Offline checks and provenance

With the supplied Python environment, run these from the project root.

```sh
.venv/bin/python -B phase9/finance/build.py --replay
.venv/bin/python -B -m unittest phase9.finance.test_finance -v
```

From a standalone Phase 9 folder use `python -B finance/build.py --replay` and `python -B -m unittest finance.test_finance -v`. The default command checks input hashes, identities, clocks, recorded replacements and the historical financial digest. Full replay additionally reconstructs all fields from the bundled normalized facts, compares every cell and recalculates [the audit](audit.json). Use `--rebuild` to regenerate outputs. [Archive preparation](archive.py) is only needed to re-extract the sources from the existing lab and evidence trees.

[Source hashes](sources.json) identify the original files and bundled extracts. The December 2026 research archive supplied [historical membership](https://github.com/fja05680/sp500) under its [MIT license](source/roster-license.txt), [SEC CompanyFacts](https://www.sec.gov/search-filings/edgar-application-programming-interfaces), [quarterly SEC submission files](source/submissions.csv) and filing headers. Source membership retains only date, ticker and class key. `accessions.jsonl.xz` stores CIK and dated submissions with accession, form and normalized USD facts. Each fact records period end, duration bucket, concept, tag priority and value. `clock.parquet` contains submission metadata. The historical replacements are a check separate from the live calculation. Hashes verify consistency with that snapshot, without independently establishing historical completeness.
