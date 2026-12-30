# Financial statements available at each monthly decision

**98.52% of historical S&P 500 member-months have a recent, eligible SEC filing.** This figure measures whether a filing was available. Specific fields have lower coverage. The study retains all 102,592 member-months across 204 monthly decisions from December 2009 through November 2026. Each decision uses the penultimate trading day of the month.

| Coverage | Member-months | With an eligible filing | Share |
|---|---:|---:|---:|
| Dec 2009 | 500 | 362 | 72.40% |
| 2010 | 5,999 | 5,001 | 83.36% |
| 2011–2020 | 60,346 | 60,095 | 99.58% |
| 2021–2025 | 30,213 | 30,135 | 99.74% |
| Jan–Nov 2026 | 5,534 | 5,480 | 99.02% |
| Entire history | 102,592 | 101,073 | 98.52% |

The filing archive contains 46,007 relevant filings from 850 issuers. Of 887 distinct ticker strings at monthly decisions, 879 have at least one usable observation. Renames and share classes mean that tickers and issuers have different counts. [Annual field coverage](data/fund_coverage.csv) records the fraction of all members with each feature.

## How the replay handles historical availability

1. Resolve each ticker on its decision date using [the effective-dated CIK mapping](data/fund_ids.csv). The Central Index Key identifies an SEC filer. End dates are exclusive. The mapping covers 853 candidate CIKs. Four historical ticker intervals lack reliable links to these filings, and three older CIKs had no downloadable history. They stay missing.
2. Read [SEC CompanyFacts](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) separately for each CIK. Retain USD facts from 10-Q, 10-K, 10-Q/A and 10-K/A filings since January 2009. Keep each accession’s filing date, statement period end, form, concept choice and reported value. Discard facts dated after their own filing. The SEC's later calendar-frame assignments play no role.
3. Replay accessions chronologically. For a decision on day D, the latest eligible filing date is D minus **two calendar days**. This conservative lag handles the lack of intraday times in CompanyFacts. Round trips from statement dates to a later filing’s revised comparative figures can create look-ahead. Here those revisions only enter the state when the later filing becomes eligible. If two same-day accessions update a field, accession-number order breaks ties.
4. Use the freshest period containing assets, net income or sales. A statement older than 210 days at decision time expires, including after amendments. A public-float measurement expires separately after 610 days. Missing features remain blank. This pipeline never backfills a value from a later statement.

This is a reconstruction of public filing availability. The SEC may correct the historical feed itself, and filing dates alone do not prove exactly when a past application could retrieve each item. A stricter live study should archive original responses, receipt timestamps and later revisions separately.

## What the features measure

| Columns | Definition | Availability |
|---|---|---:|
| f_sales_yoy, f_sales_accel | Latest quarter’s year-over-year sales change, then the difference from the prior quarter’s year-over-year change | 87.67%, 85.03% |
| f_earnings_yoy, f_earnings_accel | Symmetric net income change, then change in this growth measure from one quarter earlier | 97.32%, 94.82% |
| f_roa, f_operating_margin | Trailing net income divided by ending assets, trailing operating income divided by trailing sales | 95.27%, 66.10% |
| f_leverage, f_cash_assets | Total liabilities divided by assets, cash and equivalents divided by assets. If liabilities are absent, use assets less equity as an approximation | 98.13%, 88.77% |
| f_asset_growth | Year-over-year change in ending assets | 93.76% |
| f_cashflow_assets, f_accruals | Trailing operating cash flow divided by assets, then trailing net income less operating cash flow divided by assets | 94.46%, 94.36% |
| v_book_float, v_earnings_float | Reported equity and trailing net income divided by historical public float | 94.33%, 92.72% |
| v_sales_float, v_cashflow_float | Trailing sales and operating cash flow divided by historical public float | 83.26%, 91.86% |
| f_filing_age, v_float_age | Calendar days since the last filing and the public-float measurement | 98.52%, 94.75% |

**Valuation is approximate.** Public float is the SEC cover-page dollar value of shares held by non-affiliates. Its median age here is 412 days. It excludes affiliate stakes, tracks an earlier share price and can become stale after large moves or buybacks. These ratios are proxies. Treating them as current earnings yield, price-to-book or the market value of all shares would be misleading. There is no mixing of today's split-adjusted share price with historical share counts.

Quarterly growth in earnings uses twice the change divided by the sum of the two absolute earnings figures. It ranges from −2 to +2 when defined and accommodates losses. The direct quarter flow is preferred. A missing quarter can be derived from consecutive year-to-date totals, including the fourth quarter from annual less nine-month results. The 12-month total uses a full-year report or the latest fiscal year plus current year-to-date less the previous corresponding year-to-date. A sum of four consecutive quarters is the fallback.

The script groups reporting durations into 74–111, 161–205, 249–299 and 340–391 days. It matches period ends within 17 days of their expected quarter offsets. It prefers broad reported revenues and allows alternative tags by priority within an accession. Duplicate contradictory values for a selected concept and timeframe are dropped. Different companies may report different accounting scopes. Fiscal calendar changes, custom tags, financial companies, spin-offs and mergers deserve extra scrutiny.

The fixed checks in `screen` discard suspicious magnitudes, including asset or float denominators below $10 million for the relevant ratios. These guards can also exclude legitimate extreme growth observations. Earlier coverage is lower during the XBRL rollout. An eligible filing is not evidence that all its fields are comparable or complete.

## Audit and reproduce

- [fund_ids.csv](data/fund_ids.csv) uses current constituent identifiers, normalized issuer names from [EDGAR quarterly indexes](https://www.sec.gov/Archives/edgar/full-index/) for Q1 and Q3 of even years 2010–2026, [SEC ticker data](https://www.sec.gov/files/company_tickers.json), and reviewed exceptions for reused symbols or predecessor filings. The mapping is a research crosswalk. Some reorganization dates are approximate. The label in the SEC column may reflect a later name. It is never a model feature.
- [fund_audit.csv](data/fund_audit.csv) lists the source CIKs and counts. [fund_accessions.jsonl.gz](data/fund_accessions.jsonl.gz) contains one compact record per issuer. Each record has CIK, name and chronologically ordered accessions. Each accession has filing date, identifier, form and facts. Each fact has period end, quarter count (0 for balance-sheet or float items), normalized field, zero-based tag index and USD amount. Tag order is defined in [fundamentals.py](fundamentals.py).
- [fundamentals.csv.gz](data/fundamentals.csv.gz) joins on date and ticker. Audit columns identify the latest eligible accession. Trailing figures can combine several earlier accessions, which are preserved in the compact file.

For example, on December 30, 2025 the AAPL row uses the [October 31, 2025 10-K](https://www.sec.gov/Archives/edgar/data/320193/000032019325000079/aapl-20250927.htm). It reported $112.010 billion of earnings on $359.241 billion of ending assets. That gives 31.18% return on ending assets. Dividing earnings by the March 28 public float of $3,253.431 billion gives a 3.44% valuation proxy. The measurement date is 277 days before the decision.

Run the following offline from the project root.

```sh
python -m lab.fundamentals
python -m unittest discover -s tests -p 'test_lab_fund*.py' -v
```

The first command regenerates the monthly panel, issuer audit and coverage summaries from the compact archive. For a separate source refresh, preserve the existing study, set SEC_USER_AGENT to a genuine identifying application and contact string, and use `python -m lab.fundamentals --raw /path/to/new-cache --fetch`. The downloader skips existing raw files and spaces requests at least 250 milliseconds apart. Use a fresh folder for independent collection. Review additions to the index and update the mapping for new issuers before extending the study. The included source snapshot was collected on December 27, 2026.
