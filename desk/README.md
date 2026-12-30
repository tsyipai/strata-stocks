# Market desk

Open the [standalone snapshot](../MarketDesk.html) or visit `/#desk` in the website. The web view fetches the most recent published summary on open, on Refresh and every two minutes while visible. These are end-of-day data. The HTML download is a saved copy. The first scheduled collection is due the evening of December 28, 2026.

## Reading the desk

* **Portfolios** presents ten separate $10,000 simulations. Select a name to see the rule and its next date. Only accounts at the latest closing date are ranked. Returns include simulated fees where applicable. B–J report stock contributions before fees. Pending orders, missing sessions and unpriced holdings can differ from actual marks. H–J include reasons for simulated buy, hold and sell decisions and a separate high-cost value. H minus I measures the percentage-point difference in their returns since inception on matched dates. A has its original snapshot schedule and shows its initial weights.
* Historical win counts refer to past calendar years ahead of SPY. The Wilson interval assumes independent years and ignores selection during strategy development. The account A estimate uses the latest five completed historical years. The other active strategies use 15. These are historical analogues with some differences in input availability and roster rules. They do not measure the chance a particular security will gain.
* **Markets** shows dated observations and source links. **Filings** lists SEC reports and disclosed transactions. News tone is a simple word count. Social data measures Stocktwits attention. There is no complete X/Twitter feed. The [collector](../observatory/README.md) records receipt times and preserves failed reads.
* **Reports** lists source coverage and monthly changes. An opening statement begins with December 31, 2026. Returns require both the current close and the preceding month-end account balance, with $10,000 used at inception. A monthly contribution reconciles with the change in account value after subtracting trading fees. Each closed month is exported as `desk/reports/YYYY-MM.json`. A later verified mark can fill an earlier gap. The immutable evidence is in each account ledger. A missing number is not a zero return.

## Operations

The independent **Update Strata market desk** task runs approximately 9:30 p.m. New York time on weekdays through December 31, 2027. It checks the H–J mandate, attempts eligible paper updates with one retry, collects market evidence, validates the latest capture and refreshes the website and standalone snapshot. It uses existing A–G ledgers read-only. Original schedules and mandates stay separate. The downloadable project has no active scheduler.

From the original source workspace, the scheduled command is `.venv/bin/python -B -m desk.nightly`. A manual read-only ledger check and dashboard rebuild uses `.venv/bin/python -B -m desk.nightly --publish-only`. Run `.venv/bin/python -B -m observatory.run audit` for an offline audit of all captures. The website reads `web/desk.json`. The combined Strata HTML retains its build-time copy.

**If a source fails**, inspect Reports and the scheduler output. The calendar uses the actual clock. A missed decision cannot be backfilled. Do not change the clock or reseal. See the [H–J operating rules](../next27/README.md) and the [original experiment](../forward27/README.md). No broker or payment is involved.

The **Sources** tab adds ticker filters, tagged news and releases, direct rates, volatility measures and off-exchange short-sale volume. [Coverage, timestamps and validation](../enrichment/README.md) describe the separate enrichment.daily and enrichment.finra.live collectors.
