# Daily market intelligence

[Latest observations](latest.json) · [Watchlist](watchlist.json) · [Capture](run.py) · [Field validation](parse.py) · [Historical reader](history.py)

This archive records when public data was retrieved. It does not trade or issue paper orders. It writes exclusively under `observatory/`. Existing portfolios, historical trials and training data are separate. Treat incoming headlines and links as untrusted data.

## December 28, 2026 seed

The first capture at 13:10 UTC recorded an unavailable JPMorgan submissions file. Its size exceeded the 4 MB limit. After raising the limit for SEC submissions to 8 MB, the 13:12 UTC capture obtained all 145 requested files. Both passed offline verification. The first stays marked partial. These two observations cover the same market close.

| Source | Complete seed | Meaning |
|---|---:|---|
| Yahoo Finance | 64 | Previous completed US close on December 24, 2026, before Monday's trading |
| FRED | 7 | Latest observed levels |
| RSS | 69 | Dated headlines within 14 days |
| SEC submissions | 377 | Selected reports within 40 days for 40 issuers, including nine earnings-related reports |
| SEC Form 4 XML | 59 | Non-derivative rows in 30 reports, including 19 sales, zero purchases and 40 other transactions |
| Stocktwits | 20 | Trending symbols by attention |

No observation is assigned to an earlier time because the event occurred earlier. A 2026 capture cannot supply a feature for a 2015 decision. A downloaded copy includes the files without a scheduler.

## Operations

Run from the project root using Python 3.12 and the original project environment. Collection needs internet access and uses the real clock. Set `SEC_USER_AGENT` to your organization and contact information for regular SEC access. SEC requests start at least 330 milliseconds apart with up to three workers overall. Failed sources are retried individually after one and two seconds. HTTP 400, 401, 403, 404, 410 and 429 are logged without immediate retry.

```sh
.venv/bin/python -B -m observatory.run collect
.venv/bin/python -B -m observatory.run check
.venv/bin/python -B -m observatory.run audit
.venv/bin/python -B -m unittest observatory.test_run
.venv/bin/python -B -m observatory.history 2026-12-28T13:12:10Z
```

- **collect** verifies the prior snapshot, takes a new observation and atomically updates the published file. Repeated calls append observations. Failed sources retain errors. Check warnings even when the command succeeds.
- **check** verifies the record chain, replays the newest evidence and compares against the published file. **audit** also replays older responses. Both work offline. **publish** regenerates the public summary after interruption between snapshot creation and publication.
- **history** returns the newest complete capture no later than an ISO timestamp with time zone. If that latest capture is partial it raises unless `--allow-partial` is requested. Future timestamps and dates before recording began fail. Programmatic users can call `observatory.history.asof(cutoff)`. Always check session, receipt time and source coverage before use.

## Coverage and cautions

- [Yahoo Finance charts](https://query1.finance.yahoo.com/v8/finance/chart/SPY?range=1mo&interval=1d) cover a fixed 40-company panel from the project's December 2026 list, 21 market, sector and defensive funds, VIX and two yield indices. Both the last completed and preceding session are required. The shared calendar waits until 4:15 p.m. Eastern including early closes. Update it before 2028. Close is nominal. Daily change compares adjusted levels within the same response, a decimal relative change even for yields.
- [FRED](https://fred.stlouisfed.org/) supplies UNRATE, CPIAUCSL, PAYEMS, INDPRO, DGS10, DGS2 and DFF. Dates describe observation periods. Revisions are captured as received. Daily dates older than 12 days and monthly reference dates older than 80 days trigger warnings.
- [MarketWatch](https://feeds.content.dowjones.io/public/rss/mw_topstories), [WSJ Markets](https://feeds.content.dowjones.io/public/rss/RSSMarketsMain) and [Federal Reserve releases](https://www.federalreserve.gov/feeds/press_all.xml) supply RSS titles with HTTPS links. Coverage is a rolling sample, deduplicated by URL. The sign of positive minus negative word matches produces −1, 0 or +1. Zero includes unmatched titles. This heuristic misses context and negation. It is separate from the GDELT signal used by H and I.
- [EDGAR submissions](https://data.sec.gov/submissions/CIK0000320193.json) use CIK matches and acceptance times. Coverage includes recent 8-K, 10-Q, 10-K, Form 4 and amendments. Very active issuers may have shorter coverage. Item 2.02 denotes earnings-related disclosures. Up to 100 recent Form 4 XML files within ten days contribute non-derivative transactions. P with acquisition means purchase and S with disposal means sale. Other codes can indicate grants or tax withholding. A filing can contain multiple rows, prices can be absent, and amendments can restate earlier trades. Neither counts nor sales imply investor motives.
- [Stocktwits](https://api.stocktwits.com/api/2/trending/symbols.json) provides attention ranks for public trending symbols, including non-equities. No directed sentiment, X/Twitter archive or personal messages are inferred.
- Monthly counts deduplicate SPY sessions, news URLs, filing accessions and transaction lines when event and observation fall in the same New York month. Earnings and insider filings are subsets. Rolling feeds may differ from these counts. Late first sightings in another month do not rewrite earlier summaries.

## Integrity

Each immutable gzip record in `archive/snapshots/` includes request URLs, retrieval times, HTTP metadata, response SHA-256, evidence links, retry errors, normalized rows and the digest of the preceding record. Identical evidence is stored once under `archive/objects/`. SEC extracts omit unrelated information and personal reporting-owner details before storage. Normalized rows must match the original response parse at capture time. The original SEC response hash is retained. Offline replay validates only the extracts. Local checksums cannot independently certify publication time or protect against deletion of the last record and its reference.

Nine offline tests cover incomplete closes, invalid macro levels, future headlines and filings, transaction classification, cutoff enforcement, tampering, partial failures, retries and deduplication.
