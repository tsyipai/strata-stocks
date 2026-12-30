# FINRA off-exchange short-sale volume

[FINRA's daily files](https://www.finra.org/finra-data/browse-catalog/short-sale-volume-data/daily-short-sale-volume-files) report publicly disseminated trades during normal market hours. The [field guide](https://www.finra.org/sites/default/files/2021-07/DailyShortSaleVolumeFileLayout.pdf) defines short volume as including short-exempt sales. Never add that component twice. These reports exclude direct exchange trades. This ratio does not measure outstanding short positions, changes in borrowing, investor sentiment or a trading recommendation. A market maker can sell short and cover the same day.

## Historical sample

The [monthly panel](panel.parquet) joins exactly on date and ticker to 88,090 eligible historical rows. Each December 2010 to November 2025 signal uses the preceding US session in the original SPY calendar. This is a **single daily observation per month**. FINRA posts by 6 p.m. Eastern on the trade date and occasionally revises files. The historical download was obtained December 28, 2026. Neither the original release instant nor the unrevised vintage can be established from today's copy. The historical sample remains exploratory and separate from prior research and paper accounts.

* `finra_date` is the prior session. `finra_short`, `finra_total` and `finra_ratio` use the sum across FINRA/Nasdaq Carteret and FINRA/NYSE trade-reporting facilities divided as shares short / shares total. A facility absent for a ticker contributes no reported rows. The columns use the same two facilities throughout. Changes in where trades are reported can affect comparisons.
* FINRA first supplied consolidated NMS files on August 1, 2018. The separate `finra_cnms_` fields cover 88 monthly observations including Chicago and the ADF where present. They are missing before consolidation. On all 43,494 common observations, consolidated volumes equal or exceed the two-facility volumes. Do not sum these overlapping sources.
* Symbols must match exactly except for BF/B and BRK/B class punctuation. `finra_status` flags 11 rows where the prior session predates membership and 27 ticker-to-security transitions versus the last panel observation. These remain null. The other 88,052 rows had usable two-facility volumes. Symbols lack immutable issuer IDs, so corporate events remain a risk.

[Archive URLs, capture timestamps, response digests and counts](archives.csv) · [Compact matched facility records](observations.parquet) · [Coverage](coverage.csv) · [Checksums](manifest.json)

## Operations

Run from the folio directory with the project Python environment.

```sh
.venv/bin/python -B -m unittest enrichment.finra.test_finra
.venv/bin/python -B -m enrichment.finra.check
.venv/bin/python -B -m enrichment.finra.live audit
```

For optional raw verification, run `enrichment.finra.fetch` using the same Python module invocation, then `enrichment.finra.check --archives`. Original cached response bytes under `.cache` are optional. Re-downloading produces fresh receipt timestamps. If re-downloading for a byte comparison, preserve the original metadata, compare each file's source SHA-256 directly to archives.csv and keep any revisions separate. Rebuilding with `enrichment.finra.build` refuses to overwrite different evidence.

## Prospective feed

The separate `enrichment.finra.live collect` command archives one consolidated report, timestamps receipt and publishes [latest.json](latest.json) for the 503-name December 2026 roster. The first capture covers all 503 for December 24, 2026. Fractional shares are retained. The clock waits until 6:15 p.m. ET and accounts for scheduled closures through 2027. `check` verifies the latest source and the snapshot chain. `audit` replays every stored response. `publish` can regenerate the summary after an interrupted write. Use only releases actually received before a decision, and verify the date even if a collection fails. Hashes can detect local changes but cannot independently prove time or prevent deletion.
