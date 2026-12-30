# Closing prices for B–G

[prices.py](prices.py) reads the public [Yahoo Finance daily chart feed](https://query1.finance.yahoo.com/v8/finance/chart/SPY?range=2y&interval=1d). It requests the trailing two years of adjusted USD history with three download workers. Each call builds a fresh snapshot. It uses only the tickers requested by the caller and also validates SPY against an independent calendar. Dots in share-class symbols are converted to hyphens only for the vendor request. No guessed mappings or reused quotes enter the result.

## Session and receipt checks

- Dates are New York dates. The calendar uses [NYSE holidays and early closes](https://www.nyse.com/markets/hours-calendars) from 2024 through 2027 including the January 9, 2025 national day of mourning. The 2027 calendar includes 251 scheduled sessions, starting January 4 and ending December 31. The November 26 half day counts as a session.
- A session becomes eligible at 4:15 p.m. New York time even on a half day. The end requested must be a scheduled trading session, no later than the last completed session or December 31, 2027. This clock does not predict unexpected exchange closures. A missing SPY session stops publication.
- A bar’s timestamp can carry its opening time. For a terminal bar on the same date as the provider’s regular market timestamp, the reader checks that timestamp against the closing minute with a one-minute tolerance, then compares the nominal closing price with the provider’s regular market price. Treasury series have an earlier closing clock. A provider timestamp after receipt is invalid. These tests cannot certify an official closing auction.
- The adjusted price matrix excludes later sessions. An archive may include other dates from the vendor’s rolling window. A requested historical range can reflect adjustments or revisions after those dates. The runner limits when actual decisions may be recorded. Restoring a missed historical decision from a present-day quote pull would invalidate the timing test.
- SPY and any requested QQQ must have a complete series. The requested market indicators must have the final observation, with old gaps left blank. By default each equity must have an end-date quote. Missing earlier quotes remain blank. The signal engine independently screens full trailing histories. When the runner allows missing equities at subsequent reviews or marks, gaps remain blank and the issues field records unavailable quotes. The paper account logic handles suspended holdings, stale marks and unfilled entries. A missing feed alone does not establish a loss or delisting.

## Evidence and testing

A successful call creates a new `quotes/` directory in the caller’s evidence folder. It contains the unmodified response bodies in `raw.zip`, the aligned `close.parquet` table and `manifest.json` with source URLs, receipt times, gap notices and checksums. Unavailable responses have no archived body. Publication stages all files before a single directory rename. Existing snapshots are never refreshed in place. Failed requests can block a decision or delay a mark. Rate limits and future network access remain external dependencies.

From the project root the offline test command is `python -B -m unittest -v forward27.test_prices`. Synthetic cases cover calendar limits, premature quotes, wrong symbols and quote types, date ordering, malformed prices, missing data, preserved evidence and write-once behavior.

A December 28, 2026 historical connectivity check retrieved 269 sessions for SPY, QQQ, AAPL, BRK.B, ^VIX, ^TNX and ^IRX from December 1, 2025 through December 24, 2026. All seven histories were complete. The largest relative difference from the local archive was below 0.000024%. No signal, trading instruction, paper record or future availability guarantee resulted from this check.

