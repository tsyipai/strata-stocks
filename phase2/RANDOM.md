# Random portfolio comparisons

The question is how a strategy compares with portfolios drawn at random from the same historical stock universe under broadly similar trading constraints. Each group uses a separate random seed for 10,000 draws over the same market history. Each draw starts with $10,000 and continues from the December 2010 entry through December 31, 2025. The three five-year segments use their actual opening and closing balances, including the inherited book and any cost of selling it. They are slices of those same paths.

## Reading the distributions

The figures below are net compound annual growth rates. The 5th and 95th percentiles cover the middle 90% of the random accounts. A strategy's percentile is the percentage of matching draws with lower growth, counting exact ties at half weight.

| Group | 2011–25 p5 | Median | p95 | 2021–25 p5 | Median | p95 |
|---|---:|---:|---:|---:|---:|---:|
| annual8 | 6.85% | 10.88% | 14.98% | 2.43% | 9.92% | 18.12% |
| annual10 | 7.04% | 10.30% | 13.85% | 3.27% | 9.67% | 16.44% |
| annual12 | 7.68% | 10.85% | 14.15% | 3.93% | 10.00% | 16.42% |
| annual16 | 8.03% | 10.74% | 13.59% | 4.77% | 9.94% | 15.50% |
| annual20 | 8.11% | 10.52% | 12.98% | 5.26% | 9.87% | 14.60% |
| semiannual12 | 7.64% | 10.88% | 14.18% | 3.71% | 9.67% | 15.95% |
| quarterly12 | 7.62% | 10.89% | 14.19% | 3.65% | 9.54% | 15.61% |
| monthly12 | 7.40% | 10.56% | 13.79% | 3.71% | 9.38% | 15.47% |
| hold12 | 7.66% | 10.85% | 14.07% | 3.89% | 9.83% | 15.96% |

## Construction

1. Read only dates, entry dates, tickers, security IDs, issuers and historical sectors from the [Phase 2 input panel](inputs.parquet). For each review, sample a fresh random order without replacement among candidates. Walk down that order until the account is full or the feasible pool runs out. This produces a uniform order of candidates. Issuer, industry and annual limits make some complete portfolios more likely than others.
2. Match the review schedule and slot count shown in the group name. Keep one security per issuer and at most two stocks per historical sector, except `annual10` which allows only one per sector. A new portfolio year starts at the December signal. Execute at the next trading close.
3. For the first review of a year, allow at most the slot count in distinct security IDs and distinct symbols. For subsequent reviews numbered j with frequency f, increase each allowance to `slots + floor((20 − slots) × j / (f − 1))`. Both limits include reserved selections even if an order cannot fill. Neither can exceed 20. Renames can cause the two counts to differ.
4. In `hold12`, select a fresh random initial basket each year and reset weights monthly among eligible members of that original basket. The other groups re-rank all candidates at each review, subject to the remaining allowance. Missing entries and unfilled slots earn zero in cash. Every live position targets one slot's share of net capital.
5. Carry holdings across reviews and apply 10 basis points on each dollar of net purchases and sales, with transaction costs funded from the account. Positions retained under the same security ID pay costs only on changes in value needed to rebalance. Use the same [economic marks](../frequency/market.py) and [quote repairs](quality/overlay.py) as the strategy accounts, including cash settlements, successor shares and write-offs. Keep terminal holdings marked without charging an extra liquidation.

## Limits of the comparison

The matched random portfolios provide context for stock selection. They do not replicate each rule's exit triggers, tactical cash reductions, position weighting, exposures or realized turnover. A monthly sell-and-replace rule uses `monthly12`, which rotates freely within budget. A monthly exit-only or market exposure rule uses `hold12`. The strategy's own control remains important for isolating those effects. The same market path applies to every simulation. A high percentile does not establish future performance, account for evaluating many strategies, or show an independent statistical test of skill.

Unresolved valuations remain in the base calculation. For example, 65.40% of annual 12-slot paths had at least one flagged position over 15 years. This is a fraction of entire accounts, so one disputed or stale mark among 180 selections is enough to count. These comparisons inherit the historical panel's coverage limitations. At 10,000 draws the maximum Monte Carlo standard error for a fixed percentile is approximately 0.5 percentage points, conditional on the historical data and the simulation assumptions.

## Reproduction and audit

Run `OPENBLAS_NUM_THREADS=1 .venv/bin/python -B -m phase2.randoms` from the project root. [The generator](randoms.py) uses separate functions for selection and account valuation. The sampler receives no return, mark or forecast fields. Its numbered seeds and the hashes of the generated orders, pricing arrays and files are in [the manifest](random/manifest.json). The job checks both annual caps for every review. It also replays one complete account per group with an independent bisection calculation of transaction costs and verifies the year-end balances. It checks the paper experiment seal before and after generation.

[The path data](random/paths.parquet) record opening and closing capital, compound returns, fees, turnover, cash, unresolved and missed position counts, and annual identifier usage. [The summary](random/summary.csv) reports group quantiles and the fraction of paths affected by at least one unresolved valuation or missed entry. The Python interface is `percentile(load(), group_for(spec), window, cagr)` with CAGR supplied as a decimal. Load the data once for repeated comparisons.
