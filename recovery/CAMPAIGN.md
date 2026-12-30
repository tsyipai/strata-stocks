# Campaign sensitivity to missing annual returns

Trials 1–50 cover 2021–25. **3 of 50 trials** selected a security-year without a forecast label. Of 3 such selections, 3 used a stale price and 0 used the campaign's bank write-off convention.

Across 2,483 candidate security-years, 2,455 annual labels were observed and 12 used documented settlements. The remaining 16 lack a forecast label. For terminal valuation, the campaign carried 13 last prices forward and wrote off 3 failed-bank holdings. A write-off is an accounting assumption. The actual common-equity recovery remains unknown.

## Results by group against SPY (95.39% cumulative)

| Trials | Missing labels held | Stale prices held | Bank write-offs | Trials beating SPY, original | Low | High |
|---|---:|---:|---:|---:|---:|---:|
| 1–10 | 0 | 0 | 0 | 1 | 1 | 1 |
| 11–20 | 2 | 2 | 0 | 2 | 2 | 2 |
| 21–30 | 1 | 1 | 0 | 0 | 0 | 0 |
| 31–40 | 0 | 0 | 0 | 0 | 0 | 0 |
| 41–50 | 0 | 0 | 0 | 1 | 1 | 1 |
| 11–50 | 3 | 3 | 0 | 3 | 3 | 3 |
| 1–50 | 3 | 3 | 0 | 4 | 4 | 4 |

## Affected holdings

| Trial | Year | Holding | Weight | Recorded return | Supplemental scenario |
|---:|---:|---|---:|---:|---:|
| 18 | 2023 | MRO | 8.33% | 0.00% | -9.29% |
| 20 | 2023 | HES | 8.33% | 0.00% | 2.90% |
| 25 | 2022 | PBCT | 8.33% | 18.80% | -0.95% |

## Five-year returns of affected trials

| Trial | Rule | Recorded | Supplemental scenario | Change in percentage points |
|---:|---|---:|---:|---:|
| 18 | quality_value | 61.86% | 60.86% | -0.992 |
| 20 | news_tone | 68.43% | 68.84% | +0.416 |
| 25 | no_macro | 37.11% | 34.14% | -2.967 |

## Scope and checks

Each selection counts once per trial and year. The original blend and the first ten research trials are distinct. The first ten and each following batch appear above, with any partial group ending at the requested trial.

The independent replay matched every archived annual return and cumulative result at 10 and 50 basis points and checked original closing balances and 10-basis-point fees. It then kept all recorded weights and security choices fixed and replaced only unresolved annual marks with the [documented scenarios](README.md). The table uses 10 basis points. Turnover is recalculated against the previous closing positions, including successor shares. Cash proceeds earn zero. Rebalances start from $10,000 and compound through five years.

Low and high refer to the contingent payment and annual-report rounding assumptions. The endpoints are illustrative and do not cover every uncertainty. The bank write-offs remain unchanged in both replays. No daily risk estimates, random benchmarks, significance tests, rankings or live orders were recalculated.

[All trials and fee stress](campaign_trials.csv) · [Selected positions](campaign_selections.csv) · [All missing labels](campaign_gaps.csv) · [Source evidence](evidence.csv)

Snapshot SHA-256 `e811aebcc8b3172c023facbcf73011c4b2378e5003c363bd8e8f607a509547bf`.
