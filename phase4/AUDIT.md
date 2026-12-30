# Independent replay of Phase 4

Run from `folio/` with the supplied study environment. The verifier reads the archived inputs and orders, requires no network, and leaves all paper accounts untouched.

```sh
OPENBLAS_NUM_THREADS=1 python -B -m unittest phase4.test_check
OPENBLAS_NUM_THREADS=1 python -B -m phase4.check
```

Use `--through 0` for historical inputs and training alone. A positive limit checks all controls and trial records through that number. The default validates all 200 trials, the full manifest, review checkpoints and both statistical comparisons. Compare standard output to the [recorded verification](verification.json). A failed check raises an exception. Preserve the original archive when investigating a discrepancy.

## Findings

The independent reconstruction matched **all 200 trials and 23 controls**. It verified 40,140 reviews and 841,379 daily balances. The largest dollar difference was below $0.000000006. All 223 target histories differed, and no trial matched a Phase 2 or 3 order history. The largest annual count was 19, within the 20-name ceiling.

| Audit evidence | Count |
|---|---:|
| Dated input rows | 93,538 |
| Realized historical labels | 363,563 |
| Annual model cohorts | 450 |
| Market gate training calendars | 90 |
| Cross-sectional model ranks | 2,642,700 |
| Observable forecast outcomes | 2,587,798 |
| Stock targets checked | 424,018 |
| Fund targets checked | 8,125 |
| Suspended stock slots across reviews | 53,182 |
| Restored slots | 7,043 |
| Paired statistical tests | 400 |
| Review checkpoints | 20 |

There were **20 unresolved intervals** in the trials and none among controls. Ten targets lacked an entry quote and remained in cash. Counts can include the same event across multiple reviews or strategies. A restored slot means the rule made it eligible again, independent of any concurrent market allocation cut. A successful replay confirms consistent treatment of uncertain marks. It does not establish their true market value.

## What the audit checks

1. **Study integrity.** Check both 2027 mandates before and after verification. Match the [contract](PROTOCOL.md), inputs, trial definitions, controls, journal, checkpoints and order fingerprints. Compare each new trial's complete target history to the other trials, controls and Phase 2 and 3 studies. A new control may reproduce a previous benchmark. Fingerprints use target weights rounded to ten decimal places.
2. **Historical timing.** Use the [independent input checker](../phase2/check.py) to reconstruct historical membership, identity, lagged filings, news, vintage macroeconomic data, 253-close histories, signals, realized labels and availability. Confirm that later pricing repairs preserve the selection tape. Allow a separate economic basis for the three corrected pre-spin ARNC closes.
3. **Training.** Recompute eligible cohorts without using the fitter. Require every needed outcome and release date before the annual cutoff. Check the market models' three-month gate label dates. Rebuild forecast targets, constants, rank transforms, observed counts and losses for the whole forecast period and from 2021.
4. **Decisions.** Cross-check every factor screen, entry forecast and event score against the dated panel. Rerank stocks, break ties by ticker, apply issuer and industry limits, and restrict later reviews to the original annual basket. Verify the sell and re-entry state, market scale, stock and defensive fund weights, turnover dates and annual ceilings. Both identifiers and tickers count towards the 20-name limit, including ETFs.
5. **Accounting.** Build fund return series directly from closes and ex-date distributions. Recalculate each holding's daily path, merger proceeds, successor security, missing-price state and unresolved mark. Solve for net capital with a piecewise-linear trading budget. Independently roll the four cost and loss scenarios across year boundaries. Compare daily base balances, annual returns, passive benchmarks, fees, turnover, drawdowns and summary metrics.
6. **Inference.** For each trial, check both sets of 15 annual differences, against SPY and the registered control. Count all 32,768 sign assignments with a subset-sum calculation, then recompute the Holm adjustment separately for each family of 200 comparisons.

The [adversarial tests](test_check.py) include missing and late labels, duplicate issuers, sector caps, annual limits including ETFs, rank caps, premature re-entry, reserve weights, write-offs, changed returns and sign-test ties.

## Scope

The verifier shares the study's archived source observations, economic adjustments and computed signal table. It independently checks the decision inputs and recomputes the portfolio paths, using the [Phase 2](../phase2/check.py) and [Phase 3](../phase3/check.py) audit libraries. It does not refit estimators, recover missing source history or establish external publication times. The checks here cover the registered 2011–25 trials and controls. Follow-up omission scenarios and boundary cohorts are separate diagnostics. Replaying a historical account cannot make it unseen evidence.
