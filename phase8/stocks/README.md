# Phase 8 · Individual stock exits

The [fixed design](DESIGN.md) defines 40 experiments and their order. Each tests a change to an existing stock allocation. No new stock selection, forecasts or funding. The economic comparison is **Aligned**, which uses the same January timing without the new exits.

## Reproduce offline

With the Phase 8 dependencies installed, run from the directory containing `phase8/`.

```sh
python -B -m phase8.stocks.study
python -B -m unittest -v phase8.stocks.test_study
```

```python
from phase8.stocks.study import run
returns, metrics = run()
costly_returns, costly_metrics = run(rate=.005)
```

The first command reconciles original J. The second verifies signal timing, thresholds, cash accounting, costs, full return paths and uniqueness. The Python calls return net decimal returns by date and metadata by trial. In both cases Aligned follows S040. No policy is selected here. All 41 paths differ within each of 2011–15, 2016–20 and 2021–25, even rounded to 12 decimals, at both costs. All IDs are retained.

Fees are cumulative dollars on a $10,000 opening balance. Turnover sums purchases and sales as fractions of pre-trade account value, divided by 15. Exposure averages daily equity fractions immediately after fees and before returns. Stock cuts include withheld allocations at review and sales between reviews. Early restorations exclude scheduled resets. Name counts are conservative upper bounds from the full eligible monthly portfolios, counting ticker aliases and the mandatory ENB successor. No annual bound exceeds 13.

## Accounting and data quality

Original J purchased the coming year's basket at December's final close. Combining two annual lists this way could put more than 20 names in a calendar year. For every S test and Aligned, close all old positions at the last December close and wait to buy until the first January close. This loses the first session's equity return and can add trading costs even on retained names. The December liquidation fee appears on that first January return. Only proceeds from discretionary exits earn the French daily bill rate. The cash retained by original J, the January gap and mandatory cash settlements earn zero.

The packaged [roster](roster.json) contains all 1,897 monthly position records across 180 dated reviews for Phase 4 trial 76, including stable identity, issuer and successor. The compressed price panel stores the signal quotes, SPY, and separate economic marks required to replay them. Empty cells outside the required windows are unused. [Source hashes](provenance.json) identify the precise archives, export and precommitment. The only shared inputs needed at replay are the Phase 8 copies of the daily market and reference CSVs. The optional [exporter](extract.py) documents extraction in the historical archive tree. It is unnecessary for replay.

The raw panel lacked 203 marks for these holdings. We recovered them from previously archived evidence and checked each position's gross return against the original account.

* MKTX had 190 gaps filled using the adjusted-price bridge in the historical edit ledger. SWN used three supplemental traded closes in April 2017.
* CVC converted to $34.90 cash per share on June 21, 2016, accounting for eight unavailable quotes. SE converted to 0.984 ENB shares on February 27, 2017, covering two closes. Neither conversion supplies a new signal or a discretionary trade in the defunct symbol.
* Three ARNC marks on March 27, 30 and 31, 2020 use the corrected parent scale for valuation. Signals retain the legacy quote history, including its possible distortion around the separation.

Across 3,772 sessions the largest absolute return error against original J is below 5 × 10⁻¹⁵. At 50 bp the maximum annual error is below 2 × 10⁻¹⁴. This verifies account arithmetic and consistency with archived holdings. It does not establish real-time availability of historical vendor revisions, independently reselect the annual stocks or eliminate prior selection bias.

During testing we corrected an exact threshold comparison. AKAM's January 7, 2011 price ratio of 0.90 must count as a 10% loss. Direct gross-ratio comparison avoids rounding in subtracting one. The correction affects S010 and S012 and preserves the precommitted rule.
