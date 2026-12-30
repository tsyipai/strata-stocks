# How much did the strongest stocks matter?

**After removing NVIDIA and AMD from every direct holding, two of 150 portfolios still beat SPY.** Those two also fell behind the benchmark at higher simulated trading costs. The strongest original result, trial 94, dropped from 18.78% to 12.45% per year when the two stocks' allocations stayed in cash. SPY gained 13.95% per year over the same 2011–2025 period.

These are retrospective sensitivity checks on the same stock picks. We selected the companies using historical knowledge. Holding the corresponding slots in cash also changes market exposure. Results cannot tell us which stocks will be indispensable in future markets.

## All 150 trials

The first four numeric columns use 0.10% per dollar bought or sold. The last two columns apply separate stresses. The ETF benchmarks carry no simulated trading fees. The paired control loses each issuer omitted from its trial during the same period.

| Omission | Median annualized return | Beat SPY | Beat QQQ | Beat paired control | Beat SPY at 0.50% | Beat SPY with unresolved positions written off |
|---|---:|---:|---:|---:|---:|---:|
| None | 13.49% | 60 | 1 | 45 | 20 | 49 |
| NVIDIA | 11.54% | 9 | 0 | 60 | 1 | 7 |
| NVIDIA and AMD | 10.55% | 2 | 0 | 75 | 0 | 2 |
| Each year's top contributor | 7.41% | 0 | 0 | 15 | 0 | 0 |

NVIDIA was the largest contributor in 421 of the 2,250 trial-years and AMD in another 175. A defensive ETF led in 17. Every account-year had at least one positive contributor. Removing the largest contributor in hindsight is an extreme test. Only 15 trials beat controls subjected to the same omissions. When each control lost its own best contributor, 47 trials beat it.

Removing two large winners hurt the common monthly reset portfolio enough to leave **more** strategies ahead of that control. Its annualized return fell from 14.97% to 11.55%. Comparisons against the unchanged SPY benchmark moved in the opposite direction.

## Four cases worth inspecting

All values below are 15-year annualized growth rates.

| Trial | Original | No NVIDIA | Neither stock | Neither at 0.50% | No annual top contributor |
|---|---:|---:|---:|---:|---:|
| 94 • Fundamental conviction | 18.78% | 14.50% | 12.45% | 11.32% | 8.12% |
| 146 • Gold and recovery | 17.61% | 13.88% | 12.04% | 10.07% | 8.20% |
| 143 • Minimum risk and liquidity | 16.00% | 15.67% | 15.58% | 12.76% | 7.18% |
| 89 • Shrinkage minimum variance | 15.70% | 15.39% | 15.29% | 13.22% | 6.26% |

Trial 94's worst drawdown deepened from 43.88% to 46.61% without the two stocks. Trial 146's drawdown improved from 26.97% to 22.78%, while its return fell below SPY. NVIDIA led trial 146 in 2016, 2017, 2021 and 2024. AMD led in 2019 and 2020. Gold led in 2023 and 2025.

Trials 143 and 89 used minimum-variance sizing and had little direct exposure to the two stocks. Their annual trading volumes in the original accounts averaged $6.22 and $4.59 per dollar of equity, respectively, counting both sides. Their performance at 0.50% suggests studying turnover controls prospectively. Neither strategy met all return and risk goals.

## How the replay works

1. The [stress script](stress.py) checks the published study and result hashes, reconstructs all 150 trial schedules and ten control schedules from their saved target weights, and replays the original daily price paths. It requires exact equality for daily account balances, annual returns, all original summary fields and each review's returns, turnover, cash and fees.
2. The first two omissions remove NVIDIA and then both NVIDIA and AMD using their dated issuer IDs. Each deleted position leaves an empty slot in cash, earning zero. Other positions retain their original target weights. No ranking, sell signal, defensive ETF allocation or annual limit is recalculated. The simulation recalculates the purchases, sales and resulting costs against the actual holdings carried forward under each stress.
3. The last omission is a hindsight stress. For every portfolio year independently, we identify the issuer or ETF with the largest sum of dollar gains across its holding intervals. For each interval we multiply post-fee opening capital by filled weight and gross holding return. Grouping by issuer accommodates share classes and symbol changes. These contributions divided by opening yearly capital, less the year's fee drag, must add to the recorded net return. After identifying the issuer we remove all its target slots that year and replay the whole 15-year path. In a year with no positive contributors, this rule would remove the least negative contributor.
4. The paired control loses exactly the same issuers in the same years as the trial. If it never held a removed stock, its strategy is unchanged. This comparison penalizes trials when their unique winners are removed. The alternate comparison in `controlOwnCagr` removes whichever issuer was the largest contributor to the control itself each year. SPY and QQQ remain intact. Their ETFs can still include the omitted companies.
5. The 10 and 50 basis point scenarios charge both purchases and sales. A separate 10 basis point scenario writes off unresolved holdings at the end of each affected interval. The annual top contributors are identified once in the original account and held fixed across these sensitivity checks.

## Evidence

[Results](stress/results.csv) contain the 150 trials and four scenarios. All rates are decimal fractions. `deltaControl` and `deltaControlOwn` are differences in compound annual growth versus the paired and alternative controls. `removed` counts target intervals, so repeated holdings count more than once. The [summary](stress/summary.csv), [yearly contributors](stress/leaders.csv) and [checksums](stress/manifest.json) retain the supporting evidence.

Run `OPENBLAS_NUM_THREADS=1 python -B -m phase3.stress` from the project root in the research environment. The omission diagnostics were selected after reviewing historical results. They supply no new out-of-sample years and cannot identify future winners. They test dependence on direct holdings, leaving any indirect exposures, such as industry or benchmark effects, in place.
