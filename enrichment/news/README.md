# Historical headlines · rejected for training

**Do not use this archive to fill historical sentiment gaps.** We tested Miguel Aenlle's [Daily Financial News for 6000+ Stocks, version 2](https://www.kaggle.com/datasets/miguelaenlle/massive-stock-news-analysis-db-for-nlpbacktests), specifically the processed stock-tagged Benzinga file. The creator dates the collection July 4, 2020. We retrieved the publicly available ZIP on December 28, 2026. Its reported publication timestamps cannot establish when the headlines, their wording or stock tags first became available. No returns, future labels, paper decisions or authenticated news services were used.

[Coverage table](coverage.csv) · [Per-symbol truncation](by-ticker.csv) · [Provenance](manifest.json) · [Reproducible analysis](archive.py)

## What the test found

The archive contains 1,400,469 rows on dates from February 14, 2009 through June 11, 2020. A strict screen excluded 2,578 bad times and one other malformed record. Valid rows cover 6,192 symbols on 3,957 distinct calendar dates. The dataset has wide date coverage yet large gaps at the individual stock level. In 694 eligible symbols through May 2020, 131 had no exact symbol match anywhere in the file. Another 89 had an earliest archive day after their first eligible signal date. The audit did not guess missing share classes or connect tickers by issuer renames.

| Symbol | First archive day | Eligible monthly decisions | With at least one unshared title |
|---|---|---:|---:|
| KO | Jun 22, 2009 | 114 | 110 |
| NVDA | Mar 3, 2011 | 114 | 109 |
| NFLX | Aug 23, 2016 | 114 | 46 |
| GOOG | Nov 13, 2018 | 114 | 16 |
| AAPL | Mar 9, 2020 | 114 | 3 |
| AMZN | Apr 27, 2020 | 114 | 1 |
| JPM | May 29, 2020 | 114 | 0 |
| WMT | Jun 5, 2020 | 114 | 0 |

Those are start dates **in this file**. The apparent absence of JPMorgan and Walmart news over the tested period demonstrates the risk of treating omissions as evidence of no attention.

| Sample | Security-months | Existing sampled GDELT tone | Candidate tags after removing shared titles | Candidate matches without GDELT |
|---|---:|---:|---:|---:|
| First four annual formations | 1,901 | 0 | 1,215 | 1,215 |
| Before February 2014 | 18,043 | 0 | 11,782 | 11,782 |
| February 2014 to May 2020 | 37,324 | 25,331 | 24,246 | 7,670 |
| All 180 monthly signals | 88,090 | 45,449 | 36,028 | 19,452 |

The union of the candidate title counts and GDELT tone would produce at least one observed measure for 73.7% of the full panel, against 51.6% for sampled GDELT alone. This is an **overlap diagnostic** between dissimilar measures and windows. It says nothing about comparable sentiment, actual historical availability or forecasting quality. These rows remain outside every training matrix, order and ledger.

The early group contains both eventual survivors and removals. Before February 2014, 4,705 of 6,855 observations for securities absent from the final November 2025 panel had unshared matches (68.6%). The corresponding count for securities present at the end was 7,077 of 11,188 (63.3%). A security can disappear through reorganization, reclassification or acquisition as well as index removal. This retrospective grouping is only a bias check. Neither group can establish complete historical coverage.

## What counts as a match

1. Require a valid Eastern time with the correct dated UTC offset and an ordinary alphabetic stock tag. Deduplicate within each New York date by exact stock and title after case folding and whitespace cleanup. Of 1,385,328 distinct date, stock and title combinations, 734,058 have a title seen against only one symbol that day. Removing shared titles keeps many general market roundups out, although unshared titles can still be general or mislabeled. The source filename refers to analyst ratings but the rows include other kinds of news.
2. Retain only aggregate day counts for symbols in the eligible stock universe. The [daily file](daily.parquet) describes the source symbol. It does not resolve historical issuer identity by itself. No headline text, publisher article or per-article identifier is redistributed. The Kaggle description reserves underlying article ownership to Benzinga. Check rights independently before any further use.
3. Compare against the historical, date-specific universe from the Phase 2 input. Require dates at least three and no more than 32 calendar days before each decision and on or after both membership and issuer start. Limit GOOG and UA at share class changes. The roster CIK mapping is checked, but provider symbols have no independent CIK guarantee. Misattribution remains possible. Exclude June 2020 onward because the last archive month is incomplete. The lag reduces timing risk but cannot resolve later edits.
4. The [diagnostic panel](audit.parquet) has 88,090 date and symbol keys. Missing counts are null. Zero unshared titles means every eligible title match also named another stock in the tags that day. “In span” means the date could have been covered by this archive and its clipped lookback window is nonempty. There is no assurance the symbol was tracked. Twenty-one early windows were empty after membership and identity filters.

## Reproduction

From the project root, these checks work offline with the aggregated evidence.

```sh
.venv/bin/python -B -m enrichment.news.archive check
.venv/bin/python -B -m unittest enrichment.news.test_archive
```

Optional raw replay requires the [processed ZIP](https://www.kaggle.com/api/v1/datasets/download/miguelaenlle/massive-stock-news-analysis-db-for-nlpbacktests/analyst_ratings_processed.csv). Obtain it subject to its applicable terms. The script checks the uncompressed CSV hash before reading it. The original download is excluded from the release. Rebuild in a separate copy to preserve the delivered evidence.

```sh
.venv/bin/python -B -m enrichment.news.archive check --zip /path/to/file.zip
.venv/bin/python -B -m enrichment.news.archive build --zip /path/to/file.zip
```

A replacement should include contemporaneous, versioned timestamp evidence, explicit stock identities, unambiguous source rights and documented coverage of issuers that disappear. Until then retain the GDELT sampling limits and separately archive prospective source observations.
