# SEC earnings and material events

A structured company announcement history for the 2011–2025 simulation. This source records when a U.S. Form 8-K identified a results announcement or other material event. It supplies event dates and categories. It does not identify an earnings surprise, positive tone or a recommendation.

[Monthly features](panel.parquet) · [Monthly coverage](coverage.csv) · [Original filings](filings.parquet) · [Sources and hashes](sources.csv) · [Verification](verification.json)

## December 28, 2026 results

The 1,669 company submission files and 64 master indexes agree on all **144,142 original Form 8-K filings** for the 758 SEC issuers in the sample, including **44,020 results filings**. Of 88,090 eligible security-months, 88,029 have a verified SEC lookup. The other 61 use FDIC-only identifiers. The coverage check found 28,319 security-months with a results disclosure within the delayed 30-day window, 82,837 within 90 days and 87,604 within 180 days. Windows overlap across observations.

For the 15 December selections, 7,224 of 7,325 eligible observations had an Item 2.02 event in the 90-day window. That includes 1,868 of 1,901 in the first four annual selections, when the sampled news history had no tone. A dated corporate announcement cannot substitute for an independent article or establish sentiment.

Five unit tests passed. The separate SQL audit matched all 1,233,260 feature fields across 180 signals.

## What was checked

1. Use the dated SEC issuer ID from each eligible stock in the existing historical universe. Download the [SEC submissions indexes](https://www.sec.gov/search-filings/edgar-application-programming-interfaces), including the older files the SEC lists for each company. Every original 8-K from January 1, 2010 through November 26, 2025 is eligible for reconciliation. This includes names subsequently acquired or delisted.
2. Separately extract original 8-K records from the 64 [quarterly EDGAR master indexes](https://www.sec.gov/Archives/edgar/full-index/) covering 2010 Q1 through 2025 Q4. Match on the issuer CIK, accession and filing day. Retain both file references. A missing index file stops the build. A filing in only one source or without item codes makes its 180-day window unavailable. Both indexes come from the SEC and may share errors. No amendments rewrite the original event.
3. Use the later of the filing day and UTC acceptance day, plus three calendar days. A Monday filing accepted on Monday in UTC first qualifies on Thursday. A filing accepted after UTC midnight waits until Friday. Financial period ends and the filing's reported event date never establish availability. A 30-day feature covers ages 3–32 days inclusive. The longest window covers ages 3–182.
4. Join each signal to its historical issuer, including earlier disclosures by that issuer before index entry. Share classes receive the same issuer events. An SEC 8-K count of zero means no qualifying indexed report, which is different from absent evidence. The two FDIC-only identifiers, including FRC and SBNY, have no SEC CIK in the project. Their affected observations have null counts. An issuer may report other ways, including Form 6-K or a press release, without triggering these flags.
5. [The independent check](check.py) recomputes the event windows from UTC acceptance times, filing days and item strings using a SQL date range join. It compares the numeric counts, most recent earnings accession, age, coverage flag and panel keys for every row. This checks the calculation against the compact evidence. Source replay requires the optional compressed downloads. The [manifest](manifest.json) pins all sources by way of the source inventory, the input panel and the extraction code.

The evidence was collected retrospectively in December 2026. Today’s indexes may omit subsequently withdrawn filings, include corrected metadata or differ from the original dissemination feed. The conservative lag reduces timing risk. It cannot prove exactly what was accessible at each decision. Treat these observations as research inputs. No existing account or study uses these features.

## Example before the news archive begins

[Apple’s October 18, 2010 filing](https://www.sec.gov/Archives/edgar/data/320193/000119312510230992/0001193125-10-230992-index.htm) carried Items 2.02 and 9.01. EDGAR shows acceptance at 20:29:51 UTC. The model could first observe that event on October 21 under the lag rule. At the December 30, 2010 signal used to select the 2011 portfolio, the earnings event was 73 days old. It enters the 90-day count and falls outside the 30-day count. Neither the event itself nor coverage implies good or bad results.

## Reading the fields

Join the panel one-to-one with the historical price and filing inputs on `date,ticker`. Every number is an event count unless noted. Each accession counts once per category. A filing can belong to more than one category. See the [SEC Form 8-K instructions](https://www.sec.gov/files/form8-k.pdf) for the scope of each item.

| Field | Definition |
|---|---|
| e_available | 1 when an eligible SEC issuer can be checked and there is no known mismatch in the window. 0 for missing coverage. |
| e_filing30, e_filing90 | Any original Form 8-K during the respective window |
| e_earnings30, e_earnings90, e_earnings180 | Results of operations or financial condition under Item 2.02 |
| e_earnings_age, e_earnings_accession | Days since the conservative event day and the latest eligible 2.02 identifier in the longest window. Both null if none. |
| e_leadership90 | Item 5.02, leadership or compensation disclosure |
| e_regfd90 | Item 7.01, Regulation FD disclosure |
| e_agreement90 | Items 1.01 or 1.02, material agreement entered or terminated |
| e_transaction90 | Item 2.01, completed acquisition or disposition of assets |
| e_financing90 | Item 2.03, direct obligation or off-balance-sheet arrangement |
| e_risk90 | Items 1.03, 1.05, 2.04, 2.05, 2.06, 3.01 or 4.02. Examples include bankruptcy, material cybersecurity incidents, impairments and financial statement non-reliance. |

Item definitions and requirements can change. For instance, Item 1.05 was introduced late in 2023. Comparing a pooled category over time requires accounting for such changes. Missing categories should not be filled using future amendments.

## Verification and source replay

From the project root, with the project Python environment, run these offline checks.

```sh
.venv/bin/python -B -m unittest enrichment.events.test_events
.venv/bin/python -B -m enrichment.events.check
```

To refresh the original indexes for a separate reproduction, use a separate project copy and set SEC_USER_AGENT to your organization and contact per SEC guidance. The cache stores compressed indexes, their SHA-256 hashes before local gzip compression, HTTP metadata and retrieval times. Each fetch command can resume. The company downloader starts requests at least 290 ms apart. Quarterly archives have a separate 1.5-second interval. A later SEC revision can fail byte comparisons. Preserve the original evidence.

```sh
.venv/bin/python -B -m enrichment.events.master
.venv/bin/python -B -m enrichment.events.fetch
.venv/bin/python -B -m enrichment.events.build
.venv/bin/python -B -m enrichment.events.check
```

A current submissions JSON or a single historical shard can be parsed separately with `parse_submissions(cik, payload, start=..., end=...)` in [parse.py](parse.py). The helper `link(cik, accession)` returns the SEC filing index URL. When archiving new events, also require the actual receipt time to precede the decision.
