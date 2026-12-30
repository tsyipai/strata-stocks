# Analyst estimate revisions

The public [quarterly EPS consensus archive](https://huggingface.co/datasets/siddharthmb/stocks-earnings-eps_estimate/tree/ca2ee315ce1cf7f9743cb36b7e849e031a084b0a) supplied 6,618,616 rows across four forecast periods from October 26, 2017 to January 25, 2026. Only Current Quarter and Next Quarter records with historical timestamps and open fiscal periods are eligible. [Receipt](receipt.json) and [manifest](manifest.json) record the retrieval, pinned URL, hashes and derived panel. The 438,704,858-byte file matched its published LFS SHA-256.

The [Nasdaq analyst forecast page data](https://api.nasdaq.com/api/analyst/AAPL/earnings-forecast) also expose four-week up and down revision counts. The Apple response inspected on December 28, 2026 had no as-of timestamp and described current forecasts. Those counts were excluded from historical training. They could be recorded prospectively with a retrieval timestamp subject to provider terms.

## How a revision qualifies

1. Require uninterrupted membership for the signal month and two previous months under the same historical ticker and security ID. Match the exact ticker. Require both estimates on or after the current membership start date.
2. Look back 3–17 calendar days for the latest observation with a fiscal end 1–120 days after the signal. Take the nearest qualifying fiscal end for that observation date.
3. For that **same ticker and fiscal end**, find the most recent observation 28–42 days before the later observation. Reject duplicate snapshots. Require finite EPS estimates and at least two contributing estimates on both dates. An incomplete pair stays missing.
4. Use the sign of the EPS difference and the difference divided by the sum of the absolute estimates. Clip that ratio to ±0.25 and assign zero when both estimates are zero. Only those two variables enter the model. Dates and counts are retained to audit alignment.

The first eligible signal was December 28, 2017. Of 88,090 historical decision rows, 45,196 had a pair across 637 ticker strings. Of 28,733 scored cases, 10,429 were downward revisions, 9,384 unchanged, 7,685 upward and 1,235 unavailable.

Changes in consensus can come from changes in contributors, stock splits, EPS definitions or coverage. Rounded data can conceal small revisions. This is a measure of aggregate forecast change, with no per-analyst history. A symbol match may still be wrong if the external source retrospectively renamed a ticker. The hosted file was published in January 2026. Historical observation dates cannot establish original public availability, upstream independence or freedom from later corrections. No 15-year contemporaneous archive was found. A publicly accessible file does not establish redistribution rights. The raw CSV is excluded from the bundle.

## Replay

From the project root, use `python -B -m alternatives.revisions.build check` and `python -B -m unittest alternatives.revisions.test_revisions` to verify the retained evidence offline. To replay extraction, first run `python -B -m alternatives.revisions.fetch` to fetch the pinned file and verify the digest, then run `python -B -m alternatives.revisions.build build`. The builder checks the bytes of any existing outputs before accepting a rerun.
