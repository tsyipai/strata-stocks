# 2027 multi-target paper portfolio

The runner issues one prospective list and sends nothing to a brokerage. The source workspace has separate scheduled attempts around 7 p.m. New York time on December 30 and 31, 2026 and December 31, 2027. Downloads do not install background jobs. Each attempt depends on workspace availability, integrity checks and timely public data.

## Operating sequence

Run from the project root in the lab environment. Times use New York local time. Use an accurate clock. The runner accepts no date overrides or replacement flags.

| Command | When | Result under `lab/results/targets/paper/` |
|---|---|---|
| `python -m lab.target_paper seal` | Once after the December 27 inputs and model are ready, before December 30, 2026 at 4 p.m. | `manifest.json` locks the model, policy, source, local observations and runtime versions. No forecast is issued. |
| `python -m lab.target_paper check` | Any time after sealing | Offline integrity check of the seal, decision if present and available marks |
| `python -m lab.target_paper record` | December 30, 2026 from 4:15 p.m. until strictly before December 31 at 9:30 a.m. | `2027.json` contains the only 12-stock selection. The process must also finish inside this window. |
| `python -m lab.target_paper mark` | First after December 31, 2026 at 4:15 p.m. and subsequently after completed sessions | One new `marks/YYYY-MM-DD.json` for the latest available close, ending by December 31, 2027 |

A practical recording time is December 30 at 5 p.m. ET. Leave time for hundreds of free quote requests. Retry a provider outage within the window only if no decision was written. If the window closes, document the missed year. Do not reset the clock, delete the seal or run a second annual selector. This runner refuses an existing 2027 decision in either older workflow, and the earlier runners block competing records while this seal is in place.

## What the records mean

The December 27 roster, filing observations, GDELT sample and macro releases are fixed before the December 30 close. The fresh input is adjusted market history through that close. The runner rejects absent source responses, time inconsistencies, changes to sealed inputs, invalid scores, duplicate issuers and more than two stocks per sector. Keep the sealed workspace separate from data refreshes. Regenerating a compressed file can change its checksum even if the extracted rows appear identical.

The 12 selected stocks start at equal weights. Each record gives a modeled probability of beating SPY, an 80th percentile one-year return estimate, expected maximum drawdown as a nonnegative loss fraction, and a composite rank score on a 0–100 scale. The 80th percentile can be negative. No early shadow portfolio is generated.

The hypothetical account starts with $10,000 at the December 31 entry close. The entry mark reflects 10 basis points per dollar bought. Unfilled slots stay in cash. SPY and QQQ start at $10,000 before trading costs. Each mark reports USD values, decimal returns and data exceptions. An absent holding history or incomplete benchmark series can block a mark. Missing observations can leave stale values. Verify mergers, delistings and distributions before interpreting returns. No replacements, taxes or liquidation are modeled.

The runner archives quote responses and derived data in `evidence/`. Subsequent marks recalculate the path from fresh adjusted prices, so vendor revisions may change earlier values in that path. Existing dated snapshots remain intact.

## Independent timing evidence

Each JSON includes a SHA-256 checksum of the sorted compact JSON object before adding its `sha256` field. The decision references the seal and each dated mark links to its predecessor. Exclusive creation prevents overwriting through this runner. Local files and the clock remain under operator control. For independent evidence, archive the seal checksum before the signal and the decision checksum before entry in an independently timestamped, append-only record. Retain the full workspace. Local checksums alone cannot prove when a record existed or detect removal of the latest mark without an independent copy.

Run the offline tests with `python -m unittest discover -s tests -p test_target_paper.py`. Synthetic decisions exist only in temporary test directories.
