# Trial 17 | Post-hoc checks on quarterly sales growth

The five 2021–2025 annual selections contained **60 positions in 54 tickers**. The independent replay found no change in orders, weights or returns under either SEC release policy. All three accounts earned **+182.96%** over the five full years at 10 basis points per dollar traded. These are sensitivity checks of one previously reported result.

| Test | Finding |
|---|---|
| Decision universe | 2,483 candidate stock-years. 71 lacked quarterly growth and received the neutral 50th percentile. All 60 selected observations had values. |
| Filing review | Six candidate observations appeared in the review file, covering AVY, IBM, WBA (three years) and GRMN. Zero selected observations appeared. |
| Recomputed field | Neither the corrected nor the stricter confirmed overlay changed any of the 2,483 growth inputs. Both preserved all 60 selected ranks and holdings. |
| Publication timing | All selected issuers matched dated SEC accession records. The latest of CompanyFacts date, filed date and acceptance date preceded the signal by 11–91 calendar days, exceeding the two-day minimum. |
| Units and comparability | All 60 ratios independently matched quarterly USD sales divided by the year-earlier quarter's USD sales, less one. Both operands were direct quarterly amounts with the same tag in the same accession. The source archive contains 34 pairs tagged Revenues, 22 excluding assessed sales tax and 4 including it. |

Large values can arise from depressed year-earlier revenue. For the 2022 selection, Carnival's quarterly sales rose from $31 million to $546 million. The resulting growth fraction was 16.61, equivalent to about **1,661%**. The stock lost about 60% in the following year. The input measures reported growth and may reflect reopening, acquisitions or changes in business scope. A matching tag and a historical release date cannot establish organic growth, rule out subsequent vendor revisions, or demonstrate future performance.

From the project root, run `python -B -m checks.sales_growth`. The [operand audit](sales_operands.csv) records both amounts and accession numbers. The [selection replay](sales_sensitivity.csv) compares the three policies. The script uses the archived USD-only CompanyFacts extract, historical SEC acceptance records, the [financial review](../evidence/financial_review.csv) and its two overlays, and the original Python ledger. It runs offline and leaves the campaign and paper account untouched.
