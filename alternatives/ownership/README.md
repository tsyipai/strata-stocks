# Quarterly institutional portfolios from SEC Form 13F

This research panel measures the **reported long allocations of four managers**. The SEC's free [Form 13F FAQ](https://www.sec.gov/divisions/investment/13ffaq.htm) explains who reports, deadlines and omissions. The manager submissions are [Vanguard](https://data.sec.gov/submissions/CIK0000102909.json), [FMR](https://data.sec.gov/submissions/CIK0000315066.json), [Dodge & Cox](https://data.sec.gov/submissions/CIK0000200217.json) and [PRIMECAP](https://data.sec.gov/submissions/CIK0000763212.json). We used one broad manager as a reference and three large comparison managers with different styles and long filing histories. Selecting them retrospectively introduces a surviving-manager bias.

## Signals

Each original 13F-HR XML table contributes positive market-value positions with positive shares, type SH and no put or call flag. Aggregate repeated security lines within a filing. Divide market value by the sum across **all** qualifying lines of the same filing, including holdings outside our universe and share instruments such as funds. Ratios cancel the SEC's historical change in value units. No holdings from later amendments are substituted.

- `own_active` is the mean weight of the three comparison managers minus Vanguard's weight. 0.001 means 10 basis points of portfolio weight.
- `own_breadth` is the fraction of those three reporting a positive qualifying holding. A missing security in a valid comparison filing counts as zero reported weight.
- `own_change` is the difference in `own_active` from the immediately preceding quarter for the same security and share identifier. Missing quarters interrupt changes.

These fields cannot recover total institutional ownership, shares outstanding, or exact buys and sells. Prices and denominator changes also affect weight changes. The forms omit some small or confidential positions, shorts and other instruments. Managers can have multiple mandates or overlapping exposures. Vanguard is a proxy for broad holdings, not a market index.

## Clock, identifiers and coverage

`own_report` is the quarter end. `own_asof` is the last of the four public dates, using the later of each filed date and UTC acceptance day. Require three more calendar days before a signal. Use the latest released quarter only. Report age is capped at 155 days. The historical universe entry date must precede or equal the report date. Dates before the first usable report are null. No return or price data enters feature generation.

The fixed `links.csv` crosswalk connects the historical security keys in `phase2/inputs.parquet` to SEC table identifiers. Its stock key is the first 24 hex characters of SHA-256 of the trimmed uppercase CUSIP. Company aliases came from `lab/data/members.csv`, `lab/data/fund_ids.csv` and filing names. Unique normalized name matches were supplemented with manual issuer, class and reorganization links. Names and ticker aliases are retrospective metadata used for identity resolution. This is a reconstructed crosswalk with possible linkage errors. The three features use only weights and disclosure counts. Require a matching positive Vanguard position for the quarter. Multiple qualifying links per security or a position shared between two active universe members yield nulls.

The source bundle covers 200 original filings from 2013 Q2 through 2025 Q3. If any manager's distinct positive positions drop by more than 25% from the preceding filing, suppress the whole quarter. This research quality rule was added after observing [Vanguard's 2015 Q3 table](https://www.sec.gov/Archives/edgar/data/102909/000095012315011224/), which fell from 4,191 to 2,305 distinct positions. November 2015 through January 2016 are blank. The following quarter has no change feature. The data include 70,610 of 72,975 monthly rows from August 2013 through November 2025, including 29,068 of 29,309 since January 2021. 67,493 rows have a change value. The complete panel retains all 88,090 base rows from December 2010. Quarterly observations repeat across monthly signal dates and are statistically dependent.

## Evidence and replay

From the project root with the project Python environment, run the offline checks and rebuild with

```sh
python -B -m unittest alternatives.ownership.test_ownership
python -B -m alternatives.ownership.build
```

`sources.csv` records all SEC URLs, acquisition times and SHA-256 hashes. `filings.csv` identifies each accession, manager, acceptance timestamp, value denominator and XML hash. `positions.parquet` retains only linked holdings. `manifest.json` fingerprints the inputs and outputs. `coverage.csv` reports per-signal coverage. Replay from these compact files requires no network or private key.

To refresh the source cache, set `SEC_USER_AGENT` to a descriptive identifier including your organization and contact email. Follow [SEC developer guidance](https://www.sec.gov/about/developer-resources). The collector limits starts to about three requests per second. Run the following **only to re-extract**. The final command replaces the compact evidence and manifest, so preserve the old bundle for comparison. SEC submission histories can change. When the local raw cache is present, skip the fetch step for a fully offline XML replay.

```sh
python -B -m alternatives.ownership.fetch
python -B -m alternatives.ownership.extract
python -B -m alternatives.ownership.build --prepare
```

These scripts only produce research files in this directory. They do not place trades or update paper portfolios.
