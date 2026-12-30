# Historical issuer and industry keys

Run `.venv/bin/python -m lab.identity` to rebuild `lab/data/identity.csv.gz` offline.
Call `lab.identity.identity(data)` on a frame containing `date` and `ticker`. The function
checks any positive supplied CIK against the effective interval and preserves original
columns, row order and index. It ignores current names and sector labels.
The December 30, 2026 signal uses the December 27 observation cutoff.

| Universe | Rows | Issuer and security keys | Classified |
|---|---:|---:|---:|
| Historical monthly constituents | 102,592 | 102,592 | 102,443 |
| December 27 paper roster | 503 | 503 | 503 |

### What the identifiers mean

- `issuer_id` uses the SEC registrant's zero-padded CIK from `fund_ids.csv` on
  the interval from start inclusive to end exclusive. CIK changes create new
  registrant IDs. The pre-2010 ACS and JAVA CIK repairs come from SEC filings
  [2135](https://www.sec.gov/Archives/edgar/data/2135/0000950123-09-052412.txt)
  and [709519](https://www.sec.gov/Archives/edgar/data/709519/0001193125-09-227494.txt).
- For First Republic and Signature, `identity_status=fdic` identifies distinct FDIC
  certificate numbers from pre-membership financial reports for
  [FRC](https://api.fdic.gov/banks/financials?filters=CERT%3A59017%20AND%20REPDTE%3A20180930&fields=CERT%2CNAME%2CREPDTE%2CRSSDID)
  and [SBNY](https://api.fdic.gov/banks/financials?filters=CERT%3A57053%20AND%20REPDTE%3A20210630&fields=CERT%2CNAME%2CREPDTE%2CRSSDID).
  The historical classification uses Finance and Banking after 90 days from
  each report period. The date is the period end. The availability lag is an
  assumption. There is no SEC SIC or accession attached to those rows.
- `security_id` adds a local share-class key for this universe. The code handles
  simultaneous classes, Google's April 2014 split and Under Armour's December 2016
  symbol change. COMMON is the default single listed line. EXE uses a separate
  post-reorganization series. Ticker changes can preserve a key. These local keys
  do not establish economic continuity across mergers, exchange ratios or correct
  vendor price histories. They have no independent CUSIP or PERMNO verification.
- Quarantine `identity_status=unmapped` before issuer-level decisions. A dated
  placeholder avoids grouping unknowns together. Keep `Unknown` classifications
  explicit. No later observations fill earlier gaps.

### Dated classifications

`identity_events.csv.gz` contains 45,472 dated records, with issuer, accession,
submission date, acceptance day, form and SIC. The history draws on 71 SEC
[Financial Statement Data Sets](https://www.sec.gov/data-research/sec-markets-data/financial-statement-data-sets)
from 2009 Q1 through 2026 Q3. The archive manifest records URLs and SHA-256
digests of decompressed `sub.txt` files. The code keeps 10-K, 10-Q, 20-F and
40-F filings including amendments. Another 138 observations came directly
from filing headers. These cover 2009 gaps and two late 2026 paper issuers.
Verify a header at `https://www.sec.gov/Archives/edgar/data/{integer CIK}/{accession}.txt`.

The join activates each SIC two calendar days after the later of filing and
acceptance day. It selects the last eligible submission and breaks daily ties
by accession. SEC classifications expire after 550 days. This reconstructs
history from present copies of the filings. SEC corrections and archive
reprocessing remain possible. Quarterly archive publication is not assumed
to coincide with filing publication.

`historical_industry` identifies the four-digit SEC SIC group. The broad
`historical_sector` labels use the fixed [Fama–French 12 industry ranges](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/Siccodes12.zip)
in `identity_ranges.csv`. Their Other category includes transport, construction,
business services and entertainment. Missing evidence produces Unknown.

For source normalization, use `--normalize DIRECTORY` with gzipped SUB extracts
named like `2012q2.txt.gz` and header records in `headers.csv` ordered by
integer CIK, accession, ISO filed date, accepted date (YYYYMMDD), SIC and form,
without a header row. Existing header records can be recovered by filtering
the compact archive on `classification_source == "SEC header"`.
Run `.venv/bin/python -m unittest discover -s tests -p test_identity.py` for checks.
